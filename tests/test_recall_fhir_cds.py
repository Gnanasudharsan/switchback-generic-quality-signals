"""Phase 7 tests: recall response, outreach guardrails, FHIR bundle, CDS Hooks (synthetic only)."""

from __future__ import annotations

import uuid

import numpy as np
import pytest
from fastapi.testclient import TestClient

from switchback.cdshooks import service
from switchback.fhir.bundle import NDC_SYSTEM, build_bundle, validate_bundle
from switchback.recall import api
from switchback.recall.catalog import build_products, load_catalog, synthetic_ndc
from switchback.recall.outreach import (
    REQUIRED_PHRASE,
    TEMPLATES,
    draft_notice,
    guardrail_problems,
    readability,
)
from switchback.recall.response import APPROVAL_STATUS, RecallRecord, alternatives_for, respond
from switchback.recall.synthetic import DispensingData, from_replicate
from switchback.simulate import config as c
from switchback.simulate.dispensing import Defect, simulate
from switchback.simulate.population import Cohort

CATALOG = build_products({"metformin": "AB", "amlodipine": "AB"})
RECALLED = synthetic_ndc(1, "metformin")


@pytest.fixture(scope="module")
def data() -> DispensingData:
    rng = np.random.default_rng(11)
    size = 1_500
    cohort = Cohort(
        molecule=rng.integers(0, 2, size),
        start=np.zeros(size, dtype=int),
        stop=np.full(size, c.WEEKS - 1, dtype=int),
        molecules=("metformin", "amlodipine"),
    )
    rep = simulate(cohort, "medium", Defect(None, None, 1.0), rng)
    return from_replicate(rep)


def _recall(week: int = 60) -> RecallRecord:
    return RecallRecord(recall_id="SYN-T1", ndcs=[RECALLED], initiation_week=week)


# --- catalog ------------------------------------------------------------------------------------


def test_committed_catalog_matches_builder() -> None:
    assert load_catalog() == CATALOG


def test_synthetic_ndcs_are_well_formed_and_unique() -> None:
    ndcs = [p.ndc for p in CATALOG]
    assert len(set(ndcs)) == len(ndcs) == 8
    assert all(p.synthetic and p.ndc.startswith("999") for p in CATALOG)


def test_alternatives_same_te_code_other_manufacturers() -> None:
    recalled = [p for p in CATALOG if p.ndc == RECALLED]
    alts = alternatives_for(recalled, CATALOG)
    assert len(alts) == 3
    assert all(a.molecule == "metformin" and a.te_code == "AB" for a in alts)
    assert all(a.manufacturer != recalled[0].manufacturer for a in alts)


def test_no_alternative_with_different_te_code() -> None:
    catalog = build_products({"metformin": "AB", "amlodipine": "AB"})
    odd = catalog[2].model_copy(update={"te_code": "BX"})
    catalog[2] = odd
    alts = alternatives_for([catalog[1]], catalog)
    assert odd.ndc not in {a.ndc for a in alts}


# --- recall response ------------------------------------------------------------------------------


def test_affected_members_match_a_direct_count(data: DispensingData) -> None:
    response = respond(_recall(), data, CATALOG)
    expected = {f.member_id for f in data.fills if f.ndc == RECALLED and 48 <= f.week <= 60}
    assert set(response.affected_members) == expected
    assert expected
    assert sum(p.fills for p in response.affected_pharmacies) == sum(
        1 for f in data.fills if f.ndc == RECALLED and 48 <= f.week <= 60
    )
    assert response.time_to_list_seconds >= 0


def test_outreach_queue_one_per_member_all_pending(data: DispensingData) -> None:
    response = respond(_recall(), data, CATALOG)
    assert len(response.outreach_queue) == len(response.affected_members)
    assert {i.status for i in response.outreach_queue} == {APPROVAL_STATUS}
    languages = {m.member_id: m.language for m in data.members}
    for item in response.outreach_queue:
        assert item.language == languages[item.member_id]
        assert REQUIRED_PHRASE[item.language].lower() in item.text.lower()


def test_unknown_ndc_is_rejected(data: DispensingData) -> None:
    with pytest.raises(ValueError, match="not in the synthetic catalog"):
        respond(
            RecallRecord(recall_id="x", ndcs=["12345-6789-01"], initiation_week=5), data, CATALOG
        )


def test_api_end_to_end(data: DispensingData) -> None:
    client = TestClient(api.create_app(data, CATALOG))
    assert client.get("/health").json()["synthetic"] is True
    reply = client.post("/recall-response", json=_recall().model_dump())
    assert reply.status_code == 200
    body = reply.json()
    assert body["synthetic"] is True
    assert body["affected_members"] == respond(_recall(), data, CATALOG).affected_members
    assert client.post("/recall-response", json={"recall_id": "x", "ndcs": []}).status_code == 422


# --- outreach guardrails ------------------------------------------------------------------------


@pytest.mark.parametrize("language", sorted(TEMPLATES))
def test_every_template_passes_guardrails(language: str) -> None:
    recalled = [p for p in CATALOG if p.ndc == RECALLED]
    text, scores = draft_notice(language, recalled, alternatives_for(recalled, CATALOG))
    assert guardrail_problems(text, language) == []
    assert scores["words"] > 0


@pytest.mark.parametrize("language", sorted(TEMPLATES))
def test_non_english_drafts_are_labelled_unreviewed(language: str) -> None:
    """U-35 (R-049): non-English templates are demo-only until a fluent speaker checks them."""
    recalled = [p for p in CATALOG if p.ndc == RECALLED]
    text, _ = draft_notice(language, recalled, alternatives_for(recalled, CATALOG))
    label = "unreviewed translation - demo only, not for member use"
    if language == "en":
        assert label not in text
    else:
        assert text.startswith(f"[{label}]")


@pytest.mark.parametrize(
    "bad",
    [
        "Stop taking your metformin now. Talk to your pharmacist or prescriber.",
        "This product is defective. Talk to your pharmacist or prescriber.",
        "Your medicine was recalled.",
    ],
)
def test_guardrails_catch_advice_alarm_and_missing_referral(bad: str) -> None:
    assert guardrail_problems(bad, "en")


def test_english_readability_scores() -> None:
    scores = readability("The cat sat on the mat. It was happy.", "en")
    assert scores["sentences"] == 2
    assert scores["flesch_reading_ease"] > 90


# --- FHIR ----------------------------------------------------------------


def test_fhir_bundle_structure(data: DispensingData) -> None:
    bundle = build_bundle(data, CATALOG, max_fills=50)
    assert validate_bundle(bundle) == []
    kinds = {e["resource"]["resourceType"] for e in bundle["entry"]}
    assert kinds == {"Patient", "Organization", "MedicationDispense"}
    dispense = next(
        e["resource"]
        for e in bundle["entry"]
        if e["resource"]["resourceType"] == "MedicationDispense"
    )
    assert dispense["medicationCodeableConcept"]["coding"][0]["system"] == NDC_SYSTEM
    assert all(e["resource"]["meta"]["tag"][0]["code"] == "synthetic" for e in bundle["entry"])
    patient = next(
        e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Patient"
    )
    assert "name" not in patient and "birthDate" not in patient


def test_fhir_validator_catches_broken_reference(data: DispensingData) -> None:
    bundle = build_bundle(data, CATALOG, max_fills=5)
    for entry in bundle["entry"]:
        if entry["resource"]["resourceType"] == "MedicationDispense":
            entry["resource"]["subject"]["reference"] = "urn:uuid:missing"
            break
    assert any("unresolved reference" in p for p in validate_bundle(bundle))


def test_fhir_full_urls_are_stable_lowercase_uuids(data: DispensingData) -> None:
    """Regression for the HAPI $validate finding: urn:uuid must hold a real UUID (D-035)."""
    first = build_bundle(data, CATALOG, max_fills=5)
    second = build_bundle(data, CATALOG, max_fills=5)
    urls = [e["fullUrl"] for e in first["entry"]]
    assert urls == [e["fullUrl"] for e in second["entry"]]
    assert len(set(urls)) == len(urls)
    for url in urls:
        assert str(uuid.UUID(url.removeprefix("urn:uuid:"))) == url.removeprefix("urn:uuid:")
    assert all(e["resource"]["text"]["status"] == "generated" for e in first["entry"])
    first["entry"][0]["fullUrl"] = "urn:uuid:" + first["entry"][0]["resource"]["id"]
    assert any("not a lowercase urn:uuid" in p for p in validate_bundle(first))


# --- CDS Hooks ----------------------------------------------------------------


def _hook(ndc: str) -> dict[str, object]:
    return {
        "hook": "order-select",
        "hookInstance": "d1577c69-dfbe-44ad-ba6d-3e05e953b2ea",
        "context": {
            "userId": "Practitioner/example",
            "patientId": "SYN-M000001",
            "selections": ["MedicationRequest/mr1"],
            "draftOrders": {
                "resourceType": "Bundle",
                "entry": [
                    {
                        "resource": {
                            "resourceType": "MedicationRequest",
                            "id": "mr1",
                            "status": "draft",
                            "intent": "order",
                            "medicationCodeableConcept": {
                                "coding": [{"system": NDC_SYSTEM, "code": ndc}]
                            },
                        }
                    }
                ],
            },
        },
    }


@pytest.fixture
def cds() -> TestClient:
    signal = service.OpenSignal(ndc=synthetic_ndc(2, "amlodipine"), description="Test signal.")
    return TestClient(service.create_app(CATALOG, [_recall()], [signal]))


def test_cds_discovery(cds: TestClient) -> None:
    body = cds.get("/cds-services").json()
    (svc,) = body["services"]
    assert {"hook", "id", "description"} <= set(svc)
    assert svc["hook"] == "order-select"


def test_cds_recall_card(cds: TestClient) -> None:
    (card,) = cds.post(f"/cds-services/{service.SERVICE_ID}", json=_hook(RECALLED)).json()["cards"]
    assert card["indicator"] == "warning"
    assert card["summary"].startswith("Under recall (synthetic demo)")
    assert len(card["summary"]) < 140
    assert card["source"]["label"]
    assert "Not medical advice" in card["detail"]


def test_cds_signal_card_says_for_review(cds: TestClient) -> None:
    cards = cds.post(
        f"/cds-services/{service.SERVICE_ID}", json=_hook(synthetic_ndc(2, "amlodipine"))
    ).json()["cards"]
    (card,) = cards
    assert card["indicator"] == "info"
    assert "not evidence of a quality defect" in card["detail"]


def test_cds_no_card_for_unflagged_product(cds: TestClient) -> None:
    body = cds.post(
        f"/cds-services/{service.SERVICE_ID}", json=_hook(synthetic_ndc(0, "metformin"))
    )
    assert body.json() == {"cards": []}


# --- model drafts (fake client; no model call in tests) ------------------------------------------


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.data = {"text": text}
        self.model_version = "fake"
        self.from_cache = False


class _FakeClient:
    def __init__(self, text: str) -> None:
        self.text = text

    def generate_json(self, instructions: str, content: str, schema: object) -> _FakeResponse:
        assert "talk to your pharmacist or prescriber" in instructions
        return _FakeResponse(self.text)


def test_model_draft_that_gives_advice_is_rejected() -> None:
    from switchback.recall.llm_drafts import model_draft

    out = model_draft(_FakeClient("Stop taking it now."), CATALOG[1], CATALOG)
    assert not out["accepted"]
    assert out["used_text"].startswith("template")
    assert out["status"] == APPROVAL_STATUS


def test_model_draft_that_passes_is_still_pending_approval() -> None:
    from switchback.recall.llm_drafts import model_draft

    text = (
        "A recall was announced. Please talk to your pharmacist or prescriber about what to do "
        "next."
    )
    out = model_draft(_FakeClient(text), CATALOG[1], CATALOG)
    assert out["accepted"]
    assert out["status"] == APPROVAL_STATUS


def test_cds_rejects_other_hooks(cds: TestClient) -> None:
    request = _hook(RECALLED)
    request["hook"] = "patient-view"
    response = cds.post(f"/cds-services/{service.SERVICE_ID}", json=request)
    assert response.status_code == 400


def _rxnorm_hook(rxcui: str) -> dict[str, object]:
    request = _hook(RECALLED)
    entry = request["context"]["draftOrders"]["entry"][0]  # type: ignore[index]
    entry["resource"]["medicationCodeableConcept"]["coding"] = [
        {"system": service.RXNORM_SYSTEM, "code": rxcui}
    ]
    return request


def test_cds_rxnorm_order_gets_a_molecule_level_demo_card(cds: TestClient) -> None:
    """Sandbox orders carry RxNorm codes: matched by molecule, with an explicit disclaimer."""
    body = cds.post(f"/cds-services/{service.SERVICE_ID}", json=_rxnorm_hook("861007")).json()
    (card,) = body["cards"]
    assert card["indicator"] == "info"
    assert card["summary"].startswith("Synthetic demo: metformin")
    assert "says nothing about the product actually ordered" in card["detail"]
    assert len(card["summary"]) < 140


def test_cds_rxnorm_without_recall_or_unknown_gets_no_card(cds: TestClient) -> None:
    for rxcui in ("197361", "123"):  # amlodipine has no synthetic recall; 123 is not a demo code
        body = cds.post(f"/cds-services/{service.SERVICE_ID}", json=_rxnorm_hook(rxcui)).json()
        assert body["cards"] == []


def test_cds_allows_browser_sandbox_cors(cds: TestClient) -> None:
    response = cds.options(
        "/cds-services",
        headers={"Origin": "https://sandbox.cds-hooks.org", "Access-Control-Request-Method": "GET"},
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] in ("*", "https://sandbox.cds-hooks.org")

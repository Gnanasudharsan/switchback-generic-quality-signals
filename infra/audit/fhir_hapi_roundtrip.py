"""Round-trip the synthetic FHIR bundle through a local HAPI FHIR R4 server (R-048.D2).

Prerequisite (not started by this script): a local HAPI server, for example
``docker run -d --name switchback-hapi -p 127.0.0.1:8080:8080 hapiproject/hapi:latest``.

Steps, each recorded in ``results/recall/fhir_hapi_roundtrip.json``:

1. ``Bundle/$validate`` on the collection bundle exactly as exported; issues counted by severity.
2. The same entries re-packed as a ``transaction`` bundle (each entry gets
   ``request: POST <resourceType>``) and posted to the server root.
3. If the transaction is accepted: resource counts read back per type, and every
   MedicationDispense checked to point at a Patient and an Organization that exist on the server.

All data is synthetic. The server is local only (bound to 127.0.0.1).
"""

from __future__ import annotations

import collections
import json
import sys
from typing import Any

import httpx

from switchback.provenance import REPO_ROOT, current_provenance, write_results

BASE = "http://127.0.0.1:8080/fhir"
BUNDLE = REPO_ROOT / "sim" / "fhir" / "synthetic_bundle.json"
OUT = REPO_ROOT / "results" / "recall" / "fhir_hapi_roundtrip.json"
HEADERS = {"Content-Type": "application/fhir+json", "Accept": "application/fhir+json"}


def issue_summary(outcome: dict[str, Any]) -> dict[str, Any]:
    """Count OperationOutcome issues by severity and keep the first few messages."""
    issues = outcome.get("issue", []) if outcome.get("resourceType") == "OperationOutcome" else []
    by_severity = collections.Counter(i.get("severity", "unknown") for i in issues)
    examples = [
        {"severity": i.get("severity"), "diagnostics": i.get("diagnostics", "")[:300]}
        for i in issues
        if i.get("severity") in ("error", "fatal")
    ][:5]
    return {"by_severity": dict(by_severity), "error_examples": examples}


def as_transaction(bundle: dict[str, Any]) -> dict[str, Any]:
    """Return a transaction bundle with the same entries, each POSTed to its type."""
    entries = []
    for entry in bundle["entry"]:
        resource_type = entry["resource"]["resourceType"]
        entries.append({**entry, "request": {"method": "POST", "url": resource_type}})
    return {"resourceType": "Bundle", "type": "transaction", "entry": entries}


def count_on_server(client: httpx.Client, resource_type: str) -> int:
    """Total number of resources of one type stored on the server."""
    response = client.get(
        f"{BASE}/{resource_type}",
        params={"_summary": "count", "_total": "accurate"},
        headers={"Cache-Control": "no-cache"},  # HAPI caches search totals for about a minute
    )
    response.raise_for_status()
    return int(response.json()["total"])


def check_references(client: httpx.Client) -> dict[str, int]:
    """Read every MedicationDispense back and check its subject and performer exist."""
    checked = 0
    unresolved = 0
    url: str | None = f"{BASE}/MedicationDispense?_count=200"
    while url:
        page = client.get(url).json()
        for entry in page.get("entry", []):
            resource = entry["resource"]
            refs = [resource["subject"]["reference"]] + [
                p["actor"]["reference"] for p in resource.get("performer", [])
            ]
            for ref in refs:
                checked += 1
                if client.get(f"{BASE}/{ref}").status_code != 200:
                    unresolved += 1
        url = next(
            (link["url"] for link in page.get("link", []) if link["relation"] == "next"), None
        )
    return {"references_checked": checked, "references_unresolved": unresolved}


def main() -> int:
    bundle = json.loads(BUNDLE.read_text(encoding="utf-8"))
    expected = collections.Counter(e["resource"]["resourceType"] for e in bundle["entry"])
    payload: dict[str, Any] = {"bundle": str(BUNDLE.relative_to(REPO_ROOT)), "expected": expected}
    with httpx.Client(headers=HEADERS, timeout=120) as client:
        metadata = client.get(f"{BASE}/metadata").json()
        payload["server"] = {
            "software": metadata.get("software", {}),
            "fhirVersion": metadata.get("fhirVersion"),
        }
        before = {t: count_on_server(client, t) for t in expected}
        payload["counts_before"] = before

        validate = client.post(f"{BASE}/Bundle/$validate", json=bundle)
        payload["validate_collection"] = {
            "http_status": validate.status_code,
            **issue_summary(validate.json()),
        }

        transaction = client.post(BASE, json=as_transaction(bundle))
        body = transaction.json()
        accepted = transaction.status_code == 200 and body.get("type") == "transaction-response"
        payload["transaction"] = {"http_status": transaction.status_code, "accepted": accepted}
        if not accepted:
            payload["transaction"].update(issue_summary(body))
        else:
            statuses = collections.Counter(e["response"]["status"] for e in body["entry"])
            payload["transaction"]["entry_statuses"] = dict(statuses)
            after = {t: count_on_server(client, t) for t in expected}
            payload["counts_added"] = {t: after[t] - before[t] for t in expected}
            payload["counts_match"] = payload["counts_added"] == dict(expected)
            payload["reference_check"] = check_references(client)
    write_results(
        OUT, payload, current_provenance(source_versions={"hapi_image": "hapiproject/hapi:latest"})
    )
    print(json.dumps({k: v for k, v in payload.items() if k != "bundle"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())

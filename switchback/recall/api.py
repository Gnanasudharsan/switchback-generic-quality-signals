"""HTTP API for the recall-response workflow (FastAPI; synthetic data only).

``POST /recall-response`` takes a ``RecallRecord`` and returns the ``RecallResponse``: affected
synthetic members and pharmacies, same-TE-code alternatives, the outreach queue (every item
pending human approval) and the time to list. ``GET /health`` reports the loaded data sizes.

Run locally: ``uv run uvicorn switchback.recall.api:app`` after ``switchback recall demo-data``.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from switchback.recall.catalog import Product, load_catalog
from switchback.recall.response import RecallRecord, RecallResponse, respond
from switchback.recall.synthetic import DispensingData

DEMO_DATA = "data/staged/recall/demo_dispensing.json"


def create_app(data: DispensingData, catalog: list[Product]) -> FastAPI:
    api = FastAPI(
        title="Switchback recall response (synthetic demo)",
        description="Synthetic members and fictional manufacturers only. Not medical advice.",
    )

    @api.get("/health")
    def health() -> dict[str, object]:
        return {
            "synthetic": True,
            "members": len(data.members),
            "pharmacies": len(data.pharmacies),
            "fills": len(data.fills),
            "products": len(catalog),
        }

    @api.post("/recall-response")
    def recall_response(recall: RecallRecord) -> RecallResponse:
        try:
            return respond(recall, data, catalog)
        except ValueError as error:
            raise HTTPException(status_code=422, detail=str(error)) from error

    return api


def _default_app() -> FastAPI:
    from switchback.provenance import REPO_ROOT

    path = REPO_ROOT / DEMO_DATA
    data = (
        DispensingData.load(path)
        if path.exists()
        else DispensingData(members=[], pharmacies=[], fills=[])
    )
    return create_app(data, load_catalog())


app = _default_app()

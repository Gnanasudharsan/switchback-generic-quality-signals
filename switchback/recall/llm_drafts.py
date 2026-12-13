"""Optional model-written English outreach drafts (local model only; Phase 7, D-034).

Uses the already-approved local model (``qwen3:14b`` on Ollama, pinned by digest; owner R-028,
the same client as Phase 4). No hosted API and no new model. The model gets only the facts of a
synthetic recall (product, alternatives) and must return JSON ``{"text": ...}``. Every draft then
goes through the same guardrails as the templates (``outreach.guardrail_problems``): a draft that
fails is **rejected** and the template is used instead. Accepted drafts are still queued as
``pending_human_approval``; nothing is sent. Readability (Flesch Reading Ease and Flesch-Kincaid
grade) is reported for the model draft and the template, side by side.
"""

from __future__ import annotations

from typing import Any

from switchback.recall.catalog import Product
from switchback.recall.outreach import describe, draft_notice, guardrail_problems, readability
from switchback.recall.response import APPROVAL_STATUS, alternatives_for

INSTRUCTIONS = (
    "You write short, plain-language pharmacy messages about a product recall. Use only the "
    "facts given. Write at about a 6th-grade reading level, in 4 to 6 short sentences. Say the "
    "message is a synthetic demo. Name the recalled product and the alternatives exactly as "
    "given. You must include this exact sentence: 'Please talk to your pharmacist or prescriber "
    "about what to do next.' Do not give medical advice: never tell the reader to stop, start, "
    "continue or change a medicine or a dose. Do not say the product is defective, dangerous, "
    "unsafe or contaminated, and do not blame anyone. Return JSON with one field, text."
)
SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"text": {"type": "string"}},
    "required": ["text"],
}


def model_draft(client: Any, recalled: Product, catalog: list[Product]) -> dict[str, Any]:
    """One model draft for a recall of ``recalled``, checked against the guardrails."""
    alternatives = alternatives_for([recalled], catalog)
    facts = (
        f"Recalled product: {describe(recalled)}.\n"
        f"Alternatives with the same FDA therapeutic equivalence rating: "
        f"{'; '.join(describe(a) for a in alternatives)}."
    )
    response = client.generate_json(INSTRUCTIONS, facts, SCHEMA)
    text = str(response.data.get("text", "")).strip()
    problems = guardrail_problems(text, "en")
    template_text, template_scores = draft_notice("en", [recalled], alternatives)
    return {
        "recalled_ndc": recalled.ndc,
        "model": response.model_version,
        "cached": response.from_cache,
        "model_draft": text,
        "guardrail_problems": problems,
        "accepted": not problems,
        "used_text": "model draft" if not problems else "template (model draft rejected)",
        "model_readability": readability(text, "en") if text else None,
        "template_readability": template_scores,
        "template_text": template_text,
        "status": APPROVAL_STATUS,
    }

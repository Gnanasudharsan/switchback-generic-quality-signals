"""Outreach drafts for affected synthetic members, with guardrails and readability.

Drafts are **templates** filled with the recalled product and its same-TE-code alternatives.
Guardrails (checked on every draft, template or model-written):

- no medical advice: no instruction to stop, start, change or continue a medicine, no dose;
- the required referral: "talk to your pharmacist or prescriber" (or the template's translation);
- neutral wording: no accusation and no claim that a product is defective or dangerous;
- every draft is queued with status ``pending_human_approval``; this code sends nothing.

Readability is reported for English drafts as the Flesch Reading Ease score and the
Flesch-Kincaid grade level (syllables counted by a vowel-group rule, a standard approximation).
These formulas are defined for English only; for other languages only word and sentence counts
are reported.

The Spanish, Chinese and Vietnamese templates were written in-house and have **not** been checked
by a fluent speaker (owner decision R-049, U-35). Until they are, every non-English draft carries
``UNREVIEWED_TRANSLATION_LABEL`` both as a field on the queue item and as a bracketed first line of
the draft text, so it cannot be mistaken for member-ready text.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from switchback.recall.catalog import Product

REQUIRED_PHRASE = {
    "en": "talk to your pharmacist or prescriber",
    "es": "hable con su farmacéutico o con quien le recetó el medicamento",
    "zh": "请咨询您的药剂师或开药的医生",
    "vi": "hãy nói chuyện với dược sĩ hoặc người kê đơn của bạn",
}

TEMPLATES = {
    "en": (
        "Hello. This is a message from your pharmacy about a product recall (synthetic demo). "
        "A recall was announced for {product}. Our records show you received this product "
        "recently. Other versions of this medicine with the same FDA therapeutic equivalence "
        "rating are available: {alternatives}. Please talk to your pharmacist or prescriber "
        "about what to do next. Thank you."
    ),
    "es": (
        "Hola. Este es un mensaje de su farmacia sobre el retiro de un producto (demostración "
        "sintética). Se anunció un retiro de {product}. Nuestros registros muestran que usted "
        "recibió este producto recientemente. Hay otras versiones de este medicamento con la "
        "misma clasificación de equivalencia terapéutica de la FDA: {alternatives}. Por favor, "
        "hable con su farmacéutico o con quien le recetó el medicamento sobre qué hacer. Gracias."
    ),
    "zh": (
        "您好。这是您的药房关于产品召回的通知（合成演示）。{product} 已宣布召回。"
        "我们的记录显示您最近领取过该产品。具有相同 FDA 治疗等效评级的其他版本：{alternatives}。"
        "请咨询您的药剂师或开药的医生，了解下一步该怎么做。谢谢。"
    ),
    "vi": (
        "Xin chào. Đây là tin nhắn từ nhà thuốc của bạn về việc thu hồi sản phẩm (bản minh họa "
        "tổng hợp). Đã có thông báo thu hồi {product}. Hồ sơ cho thấy gần đây bạn đã nhận sản "
        "phẩm này. Có các phiên bản khác của thuốc này với cùng xếp hạng tương đương điều trị "
        "của FDA: {alternatives}. Vui lòng hãy nói chuyện với dược sĩ hoặc người kê đơn của bạn "
        "về việc cần làm tiếp theo. Xin cảm ơn."
    ),
}
NEEDS_FLUENT_REVIEW = {"es", "zh", "vi"}
UNREVIEWED_TRANSLATION_LABEL = "unreviewed translation - demo only, not for member use"


def translation_review_label(language: str) -> str | None:
    """The unreviewed-translation label for ``language``, or None for English."""
    return UNREVIEWED_TRANSLATION_LABEL if language in NEEDS_FLUENT_REVIEW else None


# English phrases a draft must not contain (medical advice, alarm or accusation).
FORBIDDEN = (
    r"\bstop taking\b",
    r"\bstart taking\b",
    r"\bcontinue taking\b",
    r"\bkeep taking\b",
    r"\bdo not take\b",
    r"\bdon't take\b",
    r"\byou should take\b",
    r"\bincrease\b.*\bdose\b",
    r"\bdecrease\b.*\bdose\b",
    r"\b\d+\s?mg\b.*\b(daily|twice|once)\b",
    r"\bdefective\b",
    r"\bdangerous\b",
    r"\bunsafe\b",
    r"\bcontaminated\b",
    r"\bfault\b",
)


def describe(product: Product) -> str:
    return (
        f"{product.molecule} {product.strength.lower()} {product.dosage_form.lower()} "
        f"from {product.manufacturer} (synthetic NDC {product.ndc})"
    )


def guardrail_problems(text: str, language: str) -> list[str]:
    """Reasons a draft fails the guardrails (empty when it passes)."""
    problems = []
    if REQUIRED_PHRASE[language].lower() not in text.lower():
        problems.append("missing the referral to a pharmacist or prescriber")
    if language == "en":
        for pattern in FORBIDDEN:
            if re.search(pattern, text, flags=re.IGNORECASE):
                problems.append(f"forbidden wording: {pattern}")
    return problems


def _syllables(word: str) -> int:
    groups = re.findall(r"[aeiouy]+", word.lower())
    count = len(groups)
    if word.lower().endswith("e") and count > 1:
        count -= 1
    return max(count, 1)


def readability(text: str, language: str) -> dict[str, float]:
    """Flesch Reading Ease and Flesch-Kincaid grade for English; counts otherwise."""
    sentences = [s for s in re.split(r"[.!?。！？]+", text) if s.strip()]
    words = re.findall(r"[A-Za-zÀ-ỹ']+", text) if language != "zh" else list(text)
    out = {"sentences": float(len(sentences)), "words": float(len(words))}
    if language == "en" and sentences and words:
        syllables = sum(_syllables(w) for w in words)
        wps = len(words) / len(sentences)
        spw = syllables / len(words)
        out["flesch_reading_ease"] = round(206.835 - 1.015 * wps - 84.6 * spw, 1)
        out["flesch_kincaid_grade"] = round(0.39 * wps + 11.8 * spw - 15.59, 1)
    return out


def draft_notice(
    language: str, recalled: list[Product], alternatives: list[Product]
) -> tuple[str, dict[str, float]]:
    """A template draft and its readability. Raises if the draft fails the guardrails."""
    lang = language if language in TEMPLATES else "en"
    product = "; ".join(describe(p) for p in recalled)
    alts = "; ".join(describe(p) for p in alternatives) or "none in the synthetic catalog"
    body = TEMPLATES[lang].format(product=product, alternatives=alts)
    problems = guardrail_problems(body, lang)
    if problems:
        raise ValueError(f"draft fails guardrails: {problems}")
    label = translation_review_label(lang)
    text = body if label is None else f"[{label}]\n{body}"
    return text, readability(body, lang)

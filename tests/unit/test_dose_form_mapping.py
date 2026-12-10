"""The RxNorm dose-form mapping in code matches the committed document exactly (D-017)."""

from __future__ import annotations

import json
import re

from switchback.provenance import REPO_ROOT


def _code_table() -> dict[str, str | None]:
    text = (REPO_ROOT / "dataform" / "includes" / "dose_form_families.js").read_text("utf-8")
    body = re.search(r"const DOSE_FORM_FAMILY = (\{.*?\});", text, re.DOTALL)
    assert body is not None
    as_json = re.sub(r",\s*}", "}", body.group(1))
    table: dict[str, str | None] = json.loads(as_json)
    return table


def _doc_table() -> dict[str, str | None]:
    text = (REPO_ROOT / "docs" / "rxnorm-dose-form-families.md").read_text("utf-8")
    table: dict[str, str | None] = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 3 and cells[1] in {"TABLET_IR", "TABLET_MR", "CAPSULE_IR", "CAPSULE_MR",
                                            "none"} and not cells[0].startswith("("):  # fmt: skip
            table[cells[0]] = None if cells[1] == "none" else cells[1]
    return table


def test_code_and_document_mappings_are_identical() -> None:
    assert _code_table() == _doc_table()
    assert len(_code_table()) == 17

"""Synthetic product catalog for the recall-response demo (Phase 7; synthetic data only).

Each study molecule of the Phase 6 simulation is sold by the four **fictional** manufacturers.
Every fictional product gets a **synthetic NDC** whose labeler code is checked to be absent from
the real NDC directory and from Medicaid SDUD (``switchback recall catalog`` writes the check to
``results/recall/catalog_check.json``), so a synthetic NDC cannot be mistaken for a real product.

The therapeutic-equivalence (TE) code is a **public fact about the molecule**, read from the FDA
Orange Book for the same ingredient, strength and dosage form ("AB" for both study molecules);
it is not a claim about any fictional product. All fictional products of one molecule share it,
so the alternatives offered after a recall are products with the same TE code.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from switchback.provenance import REPO_ROOT
from switchback.simulate.config import MANUFACTURERS

CATALOG_PATH = REPO_ROOT / "sim" / "catalog" / "products.json"
SYNTHETIC_LABELERS: tuple[str, ...] = ("99901", "99902", "99903", "99904")  # one per manufacturer

# Molecule -> (Orange Book ingredient, strength, dosage form, product code for the NDC).
STUDY_PRODUCTS: dict[str, tuple[str, str, str, str]] = {
    "metformin": ("METFORMIN HYDROCHLORIDE", "500MG", "TABLET", "0101"),
    "amlodipine": ("AMLODIPINE BESYLATE", "EQ 5MG BASE", "TABLET", "0202"),
}
PACKAGE_CODE = "30"  # bottle of 30 (synthetic)


class Product(BaseModel):
    """One fictional product with its synthetic NDC."""

    model_config = ConfigDict(frozen=True)

    ndc: str  # 5-4-2 hyphenated synthetic NDC
    molecule: str
    manufacturer: str  # fictional
    ingredient: str
    strength: str
    dosage_form: str
    te_code: str  # Orange Book TE code of the molecule, strength and form
    synthetic: bool = True


def synthetic_ndc(manufacturer_index: int, molecule: str) -> str:
    """Synthetic NDC in 5-4-2 form, e.g. 99901-0101-30."""
    product_code = STUDY_PRODUCTS[molecule][3]
    return f"{SYNTHETIC_LABELERS[manufacturer_index]}-{product_code}-{PACKAGE_CODE}"


def build_products(te_codes: dict[str, str]) -> list[Product]:
    """Every (molecule, fictional manufacturer) product, given each molecule's TE code."""
    products = []
    for molecule, (ingredient, strength, form, _) in STUDY_PRODUCTS.items():
        for index, manufacturer in enumerate(MANUFACTURERS):
            products.append(
                Product(
                    ndc=synthetic_ndc(index, molecule),
                    molecule=molecule,
                    manufacturer=manufacturer,
                    ingredient=ingredient,
                    strength=strength,
                    dosage_form=form,
                    te_code=te_codes[molecule],
                )
            )
    return products


def load_catalog(path: Path = CATALOG_PATH) -> list[Product]:
    """The committed catalog (built by ``switchback recall catalog``)."""
    rows = json.loads(path.read_text())["products"]
    return [Product.model_validate(row) for row in rows]


def by_ndc(products: list[Product]) -> dict[str, Product]:
    return {p.ndc: p for p in products}

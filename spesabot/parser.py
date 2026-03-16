"""
parser.py — parse a raw product string into (name, store_id, category_id).

Pipeline per ogni prodotto:
  1. lowercase + strip
  2. cerca alias negozio (match più lungo vince)
  3. rimuovi alias dal testo → nome pulito
  4. cerca keyword categoria nel nome pulito (match più lungo vince)
  5. ritorna (name, store_id, category_id)
"""

from __future__ import annotations
from dataclasses import dataclass
from spesabot.db import get_conn


@dataclass
class ParsedItem:
    name: str
    store_id: int | None
    category_id: int | None


# ---------------------------------------------------------------------------
# Cache (ricaricata a ogni parse_product call, ma è leggera)
# ---------------------------------------------------------------------------

def _load_store_aliases() -> list[tuple[str, int]]:
    """Returns list of (alias, store_id) sorted by alias length desc (longest match first)."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT alias, store_id FROM store_aliases ORDER BY LENGTH(alias) DESC"
        ).fetchall()
    return [(r["alias"], r["store_id"]) for r in rows]


def _load_cat_keywords() -> list[tuple[str, int]]:
    """Returns list of (keyword, category_id) sorted by keyword length desc."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT keyword, category_id FROM cat_keywords ORDER BY LENGTH(keyword) DESC"
        ).fetchall()
    return [(r["keyword"], r["category_id"]) for r in rows]


def _default_store_id() -> int:
    """Returns the store_id for 'Consum' (sort_order=1)."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM stores ORDER BY sort_order LIMIT 1"
        ).fetchone()
    return row["id"] if row else 1


def _other_category_id() -> int | None:
    """Returns category_id for 'Altro'."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM categories WHERE sort_order = 99"
        ).fetchone()
    return row["id"] if row else None


# ---------------------------------------------------------------------------
# Core parse logic
# ---------------------------------------------------------------------------

def parse_product(raw: str) -> ParsedItem:
    """Parse a single product string and return a ParsedItem."""
    text = raw.strip().lower()

    # 1. Detect store (longest alias match)
    store_aliases = _load_store_aliases()
    store_id = None
    for alias, sid in store_aliases:
        if alias in text:
            store_id = sid
            # Remove alias from text (and clean up extra spaces)
            text = text.replace(alias, " ").strip()
            # Collapse multiple spaces
            text = " ".join(text.split())
            break

    if store_id is None:
        store_id = _default_store_id()

    # 2. Detect category (longest keyword match)
    cat_keywords = _load_cat_keywords()
    category_id = None
    for keyword, cid in cat_keywords:
        if keyword in text:
            category_id = cid
            break

    if category_id is None:
        category_id = _other_category_id()

    # 3. Name is whatever text remains, normalized
    name = text.strip()

    return ParsedItem(name=name, store_id=store_id, category_id=category_id)


def parse_products(raw: str) -> list[ParsedItem]:
    """Parse a comma-separated list of products."""
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    return [parse_product(p) for p in parts]

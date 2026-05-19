from __future__ import annotations

import re


def _strip_non_ascii(s: str) -> str:
    """Remove non-ASCII characters (emoji, CJK, etc.) and trim whitespace.

    Domain tags use emoji prefixes like "🎨 Design". This normalizes
    them to plain ASCII "Design" for comparison.
    """
    return re.sub(r"[^\x00-\x7F]+", "", s).strip()


def jaccard(set_a: set[str], set_b: set[str]) -> float:
    """Jaccard similarity between two sets. Returns 0.0-1.0."""
    if not set_a and not set_b:
        return 0.0
    union = set_a | set_b
    if not union:
        return 0.0
    return len(set_a & set_b) / len(union)


def keyword_overlap(kw_a: list[str], kw_b: list[str]) -> float:
    """40% weight — Jaccard on keyword sets."""
    return jaccard(set(kw_a), set(kw_b))


def domain_overlap(domain_a: str, domain_b: str) -> float:
    """25% weight — 1.0 if same domain, 0.0 otherwise.

    Domains are normalized by stripping emoji prefixes before comparison,
    so "🎨 Design" and "Design" match as same domain.
    """
    return 1.0 if _strip_non_ascii(domain_a) == _strip_non_ascii(domain_b) else 0.0


def format_overlap(fmts_a: list[str], fmts_b: list[str]) -> float:
    """20% weight — Jaccard on output format sets."""
    return jaccard(set(fmts_a), set(fmts_b))


def scenario_overlap(desc_a: str, desc_b: str, keywords: set[str]) -> float:
    """15% weight — shared keyword density in two descriptions.

    For each keyword in the shared pool, check if it appears in both descriptions.
    Returns ratio of shared-appearing keywords to total unique keywords in pool.
    """
    if not keywords or not desc_a or not desc_b:
        return 0.0
    desc_a_lower = desc_a.lower()
    desc_b_lower = desc_b.lower()
    shared = sum(1 for kw in keywords if kw in desc_a_lower and kw in desc_b_lower)
    return shared / len(keywords)


def compute_overlap(
    keywords_a: list[str],
    keywords_b: list[str],
    domain_a: str,
    domain_b: str,
    formats_a: list[str],
    formats_b: list[str],
    desc_a: str,
    desc_b: str,
) -> dict:
    """Compute 4-layer weighted overlap score between two items.

    Returns dict with per-layer scores and final weighted total.
    """
    kw = keyword_overlap(keywords_a, keywords_b)
    dom = domain_overlap(domain_a, domain_b)
    fmt = format_overlap(formats_a, formats_b)
    all_keywords = set(keywords_a) | set(keywords_b)
    scn = scenario_overlap(desc_a, desc_b, all_keywords)

    total = kw * 0.40 + dom * 0.25 + fmt * 0.20 + scn * 0.15

    return {
        "keyword_score": round(kw, 3),
        "domain_score": round(dom, 3),
        "format_score": round(fmt, 3),
        "scenario_score": round(scn, 3),
        "total": round(total, 3),
    }


def overlap_level(score: float) -> str:
    """Map a 0.0-1.0 overlap score to a human-readable level."""
    if score <= 0.2:
        return "no overlap"
    if score <= 0.4:
        return "lightly related"
    if score <= 0.6:
        return "partial overlap"
    if score <= 0.8:
        return "high overlap"
    return "near duplicate"


def find_overlapping_pairs(items: dict, min_score: float = 0.4) -> list[dict]:
    """Scan all items and return pairs with overlap >= min_score.

    Each item dict must have: name, domain, keywords, output_formats, description.
    """
    item_list = list(items.values())
    pairs = []
    for i in range(len(item_list)):
        for j in range(i + 1, len(item_list)):
            a = item_list[i]
            b = item_list[j]
            result = compute_overlap(
                keywords_a=a.get("keywords", []),
                keywords_b=b.get("keywords", []),
                domain_a=a.get("domain", ""),
                domain_b=b.get("domain", ""),
                formats_a=a.get("output_formats", []),
                formats_b=b.get("output_formats", []),
                desc_a=a.get("description", ""),
                desc_b=b.get("description", ""),
            )
            if result["total"] >= min_score:
                pairs.append({
                    "item_a": a["name"],
                    "item_b": b["name"],
                    "domain": a.get("domain", ""),
                    **result,
                })
    pairs.sort(key=lambda p: p["total"], reverse=True)
    return pairs

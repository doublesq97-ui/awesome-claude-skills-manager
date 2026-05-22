from __future__ import annotations

from .activity import calc_score, load_activity, score_bar
from .overlap import overlap_level


def get_detailed_overlaps(
    items: dict,
    overlap_results: list[tuple[str, float]],
    min_score: float = 0.15,
) -> list[dict]:
    """Convert raw overlap (name, score) tuples into structured display data.

    Each returned dict has: name, description, domain, overlap_score,
    overlap_level, usage_score, usage_bar, times_used.
    Only items with score >= min_score are included, sorted by score descending.
    """
    if not overlap_results:
        return []

    result = []
    for item_name, score in overlap_results:
        if score < min_score:
            continue
        item = items.get(item_name, {})
        result.append({
            "name": item_name,
            "description": _fmt_desc(item.get("description", "")),
            "domain": item.get("domain", ""),
            "overlap_score": round(score, 3),
            "overlap_level": overlap_level(score),
            "usage_score": calc_score(item),
            "usage_bar": score_bar(calc_score(item)),
            "times_used": item.get("times_used", 0),
        })

    result.sort(key=lambda x: x["overlap_score"], reverse=True)
    return result


def _fmt_desc(desc: str) -> str:
    """Truncate description to a reasonable length for display."""
    if not desc:
        return "无描述"
    return desc if len(desc) <= 80 else desc[:77] + "..."


def run_anti_recommend(url: str) -> str:
    """Full evaluation with anti-recommendation alternatives.

    Runs evaluate with anti_recommend enabled. When the verdict is negative,
    a detailed alternatives section is automatically appended showing which
    installed tools cover the same functionality.
    """
    from .evaluate import run_evaluate  # lazy to avoid circular import

    text, struct = run_evaluate(url, with_anti_recommend=True)

    if struct.get("verdict") == "recommend":
        return text

    return text

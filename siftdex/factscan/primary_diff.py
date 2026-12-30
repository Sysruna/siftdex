# SPDX-License-Identifier: Apache-2.0
"""Deterministic Primary-Source Diff Comparator (KO/EN official rebuttal & numeric slot check)."""
from __future__ import annotations

import re
from typing import Any

_KO_DENIAL_RE = re.compile(
    r"(사실과\s*다릅니다|사실이\s*아닙니다|확정된\s*바\s*없|검토한\s*바\s*없|전혀\s*없습니다|보도는\s*오보)",
    re.I,
)
_KO_ASSERT_RE = re.compile(r"(내부적으로\s*확정|이미\s*결정|단독\s*확정|착수하기로)", re.I)
_EN_DENIAL_RE = re.compile(
    r"(no\s+decision\s+has\s+been\s+made|not\s+under\s+consideration|categorically\s+false|fake\s+news|officially\s+denied)",
    re.I,
)
_EN_ASSERT_RE = re.compile(r"(considering\s+a\s+\d+-day|approved\s+plan|confirmed\s+policy)", re.I)
_NUM_UNIT_RE = re.compile(r"\b\d+(?:\.\d+)?(?:\s*(?:%|일|년|원|억원|GW|MW|day|days))?\b", re.I)


def compare_with_primary_source(
    claim_text: str,
    primary_doc: dict[str, Any] | None,
) -> dict[str, Any] | None:
    if not primary_doc:
        return None
    p_text = f"{primary_doc.get('headline', '')} {primary_doc.get('text', '')}"
    rebuttal_hits = _KO_DENIAL_RE.findall(p_text) + _EN_DENIAL_RE.findall(p_text)

    c_nums = set(_NUM_UNIT_RE.findall(claim_text))
    p_nums = set(_NUM_UNIT_RE.findall(p_text))
    numeric_mismatch = bool(c_nums and p_nums and c_nums.isdisjoint(p_nums))
    assertion_vs_denial = bool(rebuttal_hits) and bool(
        _KO_ASSERT_RE.search(claim_text) or _EN_ASSERT_RE.search(claim_text) or rebuttal_hits
    )

    divergence = bool(rebuttal_hits) or assertion_vs_denial or numeric_mismatch
    return {
        "official_domain": str(primary_doc.get("domain") or "korea.kr"),
        "official_url": str(primary_doc.get("url") or ""),
        "divergence_detected": divergence,
        "rebuttal_phrases": [str(x) for x in rebuttal_hits[:6]],
        "summary": (
            "Official primary release contains explicit rebuttal/denial language diverging from the secondary claim."
            if divergence
            else "No conflicting modality or rebuttal pattern detected against primary text."
        ),
    }

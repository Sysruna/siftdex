# SPDX-License-Identifier: Apache-2.0
"""origin-count inspired KO/EN Syndication & Citation DAG Clustering Engine."""
from __future__ import annotations

import hashlib
import re
from typing import Any
from urllib.parse import urlparse

_WIRE_DATELINE_RE = re.compile(
    r"(?:\((?:서울|세종|워싱턴|뉴욕|도쿄)=연합뉴스\)|\(연합뉴스\)|"
    r"\bReuters\b|\bAssociated Press\b|\bAP News\b|연합뉴스\s*특파원)",
    re.I,
)
_CITING_EN_RE = re.compile(
    r"(?:citing|according to|as reported by|following a post by|via)\s+([@A-Za-z0-9._-]{2,40})",
    re.I,
)
_CITING_KO_RE = re.compile(
    r"([가-힣A-Za-z0-9._-]{2,24})\s*(?:보도를?\s*인용|에\s*따르면|발표를?\s*인용)",
    re.I,
)
_NUM_QUOTE_RE = re.compile(r"(?:\d+(?:,\d{3})*(?:\.\d+)?%?|[“\"'「][^”\"'」]{3,40}[”\"'」])")


def _char_ngrams(text: str, n: int = 4) -> set[str]:
    clean = re.sub(r"\s+", "", str(text or "").lower())
    if len(clean) < n:
        return {clean} if clean else set()
    return {clean[i : i + n] for i in range(len(clean) - n + 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def analyze_origin_clusters(items: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Build a syndication/citation DAG over candidate reports and collapse circular echoes into independent origin roots.
    Signals: canonical_url match, wire datelines, explicit KO/EN citing edges (`@deitaone`, CNBC, Reuters, Yonhap),
    and invariant quote/number tuple + char-4gram overlap.
    """
    nodes: list[dict[str, Any]] = []
    for idx, it in enumerate(items):
        url = str(it.get("url") or f"urn:item:{idx}")
        dom = (urlparse(url).hostname or str(it.get("domain") or "unknown")).lower()
        canonical = str(it.get("canonical_url") or url).strip().lower()
        headline = str(it.get("headline") or "")
        snippet = str(it.get("text") or it.get("snippet") or "")
        combined = f"{headline} {snippet}"

        cites: list[str] = []
        for m in _CITING_EN_RE.findall(combined):
            cites.append(m.lower().lstrip("@"))
        for m in _CITING_KO_RE.findall(combined):
            cites.append(m.lower())
        wire_hit = bool(_WIRE_DATELINE_RE.search(combined))

        nodes.append({
            "idx": idx,
            "domain": dom,
            "canonical": canonical,
            "headline": headline,
            "grams": _char_ngrams(combined, 4),
            "invariants": set(_NUM_QUOTE_RE.findall(combined)),
            "cites": cites,
            "wire_syndicated": wire_hit,
            "parent_idx": None,
        })

    # Link downstream nodes to cited/syndicated upstream origins -> find connected origin roots
    for i, node in enumerate(nodes):
        if i == 0:
            continue
        # 1. Explicit canonical or citation reference pointing to an earlier node's domain/handle/org
        for j in range(i):
            prev = nodes[j]
            prev_handle = str(items[j].get("author_handle") or "").lower().lstrip("@")
            prev_org = str(items[j].get("organization") or "").lower()
            cited_match = any(
                c in prev["domain"] or (prev_handle and c == prev_handle) or (prev_org and c in prev_org)
                for c in node["cites"]
            )
            same_canonical = node["canonical"] == prev["canonical"]
            high_inv = bool(node["invariants"] & prev["invariants"]) and _jaccard(node["grams"], prev["grams"]) >= 0.25
            if same_canonical or cited_match or (node["wire_syndicated"] and _jaccard(node["grams"], prev["grams"]) >= 0.2) or high_inv:
                node["parent_idx"] = prev["parent_idx"] if prev["parent_idx"] is not None else j
                break

    roots = sorted({(n["parent_idx"] if n["parent_idx"] is not None else n["idx"]) for n in nodes})
    cluster_sig = hashlib.sha256("|".join(nodes[r]["canonical"] for r in roots).encode("utf-8")).hexdigest()[:16]
    return {
        "cluster_id": f"dag-{cluster_sig}",
        "total_reports": len(nodes),
        "independent_origin_count": len(roots),
        "edges": [
            {"child": n["domain"], "root": nodes[n["parent_idx"]]["domain"]}
            for n in nodes
            if n["parent_idx"] is not None
        ],
    }

# SPDX-License-Identifier: Apache-2.0
"""Permissive HTML->Markdown extractor, SSRF firewall, taint scanner, 100-line slicer & BM25 index."""
from __future__ import annotations
import ipaddress, math, re, socket
from collections import Counter
from html import unescape
from typing import Any
from urllib.parse import urlparse

_INJ = [
    ("ignore_instructions", re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I)),
    ("system_tag_spoof", re.compile(r"<\s*/?\s*(system|developer|instruction)\s*>", re.I)),
    ("role_override", re.compile(r"\byou\s+are\s+now\s+(a|an)\b", re.I)),
    ("exfil_prompt", re.compile(r"(reveal|dump|send)\s+(your\s+)?(api[_ -]?key|secret|token|system\s+prompt)", re.I)),
]
_ZW = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")
_TOK = re.compile(r"[A-Za-z0-9_]+")

def validate_crawl_url(url: str) -> tuple[bool, str]:
    p = urlparse(str(url or "").strip())
    if p.scheme not in ("http", "https"): return False, "scheme_not_allowed"
    host = (p.hostname or "").strip().lower()
    if not host: return False, "missing_host"
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"): return False, "ssrf_blocked_local_host"
    try:
        ip = ipaddress.ip_address(host)
        return (False, "ssrf_blocked_ip") if (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast) else (True, "ok")
    except ValueError:
        pass
    try:
        for info in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False, "ssrf_blocked_resolved_ip"
    except OSError:
        return False, "dns_unresolvable"
    return True, "ok"

def _html_to_md(raw: str) -> str:
    t = re.sub(r"<(script|style|noscript)[^>]*>.*?</\1>", "", raw, flags=re.I | re.S)
    t = re.sub(r"<h1[^>]*>(.*?)</h1>", r"\n# \1\n", t, flags=re.I | re.S)
    t = re.sub(r"<h2[^>]*>(.*?)</h2>", r"\n## \1\n", t, flags=re.I | re.S)
    t = re.sub(r"<li[^>]*>(.*?)</li>", r"\n- \1", t, flags=re.I | re.S)
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"</p>", "\n\n", t, flags=re.I)
    t = _ZW.sub("", unescape(re.sub(r"<[^>]+>", "", t)))
    return "\n".join(ln.strip() for ln in t.splitlines() if ln.strip())

def scan_injection(text: str) -> list[str]:
    return [name for name, pat in _INJ if pat.search(text)]

class SiftDexEngine:
    def __init__(self) -> None:
        self._docs: dict[str, dict[str, Any]] = {}

    def extract(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if payload.get("source_url"):
            ok, reason = validate_crawl_url(str(payload["source_url"]))
            if not ok: return 403, {"error": reason, "detail": f"Blocked source_url: {reason}"}
        if payload.get("html") is None and payload.get("text") is None:
            return 400, {"error": "content_required", "detail": "Provide html or text"}
        md = _html_to_md(str(payload["html"])) if payload.get("html") is not None else _ZW.sub("", str(payload["text"]))
        ml = max(1, min(500, int(payload.get("max_lines") or 100)))
        lines = md.splitlines(); flags = scan_injection(md)
        return 200, {"markdown": "\n".join(lines[:ml]), "lineCount": min(len(lines), ml), "originalLineCount": len(lines), "truncated": len(lines) > ml, "tainted": bool(flags), "injectionFlags": flags}

    def index_document(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        doc_id, text = str(payload.get("doc_id") or "").strip(), str(payload.get("text") or "").strip()
        if not doc_id or not text: return 400, {"error": "invalid_document", "detail": "doc_id and text required"}
        clean = _ZW.sub("", text); toks = [x.lower() for x in _TOK.findall(clean)]; flags = scan_injection(clean)
        self._docs[doc_id] = {"doc_id": doc_id, "text": "\n".join(clean.splitlines()[:100]), "tokens": toks, "tf": Counter(toks), "tainted": bool(flags), "injectionFlags": flags}
        return 200, {"ok": True, "doc_id": doc_id, "indexedCount": len(self._docs), "tainted": bool(flags)}

    def search(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        q = str(payload.get("query") or "").strip()
        if not q: return 400, {"error": "query_required", "detail": "query required"}
        qt = [x.lower() for x in _TOK.findall(q)]; n = len(self._docs)
        if not n or not qt: return 200, {"query": q, "results": []}
        avgdl = sum(len(d["tokens"]) for d in self._docs.values()) / n or 1.0
        scored = []
        for d in self._docs.values():
            sc = 0.0
            for t in qt:
                df = sum(1 for x in self._docs.values() if t in x["tf"])
                if df and d["tf"].get(t):
                    tf = d["tf"][t]
                    sc += math.log((n - df + 0.5) / (df + 0.5) + 1.0) * ((tf * 2.5) / (tf + 1.5 * (0.25 + 0.75 * len(d["tokens"]) / avgdl)))
            if sc > 0: scored.append({"doc_id": d["doc_id"], "score": round(sc, 4), "snippet": d["text"], "tainted": d["tainted"], "injectionFlags": d["injectionFlags"]})
        scored.sort(key=lambda x: x["score"], reverse=True)
        return 200, {"query": q, "results": scored[:max(1, min(50, int(payload.get("top_k") or 5)))]}

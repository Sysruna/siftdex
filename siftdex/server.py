# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations
from typing import Any
from siftdex.core import SiftDexEngine
from siftdex.http_base import make_handler, problem_json

TOOLS = [
    {"name": "siftdex_extract", "description": "Clean HTML/text to Markdown, slice <=100 lines, check SSRF & taint.", "inputSchema": {"type": "object"}},
    {"name": "siftdex_index", "description": "Index document into local BM25 store.", "inputSchema": {"type": "object", "required": ["doc_id", "text"]}},
    {"name": "siftdex_search", "description": "BM25 search returning <=100-line snippets.", "inputSchema": {"type": "object", "required": ["query"]}},
]

def create_handler():
    eng = SiftDexEngine()
    def call_tool(name: str, args: dict[str, Any]):
        m = {"siftdex_extract": eng.extract, "siftdex_index": eng.index_document, "siftdex_search": eng.search}
        return m[name](args) if name in m else (404, {"error": "unknown_tool", "detail": name})
    def route(method: str, path: str, body: dict[str, Any], tid: str):
        m = {("POST", "/v1/extract"): eng.extract, ("POST", "/v1/index/documents"): eng.index_document, ("POST", "/v1/search"): eng.search}
        if (method, path) in m:
            st, d = m[(method, path)](body)
            return (st, problem_json(st, d["error"], "Error", d["detail"], path, tid), True) if st >= 400 else (st, d, False)
        return None
    return make_handler(TOOLS, call_tool, route)

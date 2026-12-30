# SPDX-License-Identifier: Apache-2.0
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_DATA_DIR = Path(__file__).resolve().parent / "data"


def load_source_packs(pack_ids: list[str] | None = None) -> dict[str, dict[str, str]]:
    """Return domain -> {tier, organization, jurisdiction, language} lookup map."""
    target = pack_ids or ["kr", "us"]
    out: dict[str, dict[str, str]] = {}
    for pid in target:
        p = _DATA_DIR / f"{pid}.json"
        if not p.is_file():
            continue
        raw = json.loads(p.read_text(encoding="utf-8"))
        jur = str(raw.get("jurisdiction") or pid.upper())
        for src in raw.get("sources") or []:
            dom = str(src["domain"]).lower().strip()
            out[dom] = {
                "tier": str(src["tier"]),
                "organization": str(src["organization"]),
                "jurisdiction": jur,
                "language": str(src.get("language") or "en"),
            }
    return out

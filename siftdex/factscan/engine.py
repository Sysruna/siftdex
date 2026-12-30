# SPDX-License-Identifier: Apache-2.0
"""FactScan Stage-1 Incubation Orchestrator (Fail-Closed + headline_only + citation DAG + Primary Diff)."""
from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import urlparse

from siftdex.core import _html_to_md, scan_injection, validate_crawl_url
from siftdex.factscan.origin_dag import analyze_origin_clusters
from siftdex.factscan.packs import load_source_packs
from siftdex.factscan.primary_diff import compare_with_primary_source
from siftdex.factscan.provenance import evaluate_media_and_domain_provenance
from siftdex.factscan.store import HeadlineOnlyStore, utc_iso

LEGAL_DISCLAIMER = (
    "Observable provenance and cross-source text alignment metrics only; "
    "not an editorial verdict, defamation claim, or legal determination of falsity."
)


class FactScanEngine:
    def __init__(self, db_path: str = ":memory:") -> None:
        self.store = HeadlineOnlyStore(db_path=db_path)
        self.packs = load_source_packs(["kr", "us"])

    def scan_artifact(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        url = str(payload.get("url") or "").strip()
        if not url:
            return 400, {"error": "url_required", "detail": "Provide artifact url"}

        # Enforce siftdex SSRF firewall if network-shaped http(s) URL is passed and not bypassed by test harness
        if not payload.get("skip_dns_check", False):
            ok_ssrf, reason = validate_crawl_url(url)
            if not ok_ssrf and reason != "dns_unresolvable":
                return 403, {"error": reason, "detail": f"Blocked by SSRF firewall: {reason}"}

        domain = (urlparse(url).hostname or str(payload.get("domain") or "unknown")).lower()
        headline_raw = str(payload.get("headline") or payload.get("title") or "Untitled claim")
        body_raw = str(payload.get("text") or "")
        if payload.get("html"):
            body_raw = _html_to_md(str(payload["html"]))

        # Screen for prompt injection & enforce 120-char copyrighted snippet safety cap
        inj_flags = scan_injection(f"{headline_raw}\n{body_raw}")
        short_span = body_raw.strip().replace("\n", " ")[:120]

        coverage = payload.get("coverage") or {"status": "complete", "mode": str(payload.get("mode") or "deterministic")}
        cov_status = str(coverage.get("status") or "complete")
        cov_mode = str(coverage.get("mode") or payload.get("mode") or "deterministic")
        failed_sources = [str(s) for s in (coverage.get("failed_sources") or [])]

        corroborating = list(payload.get("corroborating_reports") or [])
        all_items = [{"url": url, "domain": domain, "headline": headline_raw, "text": body_raw, **({"author_handle": payload["author_handle"]} if payload.get("author_handle") else {}), **({"organization": payload["organization"]} if payload.get("organization") else {})}] + corroborating
        dag = analyze_origin_clusters(all_items)

        primary_doc = payload.get("primary_source")
        primary_diff = compare_with_primary_source(f"{headline_raw} {body_raw}", primary_doc)
        prov = evaluate_media_and_domain_provenance(url, payload.get("media_meta"), self.packs)
        if inj_flags:
            prov["warnings"].extend([f"injection_flag:{f}" for f in inj_flags])

        # Fail-Closed invariant: any outage or tier0 failure in official_only mode MUST emit indeterminate_due_to_outage
        tier0_required_failed = bool(payload.get("official_only")) and (
            primary_doc is None or bool(failed_sources)
        )
        if cov_status == "failed" or tier0_required_failed:
            evidence_state = "indeterminate_due_to_outage"
        elif primary_diff and primary_diff["divergence_detected"]:
            evidence_state = "primary_text_divergence"
        elif primary_diff and not primary_diff["divergence_detected"]:
            evidence_state = "primary_aligned"
        elif dag["independent_origin_count"] == 1 and len(all_items) > 1:
            evidence_state = "single_origin_cluster"
        elif dag["independent_origin_count"] >= 2:
            evidence_state = "primary_aligned"
        else:
            evidence_state = "no_additional_origin_in_window"

        supersedes = payload.get("supersedes_receipt_id")
        card_id = f"fsc-{uuid.uuid4()}"
        now = utc_iso()
        card = {
            "schema_version": "factscan.evidence_card/0.1",
            "card_id": card_id,
            "evidence_state": evidence_state,
            "independent_origin_count": int(dag["independent_origin_count"]),
            "headline": headline_raw[:300],
            "article_short_span": short_span,
            "storage_policy": "headline_only",
            "primary_source_diff": primary_diff,
            "coverage": {
                "status": cov_status if not tier0_required_failed else "failed",
                "mode": cov_mode if cov_mode in ("deterministic", "hybrid", "deep") else "deterministic",
                "failed_sources": failed_sources,
            },
            "provenance_signals": prov,
            "disclaimer": LEGAL_DISCLAIMER,
            "supersedes_receipt_id": supersedes,
            "sqlite_version_warning": self.store.sqlite_warning,
            "created_at": now,
        }
        rcpt = self.store.record_scan(
            url=url,
            domain=domain,
            headline=headline_raw,
            short_span=short_span,
            cluster_id=dag["cluster_id"],
            evidence_state=evidence_state,
            card_payload=card,
            supersedes_receipt_id=supersedes,
        )
        card["receipt_id"] = rcpt["receipt_id"]
        card["origin_dag"] = dag
        return 200, card

    def search_evidence(self, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        q = str(payload.get("query") or "").strip()
        lim = int(payload.get("limit") or 20)
        rows = self.store.search(q, lim)
        return 200, {"count": len(rows), "storage_policy": "headline_only", "items": rows}

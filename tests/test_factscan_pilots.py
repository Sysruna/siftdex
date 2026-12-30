# SPDX-License-Identifier: Apache-2.0
"""Week-1 Pilot Tests & Chaos Fail-Closed Verification for siftdex.factscan (Stage-1 Incubation)."""
from __future__ import annotations

import json
import unittest

from siftdex.factscan.engine import FactScanEngine


class FactscanPilotTests(unittest.TestCase):
    def setUp(self) -> None:
        self.eng = FactScanEngine(db_path=":memory:")

    # Pilot 1: July 2026 MOTIR RE100 nuclear power claim vs korea.kr official rebuttal
    def test_pilot_1_motir_korea_kr_primary_source_diff_and_headline_only_cap(self) -> None:
        long_body = "산업부가 RE100 산단에 신규 원전을 배치하기로 내부적으로 확정했다는 보도가 나왔습니다. " + ("중복본문텍스트 " * 40)
        st, card = self.eng.scan_artifact({
            "url": "https://news.example.com/article/motir-re100",
            "headline": "[단독] 산업부, RE100 산단 원자력 도입 내부적으로 확정",
            "text": long_body,
            "skip_dns_check": True,
            "primary_source": {
                "domain": "korea.kr",
                "url": "https://www.korea.kr/briefing/pressReleaseView.do?newsId=156700001",
                "headline": "[보도설명] RE100 산단 원전 배치는 확정된 바 없습니다",
                "text": "해당 기사 내용은 사실과 다릅니다. 관계 부처 협의 중이나 확정된 바 없음.",
            },
        })
        self.assertEqual(st, 200)
        self.assertEqual(card["evidence_state"], "primary_text_divergence")
        self.assertTrue(card["primary_source_diff"]["divergence_detected"])
        self.assertEqual(card["storage_policy"], "headline_only")
        self.assertLessEqual(len(card["article_short_span"]), 120)
        stored = self.eng.search_evidence({})[1]["items"][0]
        self.assertLessEqual(len(stored["article_short_span"]), 120)
        self.assertNotIn("body", stored)
        self.assertNotIn("isFake", card)

    # Pilot 2: April 7, 2025 "90-day tariff pause" circular reporting collapse + v0.2.2 superseding retraction
    def test_pilot_2_tariff_pause_circular_reporting_and_superseding_receipt(self) -> None:
        st1, card1 = self.eng.scan_artifact({
            "url": "https://x.com/deitaone/status/1909240001",
            "author_handle": "deitaone",
            "organization": "Walter Bloomberg",
            "headline": "HASSETT: TRUMP CONSIDERING A 90-DAY PAUSE IN TARIFFS FOR ALL COUNTRIES EXCEPT CHINA",
            "text": "White House NEC director reportedly mentions 90-day pause in tariffs.",
            "skip_dns_check": True,
            "corroborating_reports": [
                {
                    "url": "https://www.cnbc.com/2025/04/07/tariff-pause-report",
                    "organization": "CNBC",
                    "headline": "Stocks spike on headline following a post by @deitaone about 90-day tariff pause",
                    "text": "Citing deitaone headlines mentioning a 90-day pause in tariffs.",
                },
                {
                    "url": "https://www.reuters.com/markets/tariff-pause-echo",
                    "organization": "Reuters",
                    "headline": "Markets whip after CNBC headline on tariff pause",
                    "text": "Following CNBC citing deitaone, traders priced in a 90-day pause.",
                },
            ],
        })
        self.assertEqual(st1, 200)
        self.assertEqual(card1["evidence_state"], "single_origin_cluster")
        self.assertEqual(card1["independent_origin_count"], 1)

        # Follow-up scan after White House official "fake news" denial -> supersedes R1 without deleting R1
        st2, card2 = self.eng.scan_artifact({
            "url": "https://x.com/deitaone/status/1909240001",
            "headline": "TARIFF PAUSE REPORT OFFICIALLY DENIED",
            "text": "Initial post echoed before White House press denial.",
            "skip_dns_check": True,
            "supersedes_receipt_id": card1["receipt_id"],
            "primary_source": {
                "domain": "whitehouse.gov",
                "url": "https://www.whitehouse.gov/briefing/clarification",
                "headline": "Official Denial: Tariff Pause Report is Fake News",
                "text": "No decision has been made; report is fake news and officially denied.",
            },
        })
        self.assertEqual(st2, 200)
        self.assertEqual(card2["evidence_state"], "primary_text_divergence")
        self.assertEqual(card2["supersedes_receipt_id"], card1["receipt_id"])
        rcpt_rows = self.eng.store._conn.execute("SELECT receipt_id, supersedes_receipt_id FROM factscan_receipts ORDER BY seq ASC").fetchall()
        self.assertEqual(len(rcpt_rows), 2)
        self.assertEqual(rcpt_rows[1]["supersedes_receipt_id"], card1["receipt_id"])

    # Pilot 3: C2PA 4-mode provenance matrix + social strip safety + Fail-Closed outage test
    def test_pilot_3_c2pa_modes_and_chaos_fail_closed_outage(self) -> None:
        # 1) Valid signed
        _, c_valid = self.eng.scan_artifact({
            "url": "https://apnews.com/media/1", "headline": "Signed photo", "skip_dns_check": True,
            "media_meta": {"c2pa_state": "valid", "ocsp_checked": True},
        })
        self.assertEqual(c_valid["provenance_signals"]["c2pa_status"], "valid")

        # 2) Tampered bytes
        _, c_tampered = self.eng.scan_artifact({
            "url": "https://news.example.com/media/2", "headline": "Tampered photo", "skip_dns_check": True,
            "media_meta": {"c2pa_state": "tampered", "ocsp_checked": True},
        })
        self.assertEqual(c_tampered["provenance_signals"]["c2pa_status"], "tampered")

        # 3) Untrusted/expired cert with OCSP unchecked warning
        _, c_cert = self.eng.scan_artifact({
            "url": "https://news.example.com/media/3", "headline": "Expired cert photo", "skip_dns_check": True,
            "media_meta": {"c2pa_state": "cert_untrusted_or_expired", "ocsp_checked": False},
        })
        self.assertEqual(c_cert["provenance_signals"]["c2pa_status"], "cert_untrusted_or_expired")
        self.assertIn("ocsp_revocation_not_checked_warning", c_cert["provenance_signals"]["warnings"])

        # 4) Stripped on Instagram/X CDN -> provenance_likely_stripped_by_platform (never false tampered!)
        _, c_stripped = self.eng.scan_artifact({
            "url": "https://pbs.twimg.com/media/abc.jpg", "headline": "Reshared on X", "skip_dns_check": True,
            "media_meta": {"c2pa_state": "missing"},
        })
        self.assertEqual(c_stripped["provenance_signals"]["c2pa_status"], "provenance_likely_stripped_by_platform")

        # 5) Chaos outage injection -> 0% leak to no_additional_origin_in_window
        _, c_outage = self.eng.scan_artifact({
            "url": "https://news.example.com/chaos", "headline": "Policy rumor", "skip_dns_check": True,
            "official_only": True,
            "coverage": {"status": "failed", "mode": "deterministic", "failed_sources": ["korea.kr"]},
        })
        self.assertEqual(c_outage["evidence_state"], "indeterminate_due_to_outage")


if __name__ == "__main__":
    unittest.main()

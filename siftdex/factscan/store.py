# SPDX-License-Identifier: Apache-2.0
"""Headline-only SQLite single-writer WAL ledger + append-only v0.2.2 receipts (zero full-body storage)."""
from __future__ import annotations

import contextlib
import hashlib
import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Iterator

MIN_RECOMMENDED_SQLITE = (3, 51, 3)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS scanned_headlines (
    item_id TEXT PRIMARY KEY,
    url_sha256 TEXT NOT NULL,
    canonical_domain TEXT NOT NULL,
    headline TEXT NOT NULL,
    article_short_span TEXT NOT NULL CHECK (length(article_short_span) <= 120),
    origin_cluster_id TEXT NOT NULL,
    evidence_state TEXT NOT NULL,
    receipt_id TEXT NOT NULL,
    supersedes_receipt_id TEXT,
    tombstone_redacted INTEGER NOT NULL DEFAULT 0 CHECK (tombstone_redacted IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS factscan_receipts (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    receipt_id TEXT UNIQUE NOT NULL,
    receipt_version TEXT NOT NULL DEFAULT '0.2.2',
    receipt_type TEXT NOT NULL,
    supersedes_receipt_id TEXT,
    payload_digest TEXT NOT NULL,
    prev_digest TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    tombstone_redacted INTEGER NOT NULL DEFAULT 0 CHECK (tombstone_redacted IN (0, 1)),
    issued_at TEXT NOT NULL
);
"""


def utc_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class HeadlineOnlyStore:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self._lock = threading.Lock()
        self.sqlite_warning: str | None = None
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, isolation_level=None, check_same_thread=False, timeout=10.0)
        self._conn.row_factory = sqlite3.Row
        ver = sqlite3.sqlite_version_info
        if ver < MIN_RECOMMENDED_SQLITE:
            self.sqlite_warning = f"SQLite {sqlite3.sqlite_version} < 3.51.3 recommended operational baseline; continuing with single-writer WAL serialization."
        self._conn.execute("PRAGMA foreign_keys = ON;")
        if self.db_path != ":memory:":
            self._conn.execute("PRAGMA journal_mode = WAL;")
        self._conn.execute("PRAGMA busy_timeout = 5000;")
        self._conn.execute("PRAGMA secure_delete = ON;")
        self._conn.executescript(_SCHEMA)

    def close(self) -> None:
        try:
            self._conn.close()
        except Exception:
            pass

    @contextlib.contextmanager
    def write_tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE;")
            try:
                yield self._conn
                self._conn.execute("COMMIT;")
            except Exception:
                self._conn.execute("ROLLBACK;")
                raise

    def record_scan(
        self,
        *,
        url: str,
        domain: str,
        headline: str,
        short_span: str,
        cluster_id: str,
        evidence_state: str,
        card_payload: dict[str, Any],
        supersedes_receipt_id: str | None = None,
    ) -> dict[str, Any]:
        # Hard copyright safety invariant: truncate article_short_span strictly <= 120 chars; NEVER persist full body!
        clipped_span = str(short_span or "")[:120]
        url_hash = hashlib.sha256(str(url).encode("utf-8")).hexdigest()
        receipt_id = f"fs-rcpt-{uuid.uuid4()}"
        issued_at = utc_iso()
        canonical_json = json.dumps(card_payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        payload_digest = "sha256:" + hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

        with self.write_tx() as tx:
            prev_row = tx.execute("SELECT payload_digest FROM factscan_receipts ORDER BY seq DESC LIMIT 1").fetchone()
            prev_digest = str(prev_row["payload_digest"]) if prev_row else ("sha256:" + ("0" * 64))
            tx.execute(
                """
                INSERT INTO factscan_receipts(
                    receipt_id, receipt_version, receipt_type, supersedes_receipt_id, payload_digest, prev_digest, payload_json, issued_at
                ) VALUES (?, '0.2.2', 'decision', ?, ?, ?, ?, ?)
                """,
                (receipt_id, supersedes_receipt_id, payload_digest, prev_digest, canonical_json, issued_at),
            )
            tx.execute(
                """
                INSERT INTO scanned_headlines(
                    item_id, url_sha256, canonical_domain, headline, article_short_span,
                    origin_cluster_id, evidence_state, receipt_id, supersedes_receipt_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"fs-{uuid.uuid4()}",
                    url_hash,
                    domain.lower(),
                    str(headline)[:300],
                    clipped_span,
                    cluster_id,
                    evidence_state,
                    receipt_id,
                    supersedes_receipt_id,
                    issued_at,
                ),
            )
        return {"receipt_id": receipt_id, "payload_digest": payload_digest, "prev_digest": prev_digest, "issued_at": issued_at}

    def tombstone_redact(self, url: str) -> int:
        url_hash = hashlib.sha256(str(url).encode("utf-8")).hexdigest()
        with self.write_tx() as tx:
            cur = tx.execute(
                "UPDATE scanned_headlines SET headline='[tombstone_redacted]', article_short_span='[redacted]', tombstone_redacted=1 WHERE url_sha256=?",
                (url_hash,),
            )
            return cur.rowcount

    def search(self, query: str = "", limit: int = 20) -> list[dict[str, Any]]:
        q = f"%{query.strip().lower()}%"
        rows = self._conn.execute(
            "SELECT * FROM scanned_headlines WHERE tombstone_redacted = 0 AND lower(headline) LIKE ? ORDER BY created_at DESC LIMIT ?",
            (q, max(1, min(50, limit))),
        ).fetchall()
        return [dict(r) for r in rows]

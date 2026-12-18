from __future__ import annotations

import contextlib
import hashlib
import os
import sqlite3
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "translator_cache.db"


def compute_segment_hash(text: str, src_lang: str, dst_lang: str, glossary_sig: str = "") -> str:
    """Create a deterministic SHA-256 hash for a normalized text segment."""
    normalized = " ".join(text.strip().split())
    payload = f"{src_lang.lower()}->{dst_lang.lower()}::{glossary_sig}::{normalized}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class CacheDB:
    """Thread-safe SQLite storage for translation cache, HTTP cache, glossary, and token metrics."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        raw_path = db_path or os.getenv("TRANSLATOR_DB_PATH") or DEFAULT_DB_PATH
        self.db_path = Path(raw_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    @contextlib.contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS translation_cache (
                    hash_key TEXT PRIMARY KEY,
                    src_lang TEXT NOT NULL,
                    dst_lang TEXT NOT NULL,
                    source_text TEXT NOT NULL,
                    translated_text TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    tokens_estimated INTEGER NOT NULL DEFAULT 0,
                    hit_count INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS http_cache (
                    url_hash TEXT PRIMARY KEY,
                    url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    fetched_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS glossary (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_name TEXT NOT NULL DEFAULT 'default',
                    source_term TEXT NOT NULL,
                    thai_term TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    UNIQUE(project_name, source_term)
                );

                CREATE TABLE IF NOT EXISTS usage_metrics (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    api_calls INTEGER NOT NULL DEFAULT 0,
                    segments_translated INTEGER NOT NULL DEFAULT 0,
                    cache_hits INTEGER NOT NULL DEFAULT 0,
                    input_tokens_used INTEGER NOT NULL DEFAULT 0,
                    output_tokens_used INTEGER NOT NULL DEFAULT 0,
                    tokens_saved_by_cache INTEGER NOT NULL DEFAULT 0,
                    tokens_saved_by_batching INTEGER NOT NULL DEFAULT 0,
                    rate_limit_waits INTEGER NOT NULL DEFAULT 0
                );

                INSERT OR IGNORE INTO usage_metrics (id) VALUES (1);
                """
            )
            cur = conn.execute("SELECT COUNT(*) AS cnt FROM glossary")
            if cur.fetchone()["cnt"] == 0:
                seed_terms = [
                    ("default", "天魔神功", "วิชาเทพมารสวรรค์", "จีนกำลังภายใน (Wuxia/Xianxia)"),
                    ("default", "헌터 협회", "สมาคมฮันเตอร์", "มังฮวาเกาหลี (Hunter/Gate)"),
                    ("default", "魔王城", "ปราสาทจอมมาร", "ไลท์โนเวล/มังงะญี่ปุ่น"),
                    ("default", "Aether Blade", "ดาบอีเธอร์", "นิยายแฟนตาซีอังกฤษ"),
                ]
                conn.executemany(
                    "INSERT OR IGNORE INTO glossary (project_name, source_term, thai_term, notes) VALUES (?, ?, ?, ?)",
                    seed_terms,
                )

    def get_translation(self, hash_key: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM translation_cache WHERE hash_key = ?",
                (hash_key,),
            ).fetchone()
            if not row:
                return None
            tokens_est = int(row["tokens_estimated"])
            conn.execute(
                "UPDATE translation_cache SET hit_count = hit_count + 1 WHERE hash_key = ?",
                (hash_key,),
            )
            conn.execute(
                """
                UPDATE usage_metrics
                SET cache_hits = cache_hits + 1,
                    tokens_saved_by_cache = tokens_saved_by_cache + ?
                WHERE id = 1
                """,
                (tokens_est,),
            )
            return dict(row)

    def put_translations(self, entries: list[dict[str, Any]]) -> None:
        if not entries:
            return
        now = time.time()
        with self._lock, self._connect() as conn:
            conn.executemany(
                """
                INSERT OR REPLACE INTO translation_cache
                (hash_key, src_lang, dst_lang, source_text, translated_text, provider, tokens_estimated, hit_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, COALESCE((SELECT hit_count FROM translation_cache WHERE hash_key = ?), 0), ?)
                """,
                [
                    (
                        e["hash_key"],
                        e["src_lang"],
                        e["dst_lang"],
                        e["source_text"],
                        e["translated_text"],
                        e["provider"],
                        int(e.get("tokens_estimated", 0)),
                        e["hash_key"],
                        now,
                    )
                    for e in entries
                ],
            )

    def get_http_cache(self, url: str, max_age_seconds: int = 86400) -> dict[str, Any] | None:
        url_hash = hashlib.sha256(url.strip().encode("utf-8")).hexdigest()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM http_cache WHERE url_hash = ?",
                (url_hash,),
            ).fetchone()
            if not row:
                return None
            if (time.time() - float(row["fetched_at"])) > max_age_seconds:
                return None
            return dict(row)

    def put_http_cache(self, url: str, title: str, content: str) -> None:
        url_hash = hashlib.sha256(url.strip().encode("utf-8")).hexdigest()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO http_cache (url_hash, url, title, content, fetched_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (url_hash, url.strip(), title, content, time.time()),
            )

    def list_glossary(self, project_name: str = "default") -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT id, project_name, source_term, thai_term, notes FROM glossary WHERE project_name = ? ORDER BY id DESC",
                (project_name,),
            ).fetchall()
            return [dict(r) for r in rows]

    def upsert_glossary(
        self,
        source_term: str,
        thai_term: str,
        notes: str = "",
        project_name: str = "default",
    ) -> dict[str, Any]:
        src = source_term.strip()
        dst = thai_term.strip()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO glossary (project_name, source_term, thai_term, notes)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(project_name, source_term)
                DO UPDATE SET thai_term = excluded.thai_term, notes = excluded.notes
                """,
                (project_name, src, dst, notes.strip()),
            )
            row = conn.execute(
                "SELECT id, project_name, source_term, thai_term, notes FROM glossary WHERE project_name = ? AND source_term = ?",
                (project_name, src),
            ).fetchone()
            return dict(row)

    def delete_glossary(self, term_id: int) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM glossary WHERE id = ?", (term_id,))
            return cur.rowcount > 0

    def record_api_usage(
        self,
        api_calls: int,
        segments_translated: int,
        input_tokens: int,
        output_tokens: int,
        tokens_saved_by_batching: int,
        rate_limit_waits: int = 0,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE usage_metrics
                SET api_calls = api_calls + ?,
                    segments_translated = segments_translated + ?,
                    input_tokens_used = input_tokens_used + ?,
                    output_tokens_used = output_tokens_used + ?,
                    tokens_saved_by_batching = tokens_saved_by_batching + ?,
                    rate_limit_waits = rate_limit_waits + ?
                WHERE id = 1
                """,
                (
                    api_calls,
                    segments_translated,
                    input_tokens,
                    output_tokens,
                    max(0, tokens_saved_by_batching),
                    rate_limit_waits,
                ),
            )

    def get_metrics(self) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            metrics = dict(conn.execute("SELECT * FROM usage_metrics WHERE id = 1").fetchone())
            cached_entries = conn.execute("SELECT COUNT(*) AS cnt FROM translation_cache").fetchone()["cnt"]
            metrics["cached_unique_segments"] = int(cached_entries)
            total_used = metrics["input_tokens_used"] + metrics["output_tokens_used"]
            total_saved = metrics["tokens_saved_by_cache"] + metrics["tokens_saved_by_batching"]
            denom = total_used + total_saved
            metrics["savings_percentage"] = round((total_saved / denom) * 100, 1) if denom > 0 else 0.0
            return metrics

from __future__ import annotations

import asyncio
import sys
import tempfile
import unittest
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.cache_db import CacheDB
from app.core.rate_limiter import (
    AsyncQuotaGuard,
    RateLimitCircuitOpenError,
    RetryableRateLimitError,
)
from app.main import app
from app.services.comic_pipeline import (
    ComicTranslationPipeline,
    THAI_COMBINING_CHARS,
    generate_sample_comic_bytes,
    load_thai_font,
    wrap_thai_aware_text,
)
from app.services.ingestion import fetch_open_content_url
from app.services.translator import (
    HybridTranslationService,
    filter_dynamic_glossary,
    pack_numbered_batches,
    unpack_numbered_response,
)


class TranslatorCaseStudyTestSuite(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_cache.db"
        self.cache_db = CacheDB(db_path=self.db_path)
        self.guard = AsyncQuotaGuard(max_rpm=5, max_tpm=50_000, window_seconds=1.0, circuit_cooldown_seconds=5.0)
        self.translator = HybridTranslationService(cache_db=self.cache_db, quota_guard=self.guard)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_numbered_batch_pack_and_unpack(self) -> None:
        indexed = [(i, f"Paragraph number {i}") for i in range(5)]
        batches = pack_numbered_batches(indexed, max_items_per_batch=3)
        self.assertEqual(len(batches), 2)

        simulated_llm_output = "[[1]] ย่อหน้าที่หนึ่ง\n[[2]] ย่อหน้าที่สอง\nบรรทัดต่อมา\n[[3]] ย่อหน้าที่สาม"
        unpacked = unpack_numbered_response(simulated_llm_output, expected_count=3)
        self.assertEqual(unpacked, ["ย่อหน้าที่หนึ่ง", "ย่อหน้าที่สอง\nบรรทัดต่อมา", "ย่อหน้าที่สาม"])

    async def test_dynamic_glossary_and_cache_hit_zero_tokens(self) -> None:
        glossary = self.cache_db.list_glossary()
        segments = [
            "夜色如墨，寒风在山谷间呼啸。",
            "***",
            "林轩站在悬崖边，手中紧握着古老的卷轴。上面记载着失传已久的「天魔神功」。",
        ]
        matched, _ = filter_dynamic_glossary(segments, glossary)
        # Only the Chinese term 天魔神功 appears in segments (1 out of 4 default terms)
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["source_term"], "天魔神功")

        first_run = await self.translator.translate_segments(
            segments=segments,
            src_lang="zh",
            provider="demo",
        )
        self.assertEqual(first_run["summary"]["bypassed_dividers"], 1)
        self.assertEqual(first_run["summary"]["newly_translated"], 2)
        self.assertEqual(first_run["summary"]["cache_hits"], 0)
        self.assertIn("วิชาเทพมารสวรรค์", first_run["segments"][2]["translated"])

        # Second identical run must hit SQLite cache 100% (0 new segments translated)
        second_run = await self.translator.translate_segments(
            segments=segments,
            src_lang="zh",
            provider="demo",
        )
        self.assertEqual(second_run["summary"]["newly_translated"], 0)
        self.assertEqual(second_run["summary"]["cache_hits"], 2)
        metrics = self.cache_db.get_metrics()
        self.assertGreater(metrics["tokens_saved_by_cache"], 0)

    async def test_quota_guard_throttling_and_circuit_breaker(self) -> None:
        tiny_guard = AsyncQuotaGuard(max_rpm=2, max_tpm=10_000, window_seconds=0.35, circuit_cooldown_seconds=2.0)
        w1 = await tiny_guard.acquire(100)
        w2 = await tiny_guard.acquire(100)
        w3 = await tiny_guard.acquire(100)
        self.assertEqual(w1, 0)
        self.assertEqual(w2, 0)
        self.assertGreaterEqual(w3, 1)

        async def always_429() -> None:
            raise RetryableRateLimitError("Simulated 429", retry_after=0.02)

        with self.assertRaises(RateLimitCircuitOpenError):
            await tiny_guard.execute_with_backoff(always_429, estimated_tokens=50, max_retries=1, base_delay=0.02)
        self.assertTrue(tiny_guard.is_circuit_open)

    async def test_compliant_ingestion_allowlist_and_robots_txt(self) -> None:
        # 1. Non-allowlisted domain must be blocked immediately
        with self.assertRaises(PermissionError):
            await fetch_open_content_url("https://unauthorized-scan-site.example.com/ch1", self.cache_db)

        # 2. Allowlisted host (localhost) must still obey robots.txt Disallow
        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nDisallow: /private-chapter\nAllow: /open-novel\n")
            if request.url.path == "/open-novel":
                return httpx.Response(
                    200,
                    headers={"Content-Type": "text/html; charset=utf-8"},
                    text="<html><head><title>Open Story</title></head><body><p>First open paragraph.</p><p>Second open paragraph.</p></body></html>",
                )
            return httpx.Response(404)

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(transport=transport) as mock_client:
            with self.assertRaises(PermissionError):
                await fetch_open_content_url(
                    "http://localhost/private-chapter",
                    cache_db=self.cache_db,
                    http_client=mock_client,
                    cooldown_seconds=0.0,
                )

            ok_res = await fetch_open_content_url(
                "http://localhost/open-novel",
                cache_db=self.cache_db,
                http_client=mock_client,
                cooldown_seconds=0.0,
            )
            self.assertEqual(ok_res["title"], "Open Story")
            self.assertEqual(len(ok_res["paragraphs"]), 2)

            # Second fetch must come from SQLite HTTP cache
            cached_res = await fetch_open_content_url(
                "http://localhost/open-novel",
                cache_db=self.cache_db,
                http_client=mock_client,
                cooldown_seconds=0.0,
            )
            self.assertTrue(cached_res["cached"])

    async def test_comic_pipeline_and_thai_vowel_wrapping(self) -> None:
        img = Image.new("RGB", (220, 120), (255, 255, 255))
        draw = ImageDraw.Draw(img)
        font = load_thai_font(16)
        thai_sentence = "ผู้กล้าทั้งสี่กำลังต่อสู้ที่ปราสาทจอมมารอย่างไม่ย่อท้อ!"
        lines = wrap_thai_aware_text(thai_sentence, draw, font, max_width=110)
        self.assertGreater(len(lines), 1)
        for ln in lines:
            self.assertNotIn(ln[0], THAI_COMBINING_CHARS)

        comic_bytes = generate_sample_comic_bytes("ja")
        pipeline = ComicTranslationPipeline(translator=self.translator)
        page = await pipeline.process_page(comic_bytes, src_lang="ja", provider="demo")
        self.assertEqual(len(page["bubbles"]), 2)
        self.assertIn("ปราสาทจอมมาร", page["bubbles"][0]["translated_text"])
        self.assertTrue(page["translated_image_data_url"].startswith("data:image/png;base64,"))

    def test_fastapi_endpoints(self) -> None:
        client = TestClient(app)
        samples_resp = client.get("/api/samples")
        self.assertEqual(samples_resp.status_code, 200)
        self.assertIn("ja", samples_resp.json()["novels"])

        blocked_resp = client.post(
            "/api/novel/fetch-open-url",
            json={"url": "https://example-pirate-scan.org/manga/1"},
        )
        self.assertEqual(blocked_resp.status_code, 403)

        tr_resp = client.post(
            "/api/novel/translate",
            json={
                "text": "서울 한복판에 붉은 게이트가 열렸다.",
                "src_lang": "ko",
                "provider": "demo",
            },
        )
        self.assertEqual(tr_resp.status_code, 200)
        self.assertIn("กรุงโซล", tr_resp.json()["segments"][0]["translated"])


if __name__ == "__main__":
    unittest.main()

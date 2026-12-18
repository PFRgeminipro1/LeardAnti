from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.cache_db import CacheDB, compute_segment_hash
from app.core.rate_limiter import (
    AsyncQuotaGuard,
    RateLimitCircuitOpenError,
    RetryableRateLimitError,
)

# Estimated system prompt + instruction wrapper tokens saved each time segments share a batch
SYSTEM_PROMPT_OVERHEAD_TOKENS = 95

DECORATIVE_LINE_RE = re.compile(r"^[\s\*=\-_~—…·•◆◇■□●○0-9]+$")
BATCH_MARKER_RE = re.compile(r"\[\[(\d+)\]\]\s*(.*?)(?=\n*\[\[\d+\]\]|\Z)", re.DOTALL)

LANG_LABELS: dict[str, str] = {
    "zh": "Chinese (中文)",
    "ja": "Japanese (日本語)",
    "ko": "Korean (한국어)",
    "en": "English",
    "th": "Thai (ภาษาไทย)",
}

# Offline showcase translations for built-in 4-language novel & comic samples so Demo Mode
# produces natural literary Thai immediately even before configuring API keys.
DEMO_KNOWN_PHRASES: dict[str, str] = {
    # Chinese sample
    "夜色如墨，寒风在山谷间呼啸。": "ยามราตรีมืดมิดดุจน้ำหมึก สายลมหนาวพัดหวีดหวิวไปทั่วหุบเขา",
    "林轩站在悬崖边，手中紧握着古老的卷轴。上面记载着失传已久的「天魔神功」。": "หลินซวนยืนอยู่ริมหน้าผา มือกำม้วนคัมภีร์โบราณไว้แน่น บนนั้นบันทึก「วิชาเทพมารสวรรค์」ที่สาบสูญไปเนิ่นนาน",
    "“只要练成此功，我就能守护师门！”他深吸一口气，眼神变得无比坚定。": "“ขอเพียงฝึกวิชานี้สำเร็จ ข้าก็จะปกป้องสำนักได้!” เขาสูดลมหายใจลึก แววตาแน่วแน่มั่นคงยิ่งนัก",
    # Japanese sample
    "霧の向こうに、巨大な「魔王城」のシルエットが浮かび上がった。": "ท่ามกลางสายหมอกเบื้องหน้า เงาร่างมหึมาของ「ปราสาทจอมมาร」ค่อย ๆ ปรากฏขึ้น",
    "「ここが最後の階層か……」勇者アレンは静かに剣を抜いた。": "“ที่นี่คือชั้นสุดท้ายสินะ...” ผู้กล้าอัลเลนชักดาบออกจากฝักอย่างเงียบเชียบ",
    "仲間の魔導士リナが微笑む。「大丈夫、私たちの力を合わせれば絶対に勝てるわ！」": "ลีน่า จอมเวทผู้เป็นสหายร่วมทีมยิ้มบาง ๆ “ไม่เป็นไรหรอก ถ้าพวกเรารวมพลังกันจะต้องชนะได้อย่างแน่นอน!”",
    # Korean sample
    "서울 한복판에 붉은 게이트가 열렸다.": "เกตสีแดงฉานเปิดออกใจกลางกรุงโซล",
    "「헌터 협회」의 긴급 경보가 스마트폰에 울려 퍼졌다.": "เสียงเตือนภัยฉุกเฉินจาก「สมาคมฮันเตอร์」ดังก้องขึ้นบนสมาร์ตโฟน",
    "“이번 던전은 S급이야. 모두 긴장 늦추지 마!” 태현이 단검을 고쳐 쥐며 외쳤다.": "“ดันเจี้ยนรอบนี้เป็นระดับ S ทุกคนอย่าเพิ่งประมาทเด็ดขาด!” แทฮยอนกระชับมีดสั้นในมือแน่นพลางตะโกนบอก",
    # English sample
    "Dawn broke over the shattered spires of Eldoria.": "แสงรุ่งอรุณสาดส่องเหนือยอดหอคอยที่แตกหักแห่งเอลโดเรีย",
    "Elena raised the Aether Blade, feeling its ancient pulse hum against her palm.": "เอเลน่าชูดาบอีเธอร์ขึ้น สัมผัสได้ถึงชีพจรโบราณที่สั่นสะท้านอยู่กลางฝ่ามือ",
    '"If the shadow crosses the river, the kingdom falls," she whispered to her companions.': "“หากเงามืดข้ามแม่น้ำมาได้ อาณาจักรนี้คงถึงกาลล่มสลาย” เธอกระซิบบอกเหล่านักเดินทางร่วมชะตา",
    # Sample comic bubbles (JA / KO / ZH / EN)
    "待て！その先は「魔王城」の結界だ！": "เดี๋ยวก่อน! ข้างหน้านั่นคือเขตแดนของ「ปราสาทจอมมาร」นะ!",
    "心配するな。俺が道を切り開く！": "ไม่ต้องห่วง ฉันจะทะลวงเปิดทางให้เอง!",
    "위험해! S급 몬스터가 깨어났어!": "อันตราย! มอนสเตอร์ระดับ S ตื่นขึ้นมาแล้ว!",
    "「헌터 협회」 지원군이 올 때까지 버텨!": "ต้านไว้จนกว่ากำลังเสริมของ「สมาคมฮันเตอร์」จะมาถึง!",
    "小心！这就是失传的「天魔神功」！": "ระวังตัวด้วย! นี่แหละคือ「วิชาเทพมารสวรรค์」ที่สาบสูญ!",
    "哼，看招吧！": "หึ รับมือซะเถอะ!",
    "Hold on! My Aether Blade is glowing!": "เดี๋ยวก่อน! ดาบอีเธอร์ของฉันกำลังส่องแสง!",
    "Get ready—the gate is opening!": "เตรียมพร้อมไว้ ประตูมิติกำลังเปิดออกแล้ว!",
}


def estimate_tokens(text: str) -> int:
    """Fast multilingual token estimator (handles CJK characters, Thai script, and Latin)."""
    if not text:
        return 0
    cjk_or_thai = sum(
        1
        for ch in text
        if ("\u4e00" <= ch <= "\u9fff")
        or ("\u3040" <= ch <= "\u30ff")
        or ("\uac00" <= ch <= "\ud7af")
        or ("\u0e00" <= ch <= "\u0e7f")
    )
    other = len(text) - cjk_or_thai
    return max(1, int(cjk_or_thai * 1.15 + other / 3.8))


def preclean_segment(text: str) -> tuple[str, bool]:
    """
    Normalize whitespace and detect pure decorative dividers (`***`, `===`, numbers)
    that do not require spending LLM tokens.
    """
    cleaned = re.sub(r"[ \t]+", " ", text.strip())
    if not cleaned:
        return "", True
    if DECORATIVE_LINE_RE.match(cleaned):
        return cleaned, True
    return cleaned, False


def filter_dynamic_glossary(
    segments: list[str],
    glossary_rows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], str]:
    """
    Select ONLY glossary entries whose source term actually appears in the current segments.
    Saves hundreds of prompt tokens per request compared to injecting the full glossary.
    """
    joined = "\n".join(segments)
    matched = [g for g in glossary_rows if g["source_term"] and g["source_term"] in joined]
    matched.sort(key=lambda g: g["source_term"])
    if not matched:
        return [], ""
    sig_raw = "|".join(f"{g['source_term']}={g['thai_term']}" for g in matched)
    sig = hashlib.md5(sig_raw.encode("utf-8")).hexdigest()[:10]
    return matched, sig


def pack_numbered_batches(
    indexed_segments: list[tuple[int, str]],
    max_items_per_batch: int = 20,
    max_batch_tokens: int = 1800,
) -> list[list[tuple[int, str]]]:
    """Group uncached segments into token-bounded numbered batches."""
    batches: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    current_tokens = 0

    for idx, text in indexed_segments:
        seg_tokens = estimate_tokens(text) + 6
        if current and (
            len(current) >= max_items_per_batch or (current_tokens + seg_tokens) > max_batch_tokens
        ):
            batches.append(current)
            current = []
            current_tokens = 0
        current.append((idx, text))
        current_tokens += seg_tokens

    if current:
        batches.append(current)
    return batches


def build_compact_translation_prompt(
    batch_texts: list[str],
    src_lang: str,
    matched_glossary: list[dict[str, Any]],
    rolling_context: str = "",
    style: str = "novel",
) -> str:
    """Construct a minimal-overhead batch prompt preserving line indices `[[1]]..[[N]]`."""
    src_name = LANG_LABELS.get(src_lang, src_lang)
    tone_hint = (
        "Natural Thai novel prose, consistent pronouns/register."
        if style == "novel"
        else "Concise natural spoken Thai fitting comic speech bubbles."
    )
    parts = [
        f"Translate {src_name} to Thai. {tone_hint}",
        "Keep exact markers [[1]]..[[N]], output ONLY translated markers without extra commentary.",
    ]
    if matched_glossary:
        terms = ", ".join(f"{g['source_term']}={g['thai_term']}" for g in matched_glossary)
        parts.append(f"Glossary: {terms}")
    if rolling_context:
        parts.append(f"Prior Thai context (for tone only, do NOT re-output): {rolling_context}")

    numbered_lines = "\n".join(f"[[{i + 1}]] {txt}" for i, txt in enumerate(batch_texts))
    parts.append(numbered_lines)
    return "\n".join(parts)


def unpack_numbered_response(raw_output: str, expected_count: int) -> list[str]:
    """Parse `[[1]] ... [[2]] ...` LLM output reliably back into an ordered list."""
    matches = BATCH_MARKER_RE.findall(raw_output.strip())
    if matches:
        by_num: dict[int, str] = {}
        for num_str, content in matches:
            by_num[int(num_str)] = content.strip()
        if len(by_num) == expected_count and all((i + 1) in by_num for i in range(expected_count)):
            return [by_num[i + 1] for i in range(expected_count)]

    # Fallback: line-by-line stripping optional markers
    lines = [
        re.sub(r"^\[\[\d+\]\]\s*", "", ln.strip())
        for ln in raw_output.strip().splitlines()
        if ln.strip()
    ]
    if len(lines) >= expected_count:
        return lines[:expected_count]
    return lines + [""] * (expected_count - len(lines))


@dataclass
class ProviderBatchResult:
    translations: list[str]
    provider_name: str
    input_tokens: int
    output_tokens: int


class HybridTranslationService:
    """
    Combines SQLite SHA-256 Caching, Numbered Batching, Dynamic Glossary, Rolling Context,
    AsyncQuotaGuard, and Multi-Provider Routing (Gemini Free Tier -> Local Ollama -> Offline Demo).
    """

    def __init__(
        self,
        cache_db: CacheDB,
        quota_guard: AsyncQuotaGuard,
    ) -> None:
        self.cache_db = cache_db
        self.quota_guard = quota_guard

    async def check_ollama_available(self) -> bool:
        base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=1.5) as client:
                resp = await client.get(f"{base_url}/api/tags")
                return resp.status_code == 200
        except httpx.HTTPError:
            return False

    async def resolve_provider(self, requested: str = "auto") -> str:
        req = (requested or os.getenv("DEFAULT_PROVIDER", "auto")).lower()
        if req in {"gemini", "ollama", "demo"}:
            if req == "gemini" and not os.getenv("GEMINI_API_KEY", "").strip():
                return "demo"
            return req

        # Auto routing: Gemini Free Tier (if key configured & circuit closed) -> Ollama -> Demo
        if os.getenv("GEMINI_API_KEY", "").strip() and not self.quota_guard.is_circuit_open:
            return "gemini"
        if await self.check_ollama_available():
            return "ollama"
        return "demo"

    async def translate_segments(
        self,
        segments: list[str],
        src_lang: str = "en",
        dst_lang: str = "th",
        provider: str = "auto",
        style: str = "novel",
        project_name: str = "default",
    ) -> dict[str, Any]:
        glossary_rows = self.cache_db.list_glossary(project_name=project_name)
        matched_glossary, glossary_sig = filter_dynamic_glossary(segments, glossary_rows)

        results: list[dict[str, Any] | None] = [None] * len(segments)
        uncached: list[tuple[int, str, str]] = []  # (index, clean_text, hash_key)
        cache_hits = 0
        bypassed_dividers = 0

        for idx, raw_seg in enumerate(segments):
            clean_text, should_bypass = preclean_segment(raw_seg)
            if should_bypass:
                bypassed_dividers += 1
                results[idx] = {
                    "index": idx,
                    "source": raw_seg,
                    "translated": clean_text,
                    "cached": True,
                    "provider": "preclean-bypass",
                }
                continue

            seg_Matched, seg_sig = filter_dynamic_glossary([clean_text], matched_glossary)
            _ = seg_Matched
            hkey = compute_segment_hash(clean_text, src_lang, dst_lang, glossary_sig=seg_sig)
            cached_row = self.cache_db.get_translation(hkey)
            if cached_row:
                cache_hits += 1
                results[idx] = {
                    "index": idx,
                    "source": clean_text,
                    "translated": cached_row["translated_text"],
                    "cached": True,
                    "provider": f"cache({cached_row['provider']})",
                }
            else:
                uncached.append((idx, clean_text, hkey))

        active_provider = await self.resolve_provider(provider)
        api_calls = 0
        input_tokens_total = 0
        output_tokens_total = 0
        tokens_saved_batching = 0
        waits_total = 0
        rolling_context = ""

        # Seed rolling context from most recent cached Thai line if available
        for item in results:
            if item and item["provider"] != "preclean-bypass":
                rolling_context = item["translated"][-120:]

        indexed_only = [(idx, text) for idx, text, _ in uncached]
        hash_by_idx = {idx: hkey for idx, _, hkey in uncached}
        batches = pack_numbered_batches(indexed_only)

        for batch in batches:
            batch_indices = [idx for idx, _ in batch]
            batch_texts = [txt for _, txt in batch]
            batch_glossary, _ = filter_dynamic_glossary(batch_texts, matched_glossary)

            prompt = build_compact_translation_prompt(
                batch_texts=batch_texts,
                src_lang=src_lang,
                matched_glossary=batch_glossary,
                rolling_context=rolling_context,
                style=style,
            )

            batch_result, waits = await self._invoke_provider_batch(
                provider=active_provider,
                prompt=prompt,
                batch_texts=batch_texts,
                src_lang=src_lang,
                batch_glossary=batch_glossary,
            )
            waits_total += waits
            if batch_result.provider_name != "demo":
                api_calls += 1

            input_tokens_total += batch_result.input_tokens
            output_tokens_total += batch_result.output_tokens
            saved_here = max(0, (len(batch_texts) - 1) * SYSTEM_PROMPT_OVERHEAD_TOKENS)
            tokens_saved_batching += saved_here

            to_cache: list[dict[str, Any]] = []
            for pos, orig_idx in enumerate(batch_indices):
                src_txt = batch_texts[pos]
                th_txt = batch_result.translations[pos] or src_txt
                results[orig_idx] = {
                    "index": orig_idx,
                    "source": src_txt,
                    "translated": th_txt,
                    "cached": False,
                    "provider": batch_result.provider_name,
                }
                est_single = estimate_tokens(src_txt) + estimate_tokens(th_txt) + SYSTEM_PROMPT_OVERHEAD_TOKENS
                to_cache.append(
                    {
                        "hash_key": hash_by_idx[orig_idx],
                        "src_lang": src_lang,
                        "dst_lang": dst_lang,
                        "source_text": src_txt,
                        "translated_text": th_txt,
                        "provider": batch_result.provider_name,
                        "tokens_estimated": est_single,
                    }
                )
                rolling_context = th_txt[-120:]

            self.cache_db.put_translations(to_cache)

        if uncached:
            self.cache_db.record_api_usage(
                api_calls=api_calls,
                segments_translated=len(uncached),
                input_tokens=input_tokens_total,
                output_tokens=output_tokens_total,
                tokens_saved_by_batching=tokens_saved_batching,
                rate_limit_waits=waits_total,
            )

        return {
            "segments": [r for r in results if r is not None],
            "summary": {
                "provider_used": active_provider,
                "total_segments": len(segments),
                "cache_hits": cache_hits,
                "bypassed_dividers": bypassed_dividers,
                "newly_translated": len(uncached),
                "api_batches_sent": len(batches),
                "matched_glossary_terms": len(matched_glossary),
                "total_glossary_terms": len(glossary_rows),
                "input_tokens": input_tokens_total,
                "output_tokens": output_tokens_total,
                "tokens_saved_by_batching_this_run": tokens_saved_batching,
                "rate_limit_waits": waits_total,
            },
        }

    async def _invoke_provider_batch(
        self,
        provider: str,
        prompt: str,
        batch_texts: list[str],
        src_lang: str,
        batch_glossary: list[dict[str, Any]],
    ) -> tuple[ProviderBatchResult, int]:
        est_tokens = estimate_tokens(prompt) * 2
        if provider == "gemini":
            try:
                res, waits = await self.quota_guard.execute_with_backoff(
                    lambda: self._call_gemini(prompt, len(batch_texts)),
                    estimated_tokens=est_tokens,
                )
                return res, waits
            except RateLimitCircuitOpenError:
                # Circuit breaker opened: transparently fail over to Ollama or Demo
                if await self.check_ollama_available():
                    res = await self._call_ollama(prompt, len(batch_texts))
                    return res, 1
                return self._call_demo(batch_texts, src_lang, batch_glossary), 1

        if provider == "ollama":
            try:
                return await self._call_ollama(prompt, len(batch_texts)), 0
            except httpx.HTTPError:
                return self._call_demo(batch_texts, src_lang, batch_glossary), 0

        return self._call_demo(batch_texts, src_lang, batch_glossary), 0

    async def _call_gemini(self, prompt: str, expected_count: int) -> ProviderBatchResult:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite").strip()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.25},
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            if resp.status_code in {429, 503}:
                retry_hdr = resp.headers.get("Retry-After")
                retry_sec = float(retry_hdr) if retry_hdr and retry_hdr.isdigit() else None
                raise RetryableRateLimitError(
                    f"Gemini HTTP {resp.status_code}",
                    retry_after=retry_sec,
                )
            resp.raise_for_status()
            data = resp.json()

        candidates = data.get("candidates") or []
        raw_text = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            raw_text = "".join(p.get("text", "") for p in parts)

        usage = data.get("usageMetadata", {})
        in_tok = int(usage.get("promptTokenCount") or estimate_tokens(prompt))
        out_tok = int(usage.get("candidatesTokenCount") or estimate_tokens(raw_text))
        unpacked = unpack_numbered_response(raw_text, expected_count)
        return ProviderBatchResult(
            translations=unpacked,
            provider_name=f"gemini:{model}",
            input_tokens=in_tok,
            output_tokens=out_tok,
        )

    async def _call_ollama(self, prompt: str, expected_count: int) -> ProviderBatchResult:
        base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        model = os.getenv("OLLAMA_MODEL", "qwen2.5:7b").strip()
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                f"{base_url}/api/generate",
                json={
                    "model": model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"temperature": 0.25},
                },
            )
            resp.raise_for_status()
            data = resp.json()

        raw_text = data.get("response", "")
        unpacked = unpack_numbered_response(raw_text, expected_count)
        return ProviderBatchResult(
            translations=unpacked,
            provider_name=f"ollama:{model}",
            input_tokens=0,  # 0 cloud tokens billed!
            output_tokens=0,
        )

    def _call_demo(
        self,
        batch_texts: list[str],
        src_lang: str,
        batch_glossary: list[dict[str, Any]],
    ) -> ProviderBatchResult:
        out: list[str] = []
        for txt in batch_texts:
            if txt in DEMO_KNOWN_PHRASES:
                translated = DEMO_KNOWN_PHRASES[txt]
                for g in batch_glossary:
                    if g["source_term"] in txt and g["thai_term"] not in translated:
                        translated = f"{translated} ({g['thai_term']})"
                out.append(translated)
            else:
                replaced = txt
                for g in batch_glossary:
                    replaced = replaced.replace(g["source_term"], g["thai_term"])
                out.append(f"[คำแปลตัวอย่าง {src_lang.upper()}→TH] {replaced}")
        return ProviderBatchResult(
            translations=out,
            provider_name="demo",
            input_tokens=0,
            output_tokens=0,
        )

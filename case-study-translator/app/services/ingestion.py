from __future__ import annotations

import asyncio
import io
import posixpath
import re
import time
import urllib.parse
import urllib.robotparser
import zipfile
from pathlib import Path
from typing import Any

import httpx
from bs4 import BeautifulSoup
from PIL import Image

from app.core.cache_db import CacheDB

# Explicit allowlist of public-domain / open-licensed educational hosts + local dev servers.
# This prevents scraping unauthorized/copyrighted or scanlation websites.
OPEN_CONTENT_ALLOWLIST: frozenset[str] = frozenset(
    {
        "gutenberg.org",
        "www.gutenberg.org",
        "en.wikisource.org",
        "ja.wikisource.org",
        "zh.wikisource.org",
        "ko.wikisource.org",
        "127.0.0.1",
        "localhost",
    }
)

USER_AGENT = "LeardAntiCaseStudyBot/1.0 (+educational-compliant-fetcher)"
DOMAIN_COOLDOWN_SECONDS = 3.0
MAX_EPUB_UNCOMPRESSED_BYTES = 25 * 1024 * 1024
MAX_ZIP_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_COMIC_PAGES_PER_ARCHIVE = 30
VALID_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

_domain_last_request: dict[str, float] = {}
_domain_lock = asyncio.Lock()

# Built-in open educational samples in 4 source languages (ZH, EN, JA, KO)
SAMPLE_NOVELS: dict[str, dict[str, str]] = {
    "zh": {
        "title": "ตัวอย่างนิยายจีนกำลังภายใน (Chinese Wuxia Sample)",
        "src_lang": "zh",
        "content": (
            "夜色如墨，寒风在山谷间呼啸。\n\n"
            "林轩站在悬崖边，手中紧握着古老的卷轴。上面记载着失传已久的「天魔神功」。\n\n"
            "***\n\n"
            "“只要练成此功，我就能守护师门！”他深吸一口气，眼神变得无比坚定。\n\n"
            "林轩站在悬崖边，手中紧握着古老的卷轴。上面记载着失传已久的「天魔神功」。"
        ),
    },
    "ja": {
        "title": "ตัวอย่างไลท์โนเวลแฟนตาซีญี่ปุ่น (Japanese Light Novel Sample)",
        "src_lang": "ja",
        "content": (
            "霧の向こうに、巨大な「魔王城」のシルエットが浮かび上がった。\n\n"
            "「ここが最後の階層か……」勇者アレンは静かに剣を抜いた。\n\n"
            "===\n\n"
            "仲間の魔導士リナが微笑む。「大丈夫、私たちの力を合わせれば絶対に勝てるわ！」\n\n"
            "霧の向こうに、巨大な「魔王城」のシルエットが浮かび上がった。"
        ),
    },
    "ko": {
        "title": "ตัวอย่างเว็บโนเวลฮันเตอร์เกาหลี (Korean Hunter Novel Sample)",
        "src_lang": "ko",
        "content": (
            "서울 한복판에 붉은 게이트가 열렸다.\n\n"
            "「헌터 협회」의 긴급 경보가 스마트폰에 울려 퍼졌다.\n\n"
            "---\n\n"
            "“이번 던전은 S급이야. 모두 긴장 늦추지 마!” 태현이 단검을 고쳐 쥐며 외쳤다.\n\n"
            "「헌터 협회」의 긴급 경보가 스마트폰에 울려 퍼졌다."
        ),
    },
    "en": {
        "title": "ตัวอย่างนิยายแฟนตาซีอังกฤษ (English Fantasy Sample)",
        "src_lang": "en",
        "content": (
            "Dawn broke over the shattered spires of Eldoria.\n\n"
            "Elena raised the Aether Blade, feeling its ancient pulse hum against her palm.\n\n"
            "***\n\n"
            '"If the shadow crosses the river, the kingdom falls," she whispered to her companions.\n\n'
            "Elena raised the Aether Blade, feeling its ancient pulse hum against her palm."
        ),
    },
}


def decode_text_with_fallbacks(data: bytes) -> str:
    """Decode uploaded novel bytes supporting UTF-8 and common CJK/Thai encodings."""
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "gb18030", "shift_jis", "euc-kr", "cp874"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def split_into_paragraphs(raw_text: str) -> list[str]:
    """Normalize line endings and split novel text into clean non-empty paragraphs."""
    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n\s*\n+", cleaned)
    paragraphs: list[str] = []
    for block in blocks:
        lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
        if lines:
            paragraphs.append(" ".join(lines))
    return paragraphs


def parse_novel_bytes(filename: str, data: bytes) -> dict[str, Any]:
    """Parse uploaded .txt, .md, or non-DRM .epub files into clean paragraphs."""
    ext = Path(filename).suffix.lower()
    if ext in {".txt", ".md"}:
        text = decode_text_with_fallbacks(data)
        paragraphs = split_into_paragraphs(text)
        return {
            "title": Path(filename).stem,
            "paragraphs": paragraphs,
            "source_type": f"upload:{ext}",
        }

    if ext == ".epub":
        paragraphs = _extract_epub_paragraphs(data)
        return {
            "title": Path(filename).stem,
            "paragraphs": paragraphs,
            "source_type": "upload:.epub",
        }

    raise ValueError(f"ไม่รองรับไฟล์นามสกุล {ext} (รองรับเฉพาะ .txt, .md และ .epub ที่ไม่มี DRM)")


def _extract_epub_paragraphs(data: bytes) -> list[str]:
    paragraphs: list[str] = []
    total_bytes = 0
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        names = zf.namelist()
        if any("encryption.xml" in n.lower() or "rights.xml" in n.lower() for n in names):
            raise ValueError("ไม่รองรับไฟล์ EPUB ที่ติด DRM (รองรับเฉพาะไฟล์ EPUB สาธารณะหรือไฟล์ของคุณเองที่ไม่มี DRM)")

        html_entries = sorted(
            n for n in names if Path(n).suffix.lower() in {".xhtml", ".html", ".htm"}
        )
        for entry in html_entries:
            norm = posixpath.normpath(entry)
            if norm.startswith("..") or norm.startswith("/"):
                continue
            info = zf.getinfo(entry)
            total_bytes += info.file_size
            if total_bytes > MAX_EPUB_UNCOMPRESSED_BYTES:
                raise ValueError("ไฟล์ EPUB มีขนาดหลังแตกไฟล์ใหญ่เกินขีดจำกัดความปลอดภัย (25 MB)")

            raw_html = decode_text_with_fallbacks(zf.read(entry))
            soup = BeautifulSoup(raw_html, "html.parser")
            for tag in soup(["script", "style", "nav"]):
                tag.decompose()
            p_tags = [p.get_text(" ", strip=True) for p in soup.find_all(["p", "h1", "h2", "h3"])]
            p_tags = [p for p in p_tags if p]
            if p_tags:
                paragraphs.extend(p_tags)
            else:
                paragraphs.extend(split_into_paragraphs(soup.get_text("\n", strip=True)))
    return paragraphs


def _natural_sort_key(name: str) -> list[Any]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def extract_comic_images_from_upload(filename: str, data: bytes) -> list[tuple[str, bytes]]:
    """Validate and unpack a single comic image or a .zip archive of comic pages."""
    ext = Path(filename).suffix.lower()
    if ext in VALID_IMAGE_EXTS:
        _validate_image_bytes(data)
        return [(Path(filename).name, data)]

    if ext == ".zip":
        pages: list[tuple[str, bytes]] = []
        total_uncompressed = 0
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            entries = sorted(zf.namelist(), key=_natural_sort_key)
            for entry in entries:
                if entry.endswith("/") or "__MACOSX" in entry:
                    continue
                norm = posixpath.normpath(entry)
                if norm.startswith("..") or norm.startswith("/") or ":" in norm:
                    raise ValueError("ตรวจพบพาธไม่ปลอดภัยในไฟล์ ZIP (Zip Slip Protection)")
                if Path(norm).suffix.lower() not in VALID_IMAGE_EXTS:
                    continue

                info = zf.getinfo(entry)
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                    raise ValueError("ขนาดไฟล์รูปภาพรวมใน ZIP เกินขีดจำกัด (50 MB)")

                img_bytes = zf.read(entry)
                _validate_image_bytes(img_bytes)
                pages.append((Path(norm).name, img_bytes))
                if len(pages) >= MAX_COMIC_PAGES_PER_ARCHIVE:
                    break

        if not pages:
            raise ValueError("ไม่พบไฟล์รูปภาพ (.png, .jpg, .webp) ในไฟล์ ZIP")
        return pages

    raise ValueError(f"ไม่รองรับไฟล์ {ext} (รองรับเฉพาะ .png, .jpg, .webp และ .zip)")


def _validate_image_bytes(data: bytes) -> None:
    with Image.open(io.BytesIO(data)) as img:
        img.verify()


def is_host_allowlisted(url: str) -> tuple[bool, str]:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        return False, "รองรับเฉพาะ URL แบบ http:// หรือ https://"
    host = (parsed.hostname or "").lower()
    if host not in OPEN_CONTENT_ALLOWLIST:
        allowed_str = ", ".join(sorted(OPEN_CONTENT_ALLOWLIST))
        return (
            False,
            f"ไม่อนุญาตให้ดึงข้อมูลจากโดเมน '{host}' (อนุญาตเฉพาะแหล่งข้อมูลเปิดสาธารณะใน Allowlist: {allowed_str})",
        )
    return True, host


async def fetch_open_content_url(
    url: str,
    cache_db: CacheDB,
    http_client: httpx.AsyncClient | None = None,
    cooldown_seconds: float = DOMAIN_COOLDOWN_SECONDS,
) -> dict[str, Any]:
    """
    Fetch text from an allowlisted public-domain / open-content URL while:
    1. Enforcing OPEN_CONTENT_ALLOWLIST
    2. Returning cached content from SQLite if already fetched
    3. Checking and respecting /robots.txt
    4. Enforcing polite per-domain request cooldown
    """
    allowed, host_or_reason = is_host_allowlisted(url)
    if not allowed:
        raise PermissionError(host_or_reason)
    host = host_or_reason

    cached = cache_db.get_http_cache(url)
    if cached:
        return {
            "title": cached["title"],
            "paragraphs": split_into_paragraphs(cached["content"]),
            "source_type": "open_url_cached",
            "cached": True,
            "url": url,
        }

    parsed = urllib.parse.urlparse(url.strip())
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(
        timeout=15.0,
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
    )

    try:
        async with _domain_lock:
            now = time.monotonic()
            elapsed = now - _domain_last_request.get(host, 0.0)
            if elapsed < cooldown_seconds:
                await asyncio.sleep(cooldown_seconds - elapsed)
            _domain_last_request[host] = time.monotonic()

        # Check robots.txt before fetching target page
        rp = urllib.robotparser.RobotFileParser()
        try:
            robots_resp = await client.get(robots_url)
            if robots_resp.status_code == 200:
                rp.parse(robots_resp.text.splitlines())
                if not rp.can_fetch(USER_AGENT, url) or not rp.can_fetch("*", url):
                    raise PermissionError(f"เว็บไซต์ {host} ไม่อนุญาตให้ดึงหน้านี้ตามข้อกำหนดใน robots.txt")
            elif robots_resp.status_code in {401, 403}:
                raise PermissionError(f"เว็บไซต์ {host} จำกัดสิทธิ์การเข้าถึง (HTTP {robots_resp.status_code})")
        except httpx.RequestError:
            if host not in {"127.0.0.1", "localhost"}:
                raise

        resp = await client.get(url)
        if resp.status_code in {401, 403, 429}:
            raise PermissionError(
                f"หยุดการดึงข้อมูลเนื่องจากเซิร์ฟเวอร์ตอบกลับ HTTP {resp.status_code} (ระบบไม่ทำการหลบเลี่ยงการป้องกัน)"
            )
        resp.raise_for_status()

        content_type = resp.headers.get("content-type", "").lower()
        if "text/plain" in content_type or url.lower().endswith(".txt"):
            title = Path(parsed.path).name or host
            paragraphs = split_into_paragraphs(resp.text)
        else:
            soup = BeautifulSoup(resp.text, "html.parser")
            for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
                tag.decompose()
            title = (soup.title.string.strip() if soup.title and soup.title.string else host)
            p_nodes = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
            p_nodes = [p for p in p_nodes if len(p) >= 2]
            paragraphs = p_nodes if p_nodes else split_into_paragraphs(soup.get_text("\n", strip=True))

        joined_text = "\n\n".join(paragraphs)
        cache_db.put_http_cache(url=url, title=title, content=joined_text)
        return {
            "title": title,
            "paragraphs": paragraphs,
            "source_type": "open_url_live",
            "cached": False,
            "url": url,
        }
    finally:
        if owns_client:
            await client.aclose()

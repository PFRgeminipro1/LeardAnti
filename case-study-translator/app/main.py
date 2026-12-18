from __future__ import annotations

import base64
import os
import re
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.core.cache_db import CacheDB
from app.core.rate_limiter import AsyncQuotaGuard
from app.services.comic_pipeline import (
    ComicTranslationPipeline,
    generate_sample_comic_bytes,
    render_thai_bubbles_on_image,
)
from app.services.ingestion import (
    OPEN_CONTENT_ALLOWLIST,
    SAMPLE_NOVELS,
    extract_comic_images_from_upload,
    fetch_open_content_url,
    parse_novel_bytes,
    split_into_paragraphs,
)
from app.services.translator import HybridTranslationService
from app.services.tts_service import ThaiTTSService

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
STATIC_DIR = BASE_DIR / "static"


def _load_dotenv_if_present(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


_load_dotenv_if_present(PROJECT_ROOT / ".env")

cache_db = CacheDB()
quota_guard = AsyncQuotaGuard()
translator_service = HybridTranslationService(cache_db=cache_db, quota_guard=quota_guard)
comic_pipeline = ComicTranslationPipeline(translator=translator_service)
tts_service = ThaiTTSService()

app = FastAPI(
    title="LeardAnti Hybrid Free Novel & Comic Translator",
    version="1.0.0",
    description="Case Study: Low-Token ZH/EN/JA/KO -> Thai Novel & Comic Translator with Thai TTS and Rate-Limit Protection",
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class OpenUrlRequest(BaseModel):
    url: str


class NovelTranslateRequest(BaseModel):
    text: str = ""
    paragraphs: list[str] | None = None
    src_lang: str = Field(default="ja", pattern="^(zh|en|ja|ko)$")
    provider: str = Field(default="auto", pattern="^(auto|gemini|ollama|demo)$")


class ComicRerenderRequest(BaseModel):
    original_image_data_url: str
    bubbles: list[dict[str, Any]]


class TTSSynthesizeRequest(BaseModel):
    text: str
    voice: str = "female"
    rate: str = "+0%"


class GlossaryUpsertRequest(BaseModel):
    source_term: str
    thai_term: str
    notes: str = ""


@app.get("/")
async def index_page() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/api/samples")
async def get_samples() -> dict[str, Any]:
    return {
        "novels": SAMPLE_NOVELS,
        "allowlisted_domains": sorted(OPEN_CONTENT_ALLOWLIST),
    }


@app.post("/api/novel/upload")
async def upload_novel(file: UploadFile = File(...)) -> dict[str, Any]:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="ไฟล์ว่างเปล่า")
    try:
        parsed = parse_novel_bytes(file.filename or "novel.txt", data)
        return parsed
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err


@app.post("/api/novel/fetch-open-url")
async def ingest_open_url(req: OpenUrlRequest) -> dict[str, Any]:
    try:
        return await fetch_open_content_url(url=req.url, cache_db=cache_db)
    except PermissionError as err:
        raise HTTPException(status_code=403, detail=str(err)) from err
    except Exception as err:
        raise HTTPException(status_code=400, detail=f"ไม่สามารถดึงข้อมูลจาก URL ได้: {err}") from err


@app.post("/api/novel/translate")
async def translate_novel(req: NovelTranslateRequest) -> dict[str, Any]:
    paragraphs = req.paragraphs if req.paragraphs is not None else split_into_paragraphs(req.text)
    if not paragraphs:
        raise HTTPException(status_code=400, detail="กรุณาใส่ข้อความนิยายหรืออัปโหลดไฟล์ก่อนแปล")

    res = await translator_service.translate_segments(
        segments=paragraphs,
        src_lang=req.src_lang,
        dst_lang="th",
        provider=req.provider,
        style="novel",
    )
    res["global_metrics"] = cache_db.get_metrics()
    res["quota_status"] = quota_guard.get_status()
    return res


@app.post("/api/comic/sample")
async def translate_sample_comic(
    src_lang: str = Form("ja"),
    provider: str = Form("auto"),
) -> dict[str, Any]:
    if src_lang not in {"ja", "ko", "zh", "en"}:
        src_lang = "ja"
    sample_bytes = generate_sample_comic_bytes(lang=src_lang)
    page_result = await comic_pipeline.process_page(
        image_bytes=sample_bytes,
        src_lang=src_lang,
        provider=provider,
    )
    page_result["filename"] = f"sample_{src_lang}_comic.png"
    return {
        "pages": [page_result],
        "global_metrics": cache_db.get_metrics(),
        "quota_status": quota_guard.get_status(),
    }


@app.post("/api/comic/translate")
async def translate_comic_upload(
    file: UploadFile = File(...),
    src_lang: str = Form("ja"),
    provider: str = Form("auto"),
) -> dict[str, Any]:
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="ไฟล์รูปภาพว่างเปล่า")

    try:
        extracted_pages = extract_comic_images_from_upload(file.filename or "page.png", raw_bytes)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err

    processed_pages: list[dict[str, Any]] = []
    for page_name, img_bytes in extracted_pages:
        page_res = await comic_pipeline.process_page(
            image_bytes=img_bytes,
            src_lang=src_lang,
            provider=provider,
        )
        page_res["filename"] = page_name
        processed_pages.append(page_res)

    return {
        "pages": processed_pages,
        "global_metrics": cache_db.get_metrics(),
        "quota_status": quota_guard.get_status(),
    }


@app.post("/api/comic/rerender")
async def rerender_comic_bubbles(req: ComicRerenderRequest) -> dict[str, Any]:
    prefix = "base64,"
    idx = req.original_image_data_url.find(prefix)
    if idx == -1:
        raise HTTPException(status_code=400, detail="รูปแบบ Data URL ไม่ถูกต้อง")
    raw_bytes = base64.b64decode(req.original_image_data_url[idx + len(prefix) :])
    rendered_png = render_thai_bubbles_on_image(raw_bytes, req.bubbles)
    b64 = base64.b64encode(rendered_png).decode("ascii")
    return {"translated_image_data_url": f"data:image/png;base64,{b64}"}


@app.post("/api/tts/synthesize")
async def synthesize_thai_speech(req: TTSSynthesizeRequest) -> dict[str, Any]:
    try:
        res = await tts_service.synthesize(text=req.text, voice_key=req.voice, rate=req.rate)
    except ValueError as err:
        raise HTTPException(status_code=400, detail=str(err)) from err

    if res["status"] == "ok":
        res["audio_url"] = f"/api/tts/audio/{res['audio_filename']}"
    return res


@app.get("/api/tts/audio/{filename}")
async def serve_tts_audio(filename: str) -> FileResponse:
    if not re.fullmatch(r"[a-f0-9]{64}\.mp3", filename):
        raise HTTPException(status_code=400, detail="ชื่อไฟล์เสียงไม่ถูกต้อง")
    target = tts_service.cache_dir / filename
    if not target.exists():
        raise HTTPException(status_code=404, detail="ไม่พบไฟล์เสียงในแคช")
    return FileResponse(str(target), media_type="audio/mpeg")


@app.get("/api/glossary")
async def get_glossary() -> dict[str, Any]:
    return {"items": cache_db.list_glossary()}


@app.post("/api/glossary")
async def add_glossary(req: GlossaryUpsertRequest) -> dict[str, Any]:
    if not req.source_term.strip() or not req.thai_term.strip():
        raise HTTPException(status_code=400, detail="กรุณาระบุทั้งคำศัพท์ต้นฉบับและคำแปลภาษาไทย")
    item = cache_db.upsert_glossary(
        source_term=req.source_term,
        thai_term=req.thai_term,
        notes=req.notes,
    )
    return {"item": item}


@app.delete("/api/glossary/{term_id}")
async def remove_glossary(term_id: int) -> JSONResponse:
    deleted = cache_db.delete_glossary(term_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="ไม่พบคำศัพท์ที่ต้องการลบ")
    return JSONResponse({"deleted": True})


@app.get("/api/stats")
async def get_system_stats() -> dict[str, Any]:
    ollama_ok = await translator_service.check_ollama_available()
    return {
        "metrics": cache_db.get_metrics(),
        "quota": quota_guard.get_status(),
        "providers": {
            "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite"),
            "ollama_reachable": ollama_ok,
            "ollama_model": os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
            "easyocr_installed": comic_pipeline.is_easyocr_installed(),
        },
    }

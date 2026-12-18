from __future__ import annotations

import base64
import importlib.util
import io
import json
import os
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

from app.services.translator import HybridTranslationService

EASYOCR_LANG_MAP: dict[str, list[str]] = {
    "ja": ["ja", "en"],
    "ko": ["ko", "en"],
    "zh": ["ch_sim", "en"],
    "en": ["en"],
}

SAMPLE_COMIC_SCRIPTS: dict[str, list[dict[str, Any]]] = {
    "ja": [
        {"bbox": [45, 40, 330, 175], "text": "待て！その先は「魔王城」の結界だ！"},
        {"bbox": [230, 290, 525, 430], "text": "心配するな。俺が道を切り開く！"},
    ],
    "ko": [
        {"bbox": [45, 40, 330, 175], "text": "위험해! S급 몬스터가 깨어났어!"},
        {"bbox": [230, 290, 525, 430], "text": "「헌터 협회」 지원군이 올 때까지 버텨!"},
    ],
    "zh": [
        {"bbox": [45, 40, 330, 175], "text": "小心！这就是失传的「天魔神功」！"},
        {"bbox": [230, 290, 525, 430], "text": "哼，看招吧！"},
    ],
    "en": [
        {"bbox": [45, 40, 330, 175], "text": "Hold on! My Aether Blade is glowing!"},
        {"bbox": [230, 290, 525, 430], "text": "Get ready—the gate is opening!"},
    ],
}

THAI_COMBINING_CHARS = frozenset(
    chr(c) for c in list(range(0x0E31, 0x0E3B)) + list(range(0x0E47, 0x0E4F))
)
THAI_LEADING_VOWELS = frozenset(chr(c) for c in range(0x0E40, 0x0E45))

CJK_QUOTE_TRANSLATION = str.maketrans(
    {
        "「": '"',
        "」": '"',
        "『": '"',
        "』": '"',
        "【": "[",
        "】": "]",
    }
)


def _find_font_path(candidates: list[str]) -> str | None:
    win_fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    search_dirs = [
        win_fonts,
        Path("/usr/share/fonts/truetype"),
        Path("/System/Library/Fonts"),
    ]
    for name in candidates:
        for base in search_dirs:
            candidate = base / name
            if candidate.exists():
                return str(candidate)
    return None


def load_thai_font(size: int = 18) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_path = _find_font_path(["leelawui.ttf", "tahoma.ttf", "tahomabd.ttf", "cordia.ttf", "arial.ttf"])
    if font_path:
        return ImageFont.truetype(font_path, size=size)
    return ImageFont.load_default()


def load_cjk_or_latin_font(lang: str, size: int = 18) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    by_lang: dict[str, list[str]] = {
        "ja": ["msgothic.ttc", "YuGothM.ttc", "meiryo.ttc", "arialuni.ttf"],
        "ko": ["malgun.ttf", "gulim.ttc", "arialuni.ttf"],
        "zh": ["msyh.ttc", "simhei.ttf", "simsun.ttc", "arialuni.ttf"],
        "en": ["segoeui.ttf", "tahoma.ttf", "arial.ttf"],
    }
    font_path = _find_font_path(by_lang.get(lang, []) + ["tahoma.ttf", "arial.ttf"])
    if font_path:
        return ImageFont.truetype(font_path, size=size)
    return ImageFont.load_default()


def wrap_thai_aware_text(
    text: str,
    draw: ImageDraw.ImageDraw,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
) -> list[str]:
    """
    Wrap Thai/multilingual text to fit `max_width` pixels without detaching
    Thai combining vowels or tone marks onto the start of a new line.
    """
    if not text:
        return []

    # Group Thai leading vowels (เ แ โ ใ ไ) forward with their consonant,
    # and trailing combining vowels/tone marks backward with their base cluster.
    clusters: list[str] = []
    pending_lead = ""
    for ch in text.strip():
        if ch == "\n":
            if pending_lead:
                clusters.append(pending_lead)
                pending_lead = ""
            clusters.append("\n")
        elif ch in THAI_LEADING_VOWELS:
            pending_lead += ch
        elif clusters and not pending_lead and ch in THAI_COMBINING_CHARS and clusters[-1] != "\n":
            clusters[-1] += ch
        else:
            clusters.append(pending_lead + ch)
            pending_lead = ""
    if pending_lead:
        clusters.append(pending_lead)

    lines: list[str] = []
    current = ""
    last_space_idx = -1

    for cluster in clusters:
        if cluster == "\n":
            if current.strip():
                lines.append(current.strip())
            current = ""
            last_space_idx = -1
            continue

        tentative = current + cluster
        bbox = draw.textbbox((0, 0), tentative, font=font)
        width = bbox[2] - bbox[0]

        if width <= max_width or not current:
            current = tentative
            if cluster == " ":
                last_space_idx = len(current) - 1
        else:
            if last_space_idx > len(current) // 2:
                lines.append(current[:last_space_idx].strip())
                current = (current[last_space_idx + 1 :] + cluster).lstrip()
            else:
                lines.append(current.strip())
                current = cluster.lstrip()
            last_space_idx = current.rfind(" ")

    if current.strip():
        lines.append(current.strip())
    return lines


def generate_sample_comic_bytes(lang: str = "ja") -> bytes:
    """Create a 2-panel sample comic page PNG in JA/KO/ZH/EN for instant testing."""
    script = SAMPLE_COMIC_SCRIPTS.get(lang, SAMPLE_COMIC_SCRIPTS["ja"])
    width, height = 570, 480
    img = Image.new("RGB", (width, height), (28, 32, 44))
    draw = ImageDraw.Draw(img)

    # Panel 1 background (top dramatic night scene)
    draw.rectangle([20, 20, 550, 225], fill=(44, 54, 84), outline=(215, 222, 240), width=3)
    draw.polygon([(350, 225), (430, 80), (520, 225)], fill=(65, 78, 118))
    draw.ellipse([455, 45, 515, 105], fill=(242, 214, 138))

    # Panel 2 background (bottom action energy scene)
    draw.rectangle([20, 250, 550, 460], fill=(58, 42, 68), outline=(215, 222, 240), width=3)
    draw.polygon([(40, 460), (120, 300), (205, 460)], fill=(96, 72, 114))

    font = load_cjk_or_latin_font(lang, size=18)
    for bubble in script:
        x1, y1, x2, y2 = bubble["bbox"]
        draw.rounded_rectangle([x1, y1, x2, y2], radius=22, fill=(252, 252, 252), outline=(30, 30, 35), width=3)
        wrapped = wrap_thai_aware_text(bubble["text"], draw, font, max_width=(x2 - x1 - 28))
        line_h = 24
        total_h = len(wrapped) * line_h
        cur_y = y1 + max(12, ((y2 - y1) - total_h) // 2)
        for ln in wrapped:
            tb = draw.textbbox((0, 0), ln, font=font)
            tw = tb[2] - tb[0]
            cur_x = x1 + max(12, ((x2 - x1) - tw) // 2)
            draw.text((cur_x, cur_y), ln, fill=(20, 20, 25), font=font)
            cur_y += line_h

    meta = PngImagePlugin.PngInfo()
    meta.add_text("leardanti_bubbles", json.dumps(script, ensure_ascii=False))
    buf = io.BytesIO()
    img.save(buf, format="PNG", pnginfo=meta)
    return buf.getvalue()


def render_thai_bubbles_on_image(
    image_bytes: bytes,
    bubbles: list[dict[str, Any]],
) -> bytes:
    """
    Inpaint/clear original text inside each speech bubble using adaptive edge sampling
    and typeset wrapped Thai text cleanly centered inside the bubble.
    """
    with Image.open(io.BytesIO(image_bytes)) as raw_img:
        img = raw_img.convert("RGB")

    draw = ImageDraw.Draw(img)
    w, h = img.size

    for b in bubbles:
        x1, y1, x2, y2 = [int(v) for v in b["bbox"]]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w - 1, x2), min(h - 1, y2)
        if x2 - x1 < 16 or y2 - y1 < 16:
            continue

        # Sample inner margin pixels to estimate speech bubble background color
        bg_color = _sample_bubble_background(img, x1, y1, x2, y2)
        luminance = 0.299 * bg_color[0] + 0.587 * bg_color[1] + 0.114 * bg_color[2]
        text_color = (18, 20, 26) if luminance > 135 else (245, 247, 250)

        pad = max(4, min(10, (x2 - x1) // 16))
        draw.rounded_rectangle(
            [x1 + pad, y1 + pad, x2 - pad, y2 - pad],
            radius=12,
            fill=bg_color,
        )

        thai_text = (
            (b.get("translated_text") or b.get("source_text") or "")
            .translate(CJK_QUOTE_TRANSLATION)
            .strip()
        )
        if not thai_text:
            continue

        box_w = max(24, (x2 - x1) - pad * 2 - 10)
        box_h = max(20, (y2 - y1) - pad * 2 - 8)

        # Auto-fit font size from 20px down to 12px
        chosen_font = load_thai_font(14)
        chosen_lines: list[str] = [thai_text]
        chosen_line_h = 18

        for fsize in (20, 18, 16, 14, 12):
            font = load_thai_font(fsize)
            lines = wrap_thai_aware_text(thai_text, draw, font, max_width=box_w)
            line_h = int(fsize * 1.32)
            if len(lines) * line_h <= box_h or fsize == 12:
                chosen_font = font
                chosen_lines = lines
                chosen_line_h = line_h
                break

        total_text_h = len(chosen_lines) * chosen_line_h
        cur_y = y1 + pad + max(2, (box_h - total_text_h) // 2)
        for ln in chosen_lines:
            tb = draw.textbbox((0, 0), ln, font=chosen_font)
            tw = tb[2] - tb[0]
            cur_x = x1 + pad + 5 + max(0, (box_w - tw) // 2)
            draw.text((cur_x, cur_y), ln, fill=text_color, font=chosen_font)
            cur_y += chosen_line_h

    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def _sample_bubble_background(
    img: Image.Image,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
) -> tuple[int, int, int]:
    samples: list[tuple[int, int, int]] = []
    inset_x = min(6, max(1, (x2 - x1) // 10))
    inset_y = min(6, max(1, (y2 - y1) // 10))
    coords = [
        (x1 + inset_x, y1 + inset_y),
        (x2 - inset_x, y1 + inset_y),
        (x1 + inset_x, y2 - inset_y),
        (x2 - inset_x, y2 - inset_y),
        ((x1 + x2) // 2, y1 + inset_y),
        ((x1 + x2) // 2, y2 - inset_y),
    ]
    for cx, cy in coords:
        px = img.getpixel((cx, cy))
        samples.append((int(px[0]), int(px[1]), int(px[2])))
    # Pick median brightness sample to ignore dark border strokes
    samples.sort(key=lambda rgb: rgb[0] + rgb[1] + rgb[2])
    return samples[-2] if len(samples) >= 2 else (250, 250, 250)


def group_ocr_boxes_into_bubbles(
    raw_boxes: list[dict[str, Any]],
    merge_distance_px: int = 26,
) -> list[dict[str, Any]]:
    """Merge nearby OCR text lines belonging to the same speech bubble."""
    if not raw_boxes:
        return []

    sorted_boxes = sorted(raw_boxes, key=lambda b: (b["bbox"][1], b["bbox"][0]))
    clusters: list[dict[str, Any]] = []

    for item in sorted_boxes:
        bx1, by1, bx2, by2 = item["bbox"]
        merged = False
        for cl in clusters:
            cx1, cy1, cx2, cy2 = cl["bbox"]
            horiz_overlap = min(bx2, cx2) - max(bx1, cx1) > -merge_distance_px
            vert_close = (by1 - cy2) <= merge_distance_px and (cy1 - by2) <= merge_distance_px
            if horiz_overlap and vert_close:
                cl["bbox"] = [min(cx1, bx1), min(cy1, by1), max(cx2, bx2), max(cy2, by2)]
                cl["texts"].append(item["text"])
                merged = True
                break
        if not merged:
            clusters.append({"bbox": [bx1, by1, bx2, by2], "texts": [item["text"]]})

    return [
        {
            "id": idx + 1,
            "bbox": cl["bbox"],
            "source_text": " ".join(cl["texts"]).strip(),
        }
        for idx, cl in enumerate(clusters)
        if "".join(cl["texts"]).strip()
    ]


class ComicTranslationPipeline:
    """
    3-Stage Comic Pipeline:
    1. OCR Detection (Local EasyOCR 0-token -> Sample Metadata / Gemini Vision fallback)
    2. Batch Context-Aware Dialogue Translation (via HybridTranslationService)
    3. Adaptive Bubble Inpainting + Thai Font Typesetting
    """

    def __init__(self, translator: HybridTranslationService) -> None:
        self.translator = translator
        self._easyocr_readers: dict[str, Any] = {}

    def is_easyocr_installed(self) -> bool:
        if os.getenv("ENABLE_EASYOCR", "true").lower() == "false":
            return False
        return importlib.util.find_spec("easyocr") is not None

    async def process_page(
        self,
        image_bytes: bytes,
        src_lang: str = "ja",
        provider: str = "auto",
        custom_bubbles: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        with Image.open(io.BytesIO(image_bytes)) as img:
            width, height = img.size
            embedded_json = img.info.get("leardanti_bubbles")

        ocr_engine_used = "custom"
        if custom_bubbles is not None:
            detected = [
                {
                    "id": i + 1,
                    "bbox": [int(v) for v in b["bbox"]],
                    "source_text": str(b.get("source_text", "")).strip(),
                }
                for i, b in enumerate(custom_bubbles)
            ]
        elif embedded_json:
            parsed = json.loads(embedded_json)
            detected = [
                {"id": i + 1, "bbox": b["bbox"], "source_text": b["text"]}
                for i, b in enumerate(parsed)
            ]
            ocr_engine_used = "embedded-sample-boxes (0 tokens)"
        elif self.is_easyocr_installed():
            detected = self._detect_with_easyocr(image_bytes, src_lang=src_lang)
            ocr_engine_used = f"local-easyocr:{src_lang} (0 tokens)"
        elif os.getenv("GEMINI_API_KEY", "").strip():
            detected = await self._detect_with_gemini_vision(image_bytes, width, height)
            ocr_engine_used = "gemini-vision-fallback"
        else:
            detected = self._detect_light_bubbles_heuristic(image_bytes, src_lang)
            ocr_engine_used = "offline-bubble-heuristic (install easyocr for local neural OCR)"

        source_lines = [b["source_text"] for b in detected]
        translation_res = (
            await self.translator.translate_segments(
                segments=source_lines,
                src_lang=src_lang,
                dst_lang="th",
                provider=provider,
                style="comic",
            )
            if source_lines
            else {"segments": [], "summary": {"provider_used": provider, "total_segments": 0}}
        )

        translated_segments = translation_res["segments"]
        enriched_bubbles: list[dict[str, Any]] = []
        for idx, b in enumerate(detected):
            th_text = (
                translated_segments[idx]["translated"]
                if idx < len(translated_segments)
                else b["source_text"]
            )
            cached_flag = (
                translated_segments[idx]["cached"] if idx < len(translated_segments) else False
            )
            enriched_bubbles.append(
                {
                    "id": b["id"],
                    "bbox": b["bbox"],
                    "source_text": b["source_text"],
                    "translated_text": th_text,
                    "cached": cached_flag,
                }
            )

        rendered_png = render_thai_bubbles_on_image(image_bytes, enriched_bubbles)
        orig_b64 = base64.b64encode(image_bytes).decode("ascii")
        rendered_b64 = base64.b64encode(rendered_png).decode("ascii")

        return {
            "width": width,
            "height": height,
            "ocr_engine": ocr_engine_used,
            "bubbles": enriched_bubbles,
            "translation_summary": translation_res["summary"],
            "original_image_data_url": f"data:image/png;base64,{orig_b64}",
            "translated_image_data_url": f"data:image/png;base64,{rendered_b64}",
        }

    def _detect_with_easyocr(self, image_bytes: bytes, src_lang: str) -> list[dict[str, Any]]:
        import easyocr  # type: ignore

        langs = EASYOCR_LANG_MAP.get(src_lang, ["en"])
        cache_key = ",".join(langs)
        if cache_key not in self._easyocr_readers:
            self._easyocr_readers[cache_key] = easyocr.Reader(langs, gpu=False, verbose=False)
        reader = self._easyocr_readers[cache_key]
        ocr_rows = reader.readtext(image_bytes)
        raw_boxes: list[dict[str, Any]] = []
        for pts, text, conf in ocr_rows:
            if conf < 0.22 or not str(text).strip():
                continue
            xs = [int(p[0]) for p in pts]
            ys = [int(p[1]) for p in pts]
            raw_boxes.append(
                {
                    "bbox": [min(xs), min(ys), max(xs), max(ys)],
                    "text": str(text).strip(),
                }
            )
        return group_ocr_boxes_into_bubbles(raw_boxes)

    async def _detect_with_gemini_vision(
        self,
        image_bytes: bytes,
        width: int,
        height: int,
    ) -> list[dict[str, Any]]:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite").strip()
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        b64 = base64.b64encode(image_bytes).decode("ascii")
        prompt = (
            "Detect all comic speech bubbles containing text. Return ONLY a JSON array of objects "
            'with keys "box_2d" ([ymin, xmin, ymax, xmax] scaled 0..1000) and "text" (exact original text).'
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": "image/png", "data": b64}},
                    ]
                }
            ],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
        }
        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data = resp.json()

        raw_txt = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "[]")
        )
        items = json.loads(raw_txt)
        bubbles: list[dict[str, Any]] = []
        for idx, it in enumerate(items):
            box = it.get("box_2d") or [100, 100, 300, 400]
            ymin, xmin, ymax, xmax = box
            bubbles.append(
                {
                    "id": idx + 1,
                    "bbox": [
                        int(xmin * width / 1000),
                        int(ymin * height / 1000),
                        int(xmax * width / 1000),
                        int(ymax * height / 1000),
                    ],
                    "source_text": str(it.get("text", "")).strip(),
                }
            )
        return [b for b in bubbles if b["source_text"]]

    def _detect_light_bubbles_heuristic(
        self,
        image_bytes: bytes,
        src_lang: str,
    ) -> list[dict[str, Any]]:
        """Offline fallback box suggestion so users can edit text directly on Canvas without heavy dependencies."""
        with Image.open(io.BytesIO(image_bytes)) as img:
            w, h = img.size
        return [
            {
                "id": 1,
                "bbox": [int(w * 0.08), int(h * 0.08), int(w * 0.62), int(h * 0.32)],
                "source_text": f"(คลิกแก้ไขข้อความต้นฉบับ {src_lang.upper()} หรือติดตั้ง easyocr)",
            }
        ]

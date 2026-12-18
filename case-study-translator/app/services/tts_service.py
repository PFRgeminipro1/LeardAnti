from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import edge_tts

DEFAULT_TTS_CACHE_DIR = Path(__file__).resolve().parents[2] / ".cache" / "tts"

THAI_VOICES: dict[str, str] = {
    "female": "th-TH-PremwadeeNeural",
    "male": "th-TH-NiwatNeural",
}


class ThaiTTSService:
    """
    Free Neural Thai Text-to-Speech using `edge-tts` with SHA-256 MP3 disk caching.
    If offline or upstream TTS is unreachable, informs the frontend to gracefully
    use the browser's built-in `window.speechSynthesis` (`th-TH`) voice.
    """

    def __init__(self, cache_dir: Path | str | None = None) -> None:
        self.cache_dir = Path(cache_dir or DEFAULT_TTS_CACHE_DIR)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def resolve_voice(self, voice_key: str = "female") -> str:
        if voice_key in THAI_VOICES:
            return THAI_VOICES[voice_key]
        if voice_key.startswith("th-TH-"):
            return voice_key
        return THAI_VOICES["female"]

    def get_cache_path(self, text: str, voice: str, rate: str) -> Path:
        digest = hashlib.sha256(f"{voice}::{rate}::{text.strip()}".encode("utf-8")).hexdigest()
        return self.cache_dir / f"{digest}.mp3"

    async def synthesize(
        self,
        text: str,
        voice_key: str = "female",
        rate: str = "+0%",
    ) -> dict[str, Any]:
        cleaned = " ".join(text.strip().split())
        if not cleaned:
            raise ValueError("ไม่มีข้อความสำหรับอ่านออกเสียง")

        # Keep single synthesis chunks bounded so long chapters stream paragraph-by-paragraph cleanly
        cleaned = cleaned[:1500]
        voice = self.resolve_voice(voice_key)
        mp3_path = self.get_cache_path(cleaned, voice, rate)

        if mp3_path.exists() and mp3_path.stat().st_size > 128:
            return {
                "status": "ok",
                "cached": True,
                "voice": voice,
                "audio_filename": mp3_path.name,
                "file_path": str(mp3_path),
            }

        try:
            communicate = edge_tts.Communicate(text=cleaned, voice=voice, rate=rate)
            await communicate.save(str(mp3_path))
            return {
                "status": "ok",
                "cached": False,
                "voice": voice,
                "audio_filename": mp3_path.name,
                "file_path": str(mp3_path),
            }
        except Exception as exc:
            # Clean up partial file if created
            if mp3_path.exists():
                mp3_path.unlink(missing_ok=True)
            return {
                "status": "fallback_web_speech",
                "cached": False,
                "voice": "browser:th-TH",
                "reason": str(exc),
            }

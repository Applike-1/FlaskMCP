"""
TTS Service — engine-agnostic text-to-speech logic.

This module does **NOT** bundle any specific TTS engine.  Users must
provide a concrete ``TTSEngine`` subclass that wraps the TTS backend
they are licensed to use, such as:

  - Alibaba Tongyi TTS (阿里通义语音合成)
  - Tencent Cloud TTS (腾讯云语音合成)
  - Baidu TTS (百度语音合成)
  - CosyVoice / GPT-SoVITS / VITS (开源模型)
  - Any other commercial or open-source TTS provider

The framework provides:
  - An abstract TTSEngine interface
  - Book role-based multi-voice synthesis workflow
  - Audio ↔ text timeline mapping
  - Optional Alibaba Cloud OSS upload
"""

from __future__ import annotations

import os
import re
import time
import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Optional

from loguru import logger

from flask_mcp.plugins.tts.config import (
    BookConfig,
    BookRoleConfig,
    OSSConfig,
    TTSConfig,
    VoiceActorConfig,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _format_duration(seconds: float) -> str:
    """Convert seconds to MM:SS."""
    m = int(seconds // 60)
    s = int(seconds % 60)
    return f"{m:02d}:{s:02d}"


def _format_srt_time(ms: int) -> str:
    """Convert milliseconds to SRT timestamp HH:MM:SS,mmm."""
    hours = ms // 3_600_000
    minutes = (ms % 3_600_000) // 60_000
    seconds = (ms % 60_000) // 1_000
    millis = ms % 1_000
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


# ---------------------------------------------------------------------------
# Abstract TTS Engine
# ---------------------------------------------------------------------------

class TTSEngine(ABC):
    """
    Abstract base class for TTS engines.

    Implement this to plug in any TTS backend you have a licence for.

    Minimal example (wrapping a hypothetical SDK)::

        class MyCloudTTS(TTSEngine):
            def __init__(self, api_key: str):
                self.client = SomeSDK(api_key)

            async def synthesize(self, text, voice_id, speed, output_path):
                audio_bytes = await self.client.tts(text, voice=voice_id, speed=speed)
                with open(output_path, "wb") as f:
                    f.write(audio_bytes)

            async def list_voices(self, language, gender):
                return [{"id": "v1", "name": "...", "gender": "female", "language": "zh-CN"}]
    """

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        voice_id: str,
        speed: float,
        output_path: str,
    ) -> None:
        """
        Synthesize *text* into an audio file at *output_path*.

        Args:
            text:        The text to speak.
            voice_id:    Engine-specific voice identifier.
            speed:       Speed multiplier (1.0 = normal).
            output_path: Where to write the audio file (mp3/wav/…).
        """
        ...

    @abstractmethod
    async def list_voices(
        self,
        language: Optional[str] = None,
        gender: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        Return available voices, each as::

            {"id": "...", "name": "...", "gender": "male"|"female", "language": "zh-CN"}

        Implementations should filter by *language* and *gender* when provided.
        """
        ...


class DummyTTSEngine(TTSEngine):
    """
    Placeholder engine that writes an empty file.

    Use this for development / testing only.  Replace with a real engine
    before deploying to production.
    """

    async def synthesize(self, text, voice_id, speed, output_path):
        logger.warning(
            "DummyTTSEngine: no real audio generated. "
            "Please provide a concrete TTSEngine implementation."
        )
        with open(output_path, "wb") as f:
            f.write(b"")  # empty placeholder

    async def list_voices(self, language=None, gender=None):
        return [
            {"id": "dummy-female", "name": "Dummy Female", "gender": "female", "language": "zh-CN"},
            {"id": "dummy-male", "name": "Dummy Male", "gender": "male", "language": "zh-CN"},
        ]


# ---------------------------------------------------------------------------
# OSS uploader
# ---------------------------------------------------------------------------

class OSSUploader:
    """Thin wrapper around oss2 for uploading files."""

    def __init__(self, cfg: OSSConfig):
        self.cfg = cfg
        self._bucket = None

    @property
    def bucket(self):
        if self._bucket is None:
            import oss2
            auth = oss2.Auth(self.cfg.access_key_id, self.cfg.access_key_secret)
            self._bucket = oss2.Bucket(auth, self.cfg.endpoint, self.cfg.bucket_name)
        return self._bucket

    def upload(self, local_path: str, oss_key: str) -> Optional[str]:
        try:
            self.bucket.put_object_from_file(oss_key, local_path)
            return f"{self.cfg.get_domain()}/{oss_key}"
        except Exception as e:
            logger.error(f"OSS upload failed: {e}")
            return None


# ---------------------------------------------------------------------------
# TTSService
# ---------------------------------------------------------------------------

class TTSService:
    """
    Stateful TTS service.

    Delegates actual audio synthesis to a pluggable ``TTSEngine``.
    Also manages book role configs, timeline mapping, and OSS uploads.
    """

    def __init__(self, config: TTSConfig, engine: Optional[TTSEngine] = None):
        self.config = config
        self.engine: TTSEngine = engine or DummyTTSEngine()
        self._oss: Optional[OSSUploader] = None
        self._book_configs: dict[str, BookConfig] = dict(config.books)
        self._timelines: dict[str, dict] = {}

        os.makedirs(config.audio_dir, exist_ok=True)

    # ---- OSS -----------------------------------------------------------

    @property
    def oss(self) -> Optional[OSSUploader]:
        if self.config.oss.enabled and self._oss is None:
            self._oss = OSSUploader(self.config.oss)
        return self._oss

    # ---- Voices --------------------------------------------------------

    async def list_voices(
        self,
        language: str = "zh-CN",
        gender: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Delegate to the engine's voice listing."""
        return await self.engine.list_voices(language=language, gender=gender)

    # ---- Generate audio ------------------------------------------------

    async def generate_audio(
        self,
        text: str,
        voice_id: str = "",
        speed: float = 1.0,
        user_id: str = "anonymous",
        file_name: Optional[str] = None,
        file_path: Optional[str] = None,
    ) -> dict[str, Any]:
        """
        Generate an audio file from *text* via the configured engine.

        Returns a dict with url, name, size, duration, id.
        """
        if not text.strip():
            raise ValueError("文本内容不能为空")
        if not (0.25 <= speed <= 4.0):
            raise ValueError("语速必须在 0.25 到 4 之间")

        voice_id = voice_id or self.config.default_voice
        fname = file_name or f"{user_id}_{uuid.uuid4()}.mp3"
        fdir = file_path or self.config.audio_dir
        os.makedirs(fdir, exist_ok=True)
        audio_path = os.path.join(fdir, fname)

        t0 = time.time()
        await self.engine.synthesize(text, voice_id, speed, audio_path)
        elapsed = time.time() - t0
        logger.info(f"TTS generated in {elapsed:.2f}s → {audio_path}")

        file_size = os.path.getsize(audio_path) if os.path.exists(audio_path) else 0
        duration = self._get_audio_duration(audio_path)

        # Optional OSS upload
        audio_url = audio_path
        if self.oss:
            oss_key = f"audio/{fname}"
            url = self.oss.upload(audio_path, oss_key)
            if url:
                audio_url = url

        return {
            "url": audio_url,
            "name": fname,
            "size": f"{file_size / 1024:.1f}KB",
            "duration": _format_duration(duration),
            "id": fname,
        }

    # ---- Book synthesis ------------------------------------------------

    def configure_book(self, book_id: str, config: BookConfig):
        self._book_configs[book_id] = config

    def get_book_config(self, book_id: str) -> BookConfig:
        if book_id in self._book_configs:
            return self._book_configs[book_id]
        return self._default_book_config()

    async def book_synthesis(
        self,
        book_id: str,
        text: str,
        role_id: Optional[str] = None,
        version: str = "vip",
    ) -> dict[str, Any]:
        """Synthesise audio for a *book role* via the configured engine."""
        book_cfg = self.get_book_config(book_id)
        voice_id, voice_name = self._resolve_voice(book_cfg, role_id, version)
        speed = book_cfg.voice_settings.get("speed", 1.0)

        fname = f"{book_id}_{role_id or 'narrator'}_{uuid.uuid4()}.mp3"
        fdir = self.config.audio_dir
        os.makedirs(fdir, exist_ok=True)
        audio_path = os.path.join(fdir, fname)

        await self.engine.synthesize(text, voice_id, speed, audio_path)
        duration = self._get_audio_duration(audio_path)

        # OSS upload
        audio_url = audio_path
        if self.oss:
            a_url = self.oss.upload(audio_path, f"audio/{fname}")
            if a_url:
                audio_url = a_url

        return {
            "success": True,
            "audio_url": audio_url,
            "duration": _format_duration(duration),
            "voice_actor": voice_name,
            "voice_id": voice_id,
            "role_id": role_id,
            "version": version,
            "file_size": os.path.getsize(audio_path) if os.path.exists(audio_path) else 0,
            "oss_uploaded": audio_url.startswith("https://"),
        }

    def get_book_roles(self, book_id: str) -> dict[str, Any]:
        """Return role list for a book."""
        cfg = self.get_book_config(book_id)
        roles = []
        for r in cfg.roles.values():
            roles.append({
                "role_id": r.role_id,
                "role_name": r.role_name,
                "role_type": r.role_type,
                "vip_voice_actor": r.vip_voice_actor.model_dump() if r.vip_voice_actor else None,
                "svip_voice_actor": r.svip_voice_actor.model_dump() if r.svip_voice_actor else None,
            })
        return {
            "book_id": book_id,
            "version": cfg.version,
            "roles": roles,
            "voice_settings": cfg.voice_settings,
        }

    # ---- Timeline ------------------------------------------------------

    def create_timeline(
        self,
        book_id: str,
        text_content: str,
        audio_url: str,
        chapter_id: Optional[str] = None,
    ) -> dict[str, Any]:
        """Create an estimated audio↔text timeline."""
        segments = self._split_sentences(text_content)
        timeline = self._estimate_timeline(segments)
        key = f"{book_id}_{chapter_id or 'default'}"
        self._timelines[key] = {
            "book_id": book_id,
            "chapter_id": chapter_id,
            "audio_url": audio_url,
            "text_content": text_content,
            "timeline": timeline,
            "created_at": datetime.now().isoformat(),
        }
        return {"timeline_key": key, "segments_count": len(timeline), "timeline": timeline[:10]}

    def audio_position_to_text(self, book_id: str, audio_url: str, position_seconds: float) -> dict:
        tl = self._find_timeline(book_id=book_id, audio_url=audio_url)
        if not tl:
            return {"success": False, "message": "未找到对应的音频时间轴"}
        seg = self._find_segment_by_time(tl["timeline"], position_seconds)
        if not seg:
            return {"success": False, "message": "未找到对应时间的文字内容"}
        return {"success": True, **seg}

    def text_position_to_audio(self, book_id: str, text_content: str, text_position: int) -> dict:
        tl = self._find_timeline(book_id=book_id, text_content=text_content)
        if not tl:
            return {"success": False, "message": "未找到对应的文字时间轴"}
        seg = self._find_segment_by_text_pos(tl["timeline"], text_position)
        if not seg:
            return {"success": False, "message": "未找到对应文字的音频时间"}
        return {"success": True, "audio_position": seg["time_start"], **seg}

    def get_timeline(self, book_id: str, chapter_id: Optional[str] = None) -> Optional[dict]:
        key = f"{book_id}_{chapter_id or 'default'}"
        return self._timelines.get(key)

    # ===================================================================
    # Private helpers
    # ===================================================================

    @staticmethod
    def _get_audio_duration(path: str) -> float:
        """Try mutagen for duration; return 0 on any failure."""
        try:
            import mutagen
            audio = mutagen.File(path)
            return audio.info.length if audio and audio.info else 0.0
        except Exception:
            return 0.0

    def _resolve_voice(self, book_cfg: BookConfig, role_id: Optional[str], version: str):
        """Pick voice_id and friendly name for a role + version."""
        role = None
        if role_id:
            role = book_cfg.roles.get(role_id)
            if not role:
                for r in book_cfg.roles.values():
                    if r.role_name == role_id:
                        role = r
                        break

        if role:
            if version.upper() == "SVIP" and role.svip_voice_actor:
                return role.svip_voice_actor.voice_actor_id, role.svip_voice_actor.voice_actor_name
            if role.vip_voice_actor:
                return role.vip_voice_actor.voice_actor_id, role.vip_voice_actor.voice_actor_name

        # Fallback: narrator
        for r in book_cfg.roles.values():
            if r.role_type == 2:
                if version.upper() == "SVIP" and r.svip_voice_actor:
                    return r.svip_voice_actor.voice_actor_id, r.svip_voice_actor.voice_actor_name
                if r.vip_voice_actor:
                    return r.vip_voice_actor.voice_actor_id, r.vip_voice_actor.voice_actor_name

        return self.config.default_voice, "默认旁白"

    def _split_sentences(self, text: str) -> list[dict]:
        parts = re.split(r"[。！？.!?]", text)
        segs: list[dict] = []
        pos = 0
        for i, p in enumerate(parts):
            p = p.strip()
            if not p:
                pos += 1
                continue
            segs.append({
                "index": i,
                "text": p,
                "text_start": pos,
                "text_length": len(p),
                "text_end": pos + len(p),
            })
            pos += len(p) + 1
        return segs

    def _estimate_timeline(self, segments: list[dict]) -> list[dict]:
        cps = self.config.chars_per_second
        gap = self.config.segment_gap_seconds
        t = 0.0
        tl: list[dict] = []
        for seg in segments:
            dur = seg["text_length"] / cps
            tl.append({
                **seg,
                "time_start": round(t, 3),
                "time_end": round(t + dur, 3),
                "duration": round(dur, 3),
            })
            t += dur + gap
        return tl

    def _find_timeline(self, **match) -> Optional[dict]:
        for data in self._timelines.values():
            if all(data.get(k) == v for k, v in match.items() if v is not None):
                return data
        return None

    @staticmethod
    def _find_segment_by_time(tl: list[dict], t: float) -> Optional[dict]:
        for s in tl:
            if s["time_start"] <= t <= s["time_end"]:
                return s
        return None

    @staticmethod
    def _find_segment_by_text_pos(tl: list[dict], pos: int) -> Optional[dict]:
        for s in tl:
            if s["text_start"] <= pos <= s["text_end"]:
                return s
        return None

    @staticmethod
    def _default_book_config() -> BookConfig:
        """Fallback config with generic voice IDs (no vendor-specific IDs)."""
        return BookConfig(
            version="VIP",
            roles={
                "narrator": BookRoleConfig(
                    role_id="narrator", role_name="旁白", role_type=2,
                    vip_voice_actor=VoiceActorConfig(
                        voice_actor_id="default-female",
                        voice_actor_name="默认女声", gender=0,
                    ),
                    svip_voice_actor=VoiceActorConfig(
                        voice_actor_id="premium-female",
                        voice_actor_name="高级女声", gender=0,
                    ),
                ),
                "male_lead": BookRoleConfig(
                    role_id="male_lead", role_name="男主角", role_type=1,
                    vip_voice_actor=VoiceActorConfig(
                        voice_actor_id="default-male",
                        voice_actor_name="默认男声", gender=1,
                    ),
                    svip_voice_actor=VoiceActorConfig(
                        voice_actor_id="premium-male",
                        voice_actor_name="高级男声", gender=1,
                    ),
                ),
                "female_lead": BookRoleConfig(
                    role_id="female_lead", role_name="女主角", role_type=0,
                    vip_voice_actor=VoiceActorConfig(
                        voice_actor_id="default-female",
                        voice_actor_name="默认女声", gender=0,
                    ),
                    svip_voice_actor=VoiceActorConfig(
                        voice_actor_id="premium-female-2",
                        voice_actor_name="高级女声2", gender=0,
                    ),
                ),
            },
            voice_settings={"speed": 1.0, "pitch": 0, "volume": 100},
        )

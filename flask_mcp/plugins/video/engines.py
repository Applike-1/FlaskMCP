"""
Video Engines — abstract interface + built-in implementations.

Architecture:
  VideoEngine (abstract)
    ├── SadTalkerEngine       — SadTalker Gradio API
    ├── MuseTalkEngine        — MuseTalk API
    ├── LivePortraitEngine    — LivePortrait API
    ├── Wav2LipEngine         — Wav2Lip API
    └── CustomVideoEngine     — user-provided

All engines share the same interface: generate() and get_info().
"""

from __future__ import annotations

import os
import uuid
from abc import ABC, abstractmethod
from typing import Any, Optional

import httpx
from loguru import logger


class VideoEngine(ABC):
    """Abstract interface for any video generation backend."""

    @abstractmethod
    async def generate(
        self,
        image_path: str,
        audio_path: str,
        output_path: str,
    ) -> dict[str, Any]:
        """
        Generate a talking-head video from image + audio.

        Returns:
            {"video_path": str, "duration_s": float, "size_kb": float}
        """
        ...

    def get_info(self) -> dict[str, Any]:
        return {"engine": self.__class__.__name__}


class SadTalkerEngine(VideoEngine):
    """SadTalker — Audio-Driven Single Image Talking Face."""

    def __init__(self, api_url: str = "http://localhost:7860", timeout: int = 600):
        self.api_url = api_url.rstrip("/")
        self.timeout = timeout

    async def generate(self, image_path, audio_path, output_path):
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            with open(image_path, "rb") as img, open(audio_path, "rb") as aud:
                resp = await client.post(
                    f"{self.api_url}/api/predict",
                    files={"source_image": img, "driven_audio": aud},
                )
                resp.raise_for_status()
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                with open(output_path, "wb") as f:
                    f.write(resp.content)
        return {
            "video_path": output_path,
            "size_kb": round(os.path.getsize(output_path) / 1024, 1),
        }

    def get_info(self):
        return {"engine": "SadTalker", "api_url": self.api_url}


class MuseTalkEngine(VideoEngine):
    """MuseTalk — Real-Time High Quality Lip Synchronization."""

    def __init__(self, api_url: str = "http://localhost:8080", timeout: int = 600):
        self.api_url = api_url.rstrip("/")
        self.timeout = timeout

    async def generate(self, image_path, audio_path, output_path):
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            with open(image_path, "rb") as img, open(audio_path, "rb") as aud:
                resp = await client.post(
                    f"{self.api_url}/generate",
                    files={"image": img, "audio": aud},
                )
                resp.raise_for_status()
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                with open(output_path, "wb") as f:
                    f.write(resp.content)
        return {
            "video_path": output_path,
            "size_kb": round(os.path.getsize(output_path) / 1024, 1),
        }

    def get_info(self):
        return {"engine": "MuseTalk", "api_url": self.api_url}


class LivePortraitEngine(VideoEngine):
    """LivePortrait — Efficient Portrait Animation."""

    def __init__(self, api_url: str = "http://localhost:8888", timeout: int = 600):
        self.api_url = api_url.rstrip("/")
        self.timeout = timeout

    async def generate(self, image_path, audio_path, output_path):
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            with open(image_path, "rb") as img, open(audio_path, "rb") as aud:
                resp = await client.post(
                    f"{self.api_url}/animate",
                    files={"source": img, "audio": aud},
                )
                resp.raise_for_status()
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                with open(output_path, "wb") as f:
                    f.write(resp.content)
        return {
            "video_path": output_path,
            "size_kb": round(os.path.getsize(output_path) / 1024, 1),
        }

    def get_info(self):
        return {"engine": "LivePortrait", "api_url": self.api_url}


class Wav2LipEngine(VideoEngine):
    """Wav2Lip — Accurately Lip-syncing Videos In The Wild."""

    def __init__(self, api_url: str = "http://localhost:5555", timeout: int = 600):
        self.api_url = api_url.rstrip("/")
        self.timeout = timeout

    async def generate(self, image_path, audio_path, output_path):
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            with open(image_path, "rb") as img, open(audio_path, "rb") as aud:
                resp = await client.post(
                    f"{self.api_url}/generate",
                    files={"face": img, "audio": aud},
                )
                resp.raise_for_status()
                os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
                with open(output_path, "wb") as f:
                    f.write(resp.content)
        return {
            "video_path": output_path,
            "size_kb": round(os.path.getsize(output_path) / 1024, 1),
        }

    def get_info(self):
        return {"engine": "Wav2Lip", "api_url": self.api_url}


# =====================================================================
# Engine Registry
# =====================================================================

class VideoEngineRegistry:
    """Registry for multiple video generation engines."""

    def __init__(self):
        self._engines: dict[str, VideoEngine] = {}
        self._default: str = ""

    def register(self, name: str, engine: VideoEngine, default: bool = False):
        self._engines[name] = engine
        if default or not self._default:
            self._default = name
        logger.info(f"Video engine registered: {name} ({engine.__class__.__name__})")

    def get(self, name: str = "") -> VideoEngine:
        name = name or self._default
        if name not in self._engines:
            raise ValueError(f"Video engine not found: {name}. Available: {list(self._engines.keys())}")
        return self._engines[name]

    def list_engines(self) -> list[dict[str, Any]]:
        return [
            {"id": name, "is_default": name == self._default, **engine.get_info()}
            for name, engine in self._engines.items()
        ]

    @property
    def default_name(self) -> str:
        return self._default

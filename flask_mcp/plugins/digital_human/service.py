"""
Digital Human Service — manages avatars and drives talking-head generation.

Supports two modes:
  1. **builtin** — returns avatar metadata; the browser frontend handles
     CSS/JS-based face animation (blink, mouth sync, head sway).
  2. **backend API** — proxies to SadTalker / MuseTalk / LivePortrait
     for real video generation from image + audio.
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
from typing import Any, Optional

import httpx
from loguru import logger

from flask_mcp.plugins.digital_human.config import DigitalHumanConfig


class DigitalHumanService:
    """Manages avatar assets and drives talking-head backends."""

    def __init__(self, config: DigitalHumanConfig):
        self.config = config
        os.makedirs(config.avatar_dir, exist_ok=True)
        os.makedirs(config.video_dir, exist_ok=True)

    # ------------------------------------------------------------------
    # Avatar management
    # ------------------------------------------------------------------

    def list_avatars(self) -> list[dict[str, Any]]:
        """List all avatar images in the avatar directory."""
        avatars = []
        if not os.path.isdir(self.config.avatar_dir):
            return avatars
        for fname in os.listdir(self.config.avatar_dir):
            if fname.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                fpath = os.path.join(self.config.avatar_dir, fname)
                avatars.append({
                    "id": fname,
                    "name": os.path.splitext(fname)[0],
                    "path": fpath,
                    "url": f"/admin/digital_human/avatars/{fname}",
                    "size_kb": round(os.path.getsize(fpath) / 1024, 1),
                    "is_default": fname == self.config.default_avatar,
                })
        return avatars

    def save_avatar(self, filename: str, data: bytes) -> dict[str, Any]:
        """Save an uploaded avatar image."""
        safe_name = filename.replace("..", "").replace("/", "_").replace("\\", "_")
        if not safe_name:
            safe_name = f"avatar_{uuid.uuid4().hex[:8]}.png"
        fpath = os.path.join(self.config.avatar_dir, safe_name)
        with open(fpath, "wb") as f:
            f.write(data)
        logger.info(f"Avatar saved: {fpath} ({len(data)} bytes)")
        return {
            "id": safe_name,
            "name": os.path.splitext(safe_name)[0],
            "url": f"/admin/digital_human/avatars/{safe_name}",
            "size_kb": round(len(data) / 1024, 1),
        }

    def delete_avatar(self, avatar_id: str) -> bool:
        fpath = os.path.join(self.config.avatar_dir, avatar_id)
        if os.path.exists(fpath):
            os.remove(fpath)
            return True
        return False

    def set_default_avatar(self, avatar_id: str) -> dict[str, Any]:
        fpath = os.path.join(self.config.avatar_dir, avatar_id)
        if not os.path.exists(fpath):
            raise FileNotFoundError(f"Avatar not found: {avatar_id}")
        self.config.default_avatar = avatar_id
        return {"default_avatar": avatar_id}

    def get_default_avatar(self) -> dict[str, Any]:
        """Get current default avatar info for the frontend."""
        if self.config.default_avatar:
            fpath = os.path.join(self.config.avatar_dir, self.config.default_avatar)
            if os.path.exists(fpath):
                return {
                    "id": self.config.default_avatar,
                    "url": f"/admin/digital_human/avatars/{self.config.default_avatar}",
                    "idle_animation": self.config.idle_animation,
                    "backend_type": self.config.backend_type,
                }
        return {
            "id": "",
            "url": "",
            "idle_animation": self.config.idle_animation,
            "backend_type": self.config.backend_type,
        }

    # ------------------------------------------------------------------
    # Talking-head generation (backend API mode)
    # ------------------------------------------------------------------

    async def generate_talking_video(
        self,
        avatar_id: str,
        audio_path: str,
        text: str = "",
    ) -> dict[str, Any]:
        """
        Generate a talking-head video from avatar + audio.

        In **builtin** mode, returns metadata for the frontend JS animator.
        In **backend API** mode, calls SadTalker/MuseTalk/LivePortrait.
        """
        avatar_file = os.path.join(self.config.avatar_dir, avatar_id)
        if not os.path.exists(avatar_file):
            raise FileNotFoundError(f"Avatar not found: {avatar_id}")

        if self.config.backend_type == "builtin":
            # Builtin mode: no real video generation, frontend handles animation
            return {
                "mode": "builtin",
                "avatar_id": avatar_id,
                "avatar_url": f"/admin/digital_human/avatars/{avatar_id}",
                "audio_url": audio_path if audio_path.startswith("/") else f"/{audio_path}",
                "text": text,
                "animation": "talking",
            }

        # Backend API mode
        if not self.config.backend_url:
            raise ValueError("backend_url is required for non-builtin mode")

        output_name = f"dh_{uuid.uuid4().hex[:12]}.mp4"
        output_path = os.path.join(self.config.video_dir, output_name)

        if self.config.backend_type == "sadtalker":
            return await self._call_sadtalker(avatar_file, audio_path, output_path, output_name)
        elif self.config.backend_type == "musetalk":
            return await self._call_musetalk(avatar_file, audio_path, output_path, output_name)
        elif self.config.backend_type == "liveportrait":
            return await self._call_liveportrait(avatar_file, audio_path, output_path, output_name)
        else:
            return await self._call_custom(avatar_file, audio_path, output_path, output_name)

    async def _call_sadtalker(self, image_path, audio_path, output_path, output_name) -> dict:
        """Call SadTalker Gradio API."""
        url = self.config.backend_url.rstrip("/") + "/api/predict"
        async with httpx.AsyncClient(timeout=self.config.timeout) as client:
            with open(image_path, "rb") as img_f, open(audio_path, "rb") as aud_f:
                resp = await client.post(url, files={
                    "source_image": (os.path.basename(image_path), img_f, "image/png"),
                    "driven_audio": (os.path.basename(audio_path), aud_f, "audio/mpeg"),
                })
                resp.raise_for_status()
                with open(output_path, "wb") as out_f:
                    out_f.write(resp.content)
        return {
            "mode": "sadtalker",
            "video_url": f"/admin/digital_human/videos/{output_name}",
            "video_path": output_path,
            "size_kb": round(os.path.getsize(output_path) / 1024, 1),
        }

    async def _call_musetalk(self, image_path, audio_path, output_path, output_name) -> dict:
        """Call MuseTalk API."""
        url = self.config.backend_url.rstrip("/") + "/generate"
        async with httpx.AsyncClient(timeout=self.config.timeout) as client:
            with open(image_path, "rb") as img_f, open(audio_path, "rb") as aud_f:
                resp = await client.post(url, files={
                    "image": (os.path.basename(image_path), img_f),
                    "audio": (os.path.basename(audio_path), aud_f),
                })
                resp.raise_for_status()
                with open(output_path, "wb") as out_f:
                    out_f.write(resp.content)
        return {
            "mode": "musetalk",
            "video_url": f"/admin/digital_human/videos/{output_name}",
            "video_path": output_path,
            "size_kb": round(os.path.getsize(output_path) / 1024, 1),
        }

    async def _call_liveportrait(self, image_path, audio_path, output_path, output_name) -> dict:
        """Call LivePortrait API."""
        url = self.config.backend_url.rstrip("/") + "/animate"
        async with httpx.AsyncClient(timeout=self.config.timeout) as client:
            with open(image_path, "rb") as img_f, open(audio_path, "rb") as aud_f:
                resp = await client.post(url, files={
                    "source": (os.path.basename(image_path), img_f),
                    "audio": (os.path.basename(audio_path), aud_f),
                })
                resp.raise_for_status()
                with open(output_path, "wb") as out_f:
                    out_f.write(resp.content)
        return {
            "mode": "liveportrait",
            "video_url": f"/admin/digital_human/videos/{output_name}",
            "video_path": output_path,
            "size_kb": round(os.path.getsize(output_path) / 1024, 1),
        }

    async def _call_custom(self, image_path, audio_path, output_path, output_name) -> dict:
        """Call a generic custom backend API."""
        url = self.config.backend_url.rstrip("/") + "/generate"
        async with httpx.AsyncClient(timeout=self.config.timeout) as client:
            with open(image_path, "rb") as img_f, open(audio_path, "rb") as aud_f:
                resp = await client.post(url, files={
                    "image": (os.path.basename(image_path), img_f),
                    "audio": (os.path.basename(audio_path), aud_f),
                })
                resp.raise_for_status()
                with open(output_path, "wb") as out_f:
                    out_f.write(resp.content)
        return {
            "mode": "custom",
            "video_url": f"/admin/digital_human/videos/{output_name}",
            "video_path": output_path,
            "size_kb": round(os.path.getsize(output_path) / 1024, 1),
        }

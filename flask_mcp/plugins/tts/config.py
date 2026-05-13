"""
TTS Plugin configuration models.

The TTS plugin is engine-agnostic.  Users must supply a concrete
``TTSEngine`` implementation (see ``service.py``) that wraps whichever
commercial / open-source TTS backend they are licensed to use
(e.g. Alibaba Tongyi, Tencent Cloud, Baidu, CosyVoice, VITS, etc.).
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class OSSConfig(BaseModel):
    """Alibaba Cloud OSS configuration for audio file storage."""

    enabled: bool = False
    access_key_id: str = ""
    access_key_secret: str = ""
    endpoint: str = "oss-cn-hangzhou.aliyuncs.com"
    bucket_name: str = ""
    domain: str = ""  # auto-derived if empty

    def get_domain(self) -> str:
        if self.domain:
            return self.domain
        return f"https://{self.bucket_name}.{self.endpoint}"


class VoiceActorConfig(BaseModel):
    """A voice actor bound to a specific TTS engine voice."""

    voice_actor_id: str          # engine-specific voice id
    voice_actor_name: str        # display name
    voice_code: str = ""         # optional alias
    gender: int = 0              # 0=female, 1=male


class BookRoleConfig(BaseModel):
    """Configuration for a single role inside a book."""

    role_id: str
    role_name: str
    role_type: int = 2           # 0=主角  1=配角  2=旁白
    vip_voice_actor: Optional[VoiceActorConfig] = None
    svip_voice_actor: Optional[VoiceActorConfig] = None


class BookConfig(BaseModel):
    """Full voice configuration for a book."""

    version: str = "VIP"
    roles: dict[str, BookRoleConfig] = Field(default_factory=dict)
    voice_settings: dict[str, Any] = Field(default_factory=lambda: {
        "speed": 1.0, "pitch": 0, "volume": 100,
    })
    advanced_features: dict[str, Any] = Field(default_factory=dict)


class TTSConfig(BaseModel):
    """Top-level TTS plugin configuration."""

    audio_dir: str = "static/audio"
    default_voice: str = "default"
    default_speed: float = 1.0
    max_text_length: int = 100_000
    chars_per_second: float = 3.5          # used for timeline estimation
    segment_gap_seconds: float = 0.2       # gap between timeline segments
    oss: OSSConfig = Field(default_factory=OSSConfig)
    books: dict[str, BookConfig] = Field(default_factory=dict)

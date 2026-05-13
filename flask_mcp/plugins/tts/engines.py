"""
Built-in TTS engine implementations.

Currently ships:
  - ``EdgeTTSEngine`` — wraps the ``edge-tts`` library (Microsoft Edge online TTS).

Install the optional dependency first::

    pip install flask-mcp-framework[tts-edge]
    # or directly:
    pip install edge-tts
"""

from __future__ import annotations

import os
from typing import Any, Optional

from loguru import logger

from flask_mcp.plugins.tts.service import TTSEngine


class EdgeTTSEngine(TTSEngine):
    """
    TTS engine backed by `edge-tts <https://github.com/rany2/edge-tts>`_.

    Uses Microsoft Edge's free online TTS service via WebSocket.
    Supports 400+ voices across 100+ languages, with rate / volume / pitch
    control.

    Args:
        rate:   Speech rate adjustment, e.g. ``"+0%"``, ``"-20%"``, ``"+50%"``.
        volume: Volume adjustment, e.g. ``"+0%"``, ``"-50%"``.
        pitch:  Pitch adjustment, e.g. ``"+0Hz"``, ``"-10Hz"``.
        proxy:  Optional HTTP proxy URL for the WebSocket connection.

    Example::

        from flask_mcp.plugins.tts import TTSPlugin, TTSConfig
        from flask_mcp.plugins.tts.engines import EdgeTTSEngine

        engine = EdgeTTSEngine(rate="-10%")
        plugin = TTSPlugin(config=TTSConfig(default_voice="zh-CN-XiaoxiaoNeural"), engine=engine)
    """

    def __init__(
        self,
        rate: str = "+0%",
        volume: str = "+0%",
        pitch: str = "+0Hz",
        proxy: Optional[str] = None,
    ):
        self.rate = rate
        self.volume = volume
        self.pitch = pitch
        self.proxy = proxy

    # ------------------------------------------------------------------
    # TTSEngine interface
    # ------------------------------------------------------------------

    async def synthesize(
        self,
        text: str,
        voice_id: str,
        speed: float,
        output_path: str,
    ) -> None:
        """
        Synthesize *text* to an MP3 file at *output_path* using edge-tts.

        The *speed* float is converted to edge-tts's rate string format
        (e.g. 1.2 → ``"+20%"``, 0.8 → ``"-20%"``).  If the caller also
        set a global ``rate`` in the constructor, the per-call *speed*
        takes precedence.
        """
        try:
            import edge_tts
        except ImportError as exc:
            raise ImportError(
                "edge-tts is not installed. "
                "Install it with: pip install edge-tts"
            ) from exc

        # Convert speed float → edge-tts rate string
        rate = self._speed_to_rate(speed)

        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)

        communicate = edge_tts.Communicate(
            text,
            voice_id,
            rate=rate,
            volume=self.volume,
            pitch=self.pitch,
            proxy=self.proxy,
        )
        await communicate.save(output_path)
        logger.debug(f"EdgeTTS: saved {output_path} (voice={voice_id}, rate={rate})")

    async def list_voices(
        self,
        language: Optional[str] = None,
        gender: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """
        List available voices from Microsoft Edge TTS service.

        Returns a list of dicts, each with at least::

            {"id": "zh-CN-XiaoxiaoNeural", "name": "Xiaoxiao", "gender": "female", "language": "zh-CN"}
        """
        try:
            import edge_tts
        except ImportError as exc:
            raise ImportError(
                "edge-tts is not installed. "
                "Install it with: pip install edge-tts"
            ) from exc

        raw_voices = await edge_tts.list_voices()

        result: list[dict[str, Any]] = []
        for v in raw_voices:
            voice_lang = v.get("Locale", "")
            voice_gender = v.get("Gender", "").lower()  # "Male"/"Female" → lowercase
            voice_name = v.get("ShortName", "")

            # Filter by language
            if language and not voice_lang.startswith(language):
                continue
            # Filter by gender
            if gender and voice_gender != gender.lower():
                continue

            local_name = v.get("LocalName", "")   # e.g. 晓晓, 云希
            display_name = v.get("DisplayName", "")  # e.g. Xiaoxiao, Yunxi
            friendly = f"{local_name} ({display_name})" if local_name else display_name or voice_name

            result.append({
                "id": voice_name,
                "name": friendly,
                "short_name": voice_name,
                "local_name": local_name,
                "display_name": display_name,
                "gender": voice_gender,
                "language": voice_lang,
                "style_list": v.get("StyleList", []),
                "voice_personalities": v.get("VoiceTag", {}).get("VoicePersonalities", []),
            })

        return result

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _speed_to_rate(self, speed: float) -> str:
        """
        Convert a numeric speed multiplier to edge-tts rate string.

        - ``1.0`` → ``"+0%"``
        - ``1.5`` → ``"+50%"``
        - ``0.8`` → ``"-20%"``
        """
        if abs(speed - 1.0) < 0.01:
            return self.rate  # use constructor default
        pct = round((speed - 1.0) * 100)
        return f"+{pct}%" if pct >= 0 else f"{pct}%"

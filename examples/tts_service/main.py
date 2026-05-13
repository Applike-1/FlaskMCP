"""
FlaskMCP TTS Demo
=================

Minimal example: TTS-only capability with EdgeTTS engine.
For the full platform, run ``python main.py`` from the project root.
"""

import os
from flask import redirect
from flask_mcp import FlaskMCPApp
from flask_mcp.plugins.tts import TTSPlugin, TTSConfig
from flask_mcp.plugins.tts.engines import EdgeTTSEngine

app = FlaskMCPApp("FlaskMCP-TTS-Demo")
app.plugin_manager.register(TTSPlugin(
    config=TTSConfig(audio_dir="static/audio"),
    engine=EdgeTTSEngine(),
))

@app.flask_app.route("/")
def index():
    return redirect("/admin")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

<div align="center">

# 🔌 FlaskMCP

### Open-Source AI Capability Platform

**全解耦 · 插件化 · 热插拔 · MCP 原生**

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://python.org)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![MCP Compatible](https://img.shields.io/badge/MCP-compatible-purple.svg)](https://modelcontextprotocol.io)

[快速开始](#-quick-start) · [架构设计](#-architecture) · [插件列表](#-plugins) · [自定义引擎](#-custom-engines) · [配置说明](#-configuration) · [API 文档](#-api-reference)

</div>

---

**FlaskMCP** 是一个 **全解耦的 AI 能力集成平台**，基于 Flask + MCP (Model Context Protocol) 构建。每种 AI 能力都通过 **抽象 Engine 接口** 实现，后端模型可热插拔替换，零业务代码改动。

```
   你的应用 / Agent / MCP 客户端
            │
            ▼
   ┌─── FlaskMCP ───────────────────────────────┐
   │                                             │
   │   🔊 TTS     🧠 LLM    🎥 Video   🤖 Dify │
   │   │          │         │          │        │
   │   ├ EdgeTTS  ├ DeepSeek ├ SadTalker ├ Chat │
   │   ├ CosyVoice├ OpenAI   ├ MuseTalk  ├ Workflow
   │   ├ GPT-SoVITS├ Claude  ├ LivePortrait      │
   │   └ Azure    └ Qwen    └ Wav2Lip           │
   │                                             │
   │   🧑 DigitalHuman    🔗 API Hub (管道编排)   │
   └─────────────────────────────────────────────┘
```

## ✨ Why FlaskMCP?

| | 传统方案 | FlaskMCP |
|---|---|---|
| **模型切换** | 改代码、改接口、重新部署 | 改一行环境变量，热切换 |
| **能力集成** | 每对接一个能力写一套 adapter | 实现 `Engine` 接口，自动注册 |
| **能力串联** | 手动写胶水代码 | API Hub 管道编排，声明式 JSON |
| **协议兼容** | 自定义 API | MCP 标准协议，兼容 Claude/Cursor/Windsurf |
| **管理界面** | 没有 / 各写各的 | 统一 Admin Dashboard |

## 🚀 Quick Start

### 1. 克隆 & 安装

```bash
git clone https://github.com/flask-mcp/flask-mcp-framework.git
cd flask-mcp-framework
pip install -e ".[all]"
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env，填入你的 API Key（只填你需要的，其余留空即可）
```

### 3. 启动

```bash
python main.py
```

```
  _____ _           _    __  __  ____ ____
 |  ___| | __ _ ___| | _|  \/  |/ ___|  _ \
 | |_  | |/ _` / __| |/ / |\/| | |   | |_) |
 |  _| | | (_| \__ \   <| |  | | |___|  __/
 |_|   |_|\__,_|___/_|\_\_|  |_|\____|_|

  AI Capability Platform — v0.1.0
  Plugins: TTS · LLM · Video · Dify · DigitalHuman · API Hub

  Dashboard   →  http://localhost:5000/admin
  MCP (SSE)   →  http://localhost:5000/mcp/sse
  MCP (HTTP)  →  POST http://localhost:5000/mcp
```

### 4. 连接 MCP 客户端

Claude Desktop / Cursor / Windsurf 等任意 MCP 客户端均可连接：

```json
{
  "mcpServers": {
    "flaskmcp": {
      "url": "http://localhost:5000/mcp/sse"
    }
  }
}
```

### 最小示例 (不需要任何 API Key)

```python
from flask_mcp import FlaskMCPApp
from flask_mcp.plugins.tts import TTSPlugin, TTSConfig
from flask_mcp.plugins.tts.engines import EdgeTTSEngine

app = FlaskMCPApp("MyApp")
app.plugin_manager.register(TTSPlugin(
    config=TTSConfig(default_voice="zh-CN-XiaoxiaoNeural"),
    engine=EdgeTTSEngine(),   # 免费，无需 API Key
))
app.run()
```

## 🏗 Architecture

### 核心设计：三层解耦

```
┌─────────────────────────────────────────────────────────────┐
│  Layer 3 · Plugin                                           │
│  注册 MCP Tools / Resources / Prompts，不关心后端是谁        │
│                                                             │
│  Layer 2 · Engine Registry                                  │
│  管理同类型的多个引擎实例，运行时切换，按环境变量自动发现      │
│                                                             │
│  Layer 1 · Abstract Engine                                  │
│  定义接口契约 (chat / synthesize / generate)，一次实现永久复用│
└─────────────────────────────────────────────────────────────┘
```

### 目录结构

```
flask-mcp/
├── main.py                        # ← 项目入口 (Application Factory)
├── .env.example                   # ← 环境变量模板
├── config.yaml.example            # ← YAML 配置模板
│
├── flask_mcp/
│   ├── core/
│   │   ├── app.py                 # FlaskMCPApp 主类
│   │   ├── config.py              # Pydantic 配置
│   │   └── registry.py            # Tool / Resource / Prompt 注册表
│   ├── server/                    # MCP 协议服务器 (SSE + HTTP)
│   ├── client/                    # MCP 客户端 (单/多服务器)
│   ├── agent/                     # LangChain + LangGraph Agent
│   ├── plugins/
│   │   ├── base.py                # PluginBase 抽象基类
│   │   ├── tts/                   # 🔊 语音合成插件
│   │   │   ├── engines.py         #    TTSEngine → EdgeTTS 实现
│   │   │   ├── plugin.py          #    注册 9 tools + 3 resources
│   │   │   └── ...
│   │   ├── llm/                   # 🧠 大语言模型插件
│   │   │   ├── engines.py         #    LLMEngine → DeepSeek/OpenAI/Claude/Qwen
│   │   │   └── plugin.py          #    注册 4 tools + 1 resource
│   │   ├── video/                 # 🎥 视频生成插件
│   │   │   ├── engines.py         #    VideoEngine → SadTalker/MuseTalk/...
│   │   │   └── plugin.py          #    注册 3 tools + 1 resource
│   │   ├── dify/                  # 🤖 Dify 工作流插件
│   │   ├── digital_human/         # 🧑 数字人插件
│   │   └── api_hub/               # 🔗 接口平台 (管道编排)
│   ├── web/
│   │   └── templates/admin/       # Admin Dashboard UI
│   └── cli.py                     # CLI 工具 (flaskmcp run/init/config)
│
├── examples/
│   ├── quickstart/                # 最小示例
│   ├── tts_service/               # TTS 单能力示例
│   ├── agent_chat/                # Agent 对话示例
│   └── plugin_example/            # 自定义插件示例
│
└── tests/
```

## 🔌 Plugins

所有能力通过插件提供，每个插件独立、可选、互不依赖。

| 插件 | 标签 | Tools | Resources | 说明 |
|------|------|-------|-----------|------|
| **🔊 TTS** | `tts` | 9 | 3 | 语音合成，内置 EdgeTTS 引擎 |
| **🧠 LLM** | `llm` | 4 | 1 | 大模型对话，支持 4 种引擎 |
| **🎥 Video** | `video` | 3 | 1 | 说话视频生成，支持 4 种引擎 |
| **🤖 Dify** | `dify` | 7 | 2 | Dify 工作流后端集成 |
| **🧑 DigitalHuman** | `dh` | 5 | 2 | 数字人形象 + 唇形动画 |
| **🔗 API Hub** | `hub` | 8 | 2 | 统一接口发现 + 管道编排 |

### API Hub 管道编排

API Hub 是平台的"神经中枢"，自动发现所有插件注册的接口，并支持将它们串联为管道：

```
文字 ─→ TTS 语音 ─→ 数字人播报
Dify 回答 ─→ TTS 语音 ─→ 数字人说话
用户问题 ─→ LLM 回答 ─→ TTS 语音
```

内置 4 条管道模板，也可以通过 Admin UI 或 MCP 工具自定义创建。

## 🔧 Custom Engines

每种能力的核心是一个 **抽象 Engine 接口**。实现它，即可接入任何后端。

### LLM Engine

```python
from flask_mcp.plugins.llm.engines import LLMEngine

class MyLLMEngine(LLMEngine):
    async def chat(self, messages, model="", temperature=0.7, max_tokens=4096):
        result = await my_api.call(messages)
        return {"content": result.text, "model": "my-model", "usage": {}}

    async def list_models(self):
        return [{"id": "my-model", "name": "My Model", "description": "..."}]
```

### TTS Engine

```python
from flask_mcp.plugins.tts.service import TTSEngine

class MyTTSEngine(TTSEngine):
    async def synthesize(self, text, voice_id, speed, output_path):
        audio = await my_tts_api.generate(text, voice=voice_id)
        with open(output_path, "wb") as f:
            f.write(audio)

    async def list_voices(self, language=None, gender=None):
        return [{"ShortName": "voice-1", "Gender": "Female", "Locale": "zh-CN"}]
```

### Video Engine

```python
from flask_mcp.plugins.video.engines import VideoEngine

class MyVideoEngine(VideoEngine):
    async def generate(self, image_path, audio_path, output_path):
        await my_video_api.make_talking_head(image_path, audio_path, output_path)
        return {"video_path": output_path}
```

### 注册引擎

```python
from flask_mcp.plugins.llm.engines import LLMEngineRegistry

registry = LLMEngineRegistry()
registry.register("my-engine", MyLLMEngine(), default=True)
app.plugin_manager.register(LLMPlugin(engine_registry=registry))
```

## ⚙ Configuration

### 环境变量 (`.env`)

只需设置你要用的能力对应的 Key，其余留空即可——未配置的插件会优雅跳过。

```bash
# LLM — 设哪个就启用哪个引擎
DEEPSEEK_API_KEY=sk-xxx
OPENAI_API_KEY=sk-xxx
ANTHROPIC_API_KEY=sk-xxx
QWEN_API_KEY=sk-xxx

# Video — 设 URL 就启用对应引擎
SADTALKER_URL=http://localhost:7860
MUSETALK_URL=http://localhost:8080

# Dify
DIFY_API_KEY=app-xxx
DIFY_BASE_URL=http://localhost

# TTS
TTS_VOICE=zh-CN-XiaoxiaoNeural

# Server
PORT=5000
DEBUG=true
```

### YAML 配置 (`config.yaml`)

```yaml
server:
  name: FlaskMCP
  host: 0.0.0.0
  port: 5000
  transport: sse

llm:
  provider: openai
  model: deepseek-chat
  api_key: "sk-..."
  base_url: "https://api.deepseek.com/v1"

agent:
  enabled: true
  memory_enabled: true
```

### CLI

```bash
flaskmcp init my_project     # 生成项目脚手架
flaskmcp run -c config.yaml  # 从配置文件启动
flaskmcp config              # 生成默认配置
```

## 📋 API Reference

### MCP Protocol

兼容所有 MCP 客户端 (Claude Desktop, Cursor, Windsurf, VS Code, etc.)

| Transport | Endpoint |
|-----------|----------|
| SSE | `GET /mcp/sse` → `POST /mcp/message` |
| Streamable HTTP | `POST /mcp` |

### REST API

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/health` | GET | 健康检查 |
| `/api/tools` | GET | 列出所有工具 |
| `/api/tools/<name>/call` | POST | 调用工具 |
| `/api/resources` | GET | 列出资源 |
| `/api/prompts` | GET | 列出提示词 |
| `/api/chat` | POST | Agent 对话 |
| `/api/config` | GET | 运行配置 |

### Admin Dashboard

访问 `http://localhost:5000/admin`，包含 12 个功能标签页：

| Tab | 功能 |
|-----|------|
| Overview | 平台概览、统计 |
| Tools / Resources / Prompts | MCP 注册表浏览 |
| Chat | 内置 Agent 对话 |
| 🔊 TTS | 语音合成测试 |
| 🧠 大模型 | LLM 多引擎对话 |
| 🎥 视频 | 说话视频生成 |
| 🤖 Dify | Dify 工作流调用 |
| 🧑 数字人 | 数字人形象动画 |
| 🔗 接口平台 | 接口发现 + 管道编排 |

## 🤝 Contributing

```bash
git clone https://github.com/flask-mcp/flask-mcp-framework.git
cd flask-mcp-framework
pip install -e ".[dev]"

pytest                   # 运行测试
black flask_mcp/         # 代码格式化
ruff check flask_mcp/    # Lint
```

欢迎 PR！请确保：
- 新功能附带测试
- 遵循现有的 Engine 抽象模式
- 插件间零耦合

## 📄 License

[MIT License](LICENSE) — 完全开源，自由使用，商用无忧。

---

<div align="center">
<sub>Built with ❤️ by the FlaskMCP community</sub>
</div>

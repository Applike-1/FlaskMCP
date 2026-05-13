# FlaskMCP 语音合成（TTS）完整指南

> 本文档面向学习者，从零开始介绍如何在 FlaskMCP 框架中使用语音合成能力。

---

## 目录

1. [架构概览](#1-架构概览)
2. [快速开始](#2-快速开始)
3. [核心概念](#3-核心概念)
4. [EdgeTTS 引擎详解](#4-edgetts-引擎详解)
5. [前端操作界面](#5-前端操作界面)
6. [MCP 工具列表](#6-mcp-工具列表)
7. [API 调用示例](#7-api-调用示例)
8. [自定义引擎开发](#8-自定义引擎开发)
9. [进阶功能](#9-进阶功能)
10. [常见问题](#10-常见问题)

---

## 1. 架构概览

```
┌─────────────────────────────────────────────────┐
│                  FlaskMCP App                    │
│                                                  │
│  ┌──────────┐  ┌───────────┐  ┌──────────────┐  │
│  │ MCP 协议  │  │  Flask API │  │  Web 前端     │  │
│  │ /mcp     │  │  /api/*   │  │  /           │  │
│  └────┬─────┘  └─────┬─────┘  └──────┬───────┘  │
│       │              │               │           │
│       └──────────────┼───────────────┘           │
│                      ▼                           │
│            ┌──────────────────┐                   │
│            │   TTS Plugin     │                   │
│            │   (9 工具)        │                   │
│            └────────┬─────────┘                   │
│                     ▼                            │
│            ┌──────────────────┐                   │
│            │   TTSService     │                   │
│            └────────┬─────────┘                   │
│                     ▼                            │
│            ┌──────────────────┐                   │
│            │   TTSEngine      │  ← 抽象接口       │
│            │   (可替换引擎)    │                   │
│            └────────┬─────────┘                   │
│                     ▼                            │
│       ┌─────────────────────────┐                │
│       │     EdgeTTSEngine       │  ← 内置实现     │
│       │  (微软 Edge 在线 TTS)    │                │
│       └─────────────────────────┘                │
└─────────────────────────────────────────────────┘
```

**设计理念：引擎无关**

TTS 插件采用策略模式，通过抽象 `TTSEngine` 接口与具体的语音合成服务解耦。框架内置了 `EdgeTTSEngine`（基于微软 Edge 浏览器的免费在线 TTS），同时支持用户实现自己的引擎对接任意 TTS 服务。

---

## 2. 快速开始

### 2.1 安装

```bash
# 安装框架 + EdgeTTS 引擎
pip install flask-mcp-framework[tts-edge]
```

### 2.2 最小示例

```python
from flask_mcp import FlaskMCPApp
from flask_mcp.plugins.tts import TTSPlugin, TTSConfig
from flask_mcp.plugins.tts.engines import EdgeTTSEngine

# 创建应用
app = FlaskMCPApp("我的TTS应用")

# 创建引擎和配置
engine = EdgeTTSEngine()
config = TTSConfig(default_voice="zh-CN-XiaoxiaoNeural")

# 注册 TTS 插件
app.plugin_manager.register(TTSPlugin(config=config, engine=engine))

# 启动
app.run(host="0.0.0.0", port=5000)
```

启动后访问：
- **http://localhost:5000/** — 语音合成前端界面
- **http://localhost:5000/admin** — 管理后台
- **http://localhost:5000/mcp** — MCP 协议端点

### 2.3 命令行快速测试

```bash
# 列出可用声音
curl -X POST http://localhost:5000/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"tools/call","params":{"name":"tts_list_voices","arguments":{"language":"zh-CN"}},"id":"1"}'

# 合成语音
curl -X POST http://localhost:5000/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","method":"tools/call","params":{"name":"tts_generate_audio","arguments":{"text":"你好世界","voice_id":"zh-CN-XiaoxiaoNeural"}},"id":"2"}'
```

---

## 3. 核心概念

### 3.1 文件结构

```
flask_mcp/plugins/tts/
├── __init__.py       # 包导出
├── config.py         # 配置模型（TTSConfig, BookRoleConfig 等）
├── service.py        # TTSService + 抽象 TTSEngine 接口
├── engines.py        # 内置引擎实现（EdgeTTSEngine）
└── plugin.py         # MCP 插件注册（工具、资源、提示词）
```

### 3.2 三层架构

| 层级 | 文件 | 职责 |
|------|------|------|
| **Plugin** | `plugin.py` | 将 TTS 能力注册为 MCP 工具/资源/提示词 |
| **Service** | `service.py` | 业务逻辑：音频生成、角色配音、时间轴、OSS 上传 |
| **Engine** | `engines.py` | 底层语音合成：调用具体的 TTS SDK |

### 3.3 TTSEngine 抽象接口

```python
from abc import ABC, abstractmethod

class TTSEngine(ABC):
    @abstractmethod
    async def synthesize(self, text: str, voice_id: str, speed: float, output_path: str) -> None:
        """将文本合成为音频文件"""
        ...

    @abstractmethod
    async def list_voices(self, language: str = None, gender: str = None) -> list[dict]:
        """返回可用声音列表"""
        ...
```

只需实现这两个方法，即可接入任何 TTS 服务。

---

## 4. EdgeTTS 引擎详解

### 4.1 什么是 EdgeTTS

[edge-tts](https://github.com/rany2/edge-tts) 是一个开源 Python 库，通过 WebSocket 调用微软 Edge 浏览器的在线语音合成服务。

**优势：**
- ✅ **免费** — 无需 API Key，无调用限制
- ✅ **400+ 声音** — 覆盖 100+ 语言和方言
- ✅ **高质量** — 微软 Neural TTS 神经网络语音
- ✅ **低延迟** — WebSocket 流式传输

### 4.2 初始化参数

```python
from flask_mcp.plugins.tts.engines import EdgeTTSEngine

engine = EdgeTTSEngine(
    rate="+0%",      # 语速调整，如 "-20%", "+50%"
    volume="+0%",    # 音量调整
    pitch="+0Hz",    # 音调调整，如 "-10Hz", "+5Hz"
    proxy=None,      # HTTP 代理（如 "http://proxy:8080"）
)
```

> **注意**：当通过工具调用传入 `speed` 参数时（如 `1.5`），引擎会自动将其转换为 edge-tts 的 rate 格式（`"+50%"`），优先于构造函数中的 `rate` 设置。

### 4.3 常用中文声音

| Voice ID | 名称 | 性别 | 特点 |
|----------|------|------|------|
| `zh-CN-XiaoxiaoNeural` | 晓晓 | 女 | 温暖、全能、活泼 |
| `zh-CN-YunxiNeural` | 云希 | 男 | 明亮、活泼、开朗 |
| `zh-CN-YunjianNeural` | 云健 | 男 | 沉稳、随性、有吸引力 |
| `zh-CN-XiaoyiNeural` | 晓伊 | 女 | 明亮、感性、有吸引力 |
| `zh-CN-YunyangNeural` | 云扬 | 男 | 专业播音风格 |
| `zh-CN-XiaochenNeural` | 晓辰 | 女 | 亲切、随性、活泼 |
| `zh-CN-XiaohanNeural` | 晓涵 | 女 | 温柔、温暖、感性 |
| `zh-CN-XiaomoNeural` | 晓墨 | 女 | 低沉、随性、沉稳 |
| `zh-CN-XiaoruiNeural` | 晓睿 | 女 | 自信、感性、沙哑 |
| `zh-CN-XiaoshuangNeural` | 晓双 | 女 | 清脆、开朗、明亮 |

完整声音列表可通过 `tts_list_voices` 工具获取，或运行：

```bash
python -m edge_tts --list-voices | findstr "zh-CN"
```

### 4.4 多语言支持

| 语言 | 语言代码 | 声音数量 |
|------|----------|----------|
| 中文普通话 | `zh-CN` | 36+ |
| 中文粤语 | `zh-HK` | 4+ |
| 中文台湾 | `zh-TW` | 4+ |
| 英语(美国) | `en-US` | 30+ |
| 英语(英国) | `en-GB` | 10+ |
| 日语 | `ja-JP` | 6+ |
| 韩语 | `ko-KR` | 4+ |
| 更多… | — | 400+ |

---

## 5. 前端操作界面

启动应用后，访问 **http://localhost:5000/** 即可打开语音合成界面。

### 5.1 功能说明

| 功能 | 说明 |
|------|------|
| 🌐 **语言选择** | 切换中文/英文/日文/韩文等 |
| 🔍 **性别过滤** | 筛选男声或女声 |
| 🎤 **声音选择** | 从引擎支持的声音中选择 |
| ✏️ **文本输入** | 输入要合成的文本（最长 5000 字） |
| ⚡ **语速调节** | 0.5x ~ 2.0x 滑块调节 |
| ▶️ **合成播放** | 点击按钮合成，完成后自动播放 |
| 📋 **合成历史** | 右侧面板记录历史，点击可回放 |

### 5.2 工作流程

```
用户输入文本 → 选择声音和语速 → 点击"开始合成"
      ↓
前端调用 POST /mcp（MCP 协议）
      ↓
MCP Server → TTS Plugin → TTSService → EdgeTTSEngine
      ↓
edge-tts 通过 WebSocket 连接微软服务生成音频
      ↓
MP3 文件保存到 static/audio/ 目录
      ↓
前端通过 /audio/<filename> 获取并播放
```

---

## 6. MCP 工具列表

TTS 插件注册后，自动暴露以下 MCP 工具：

### 6.1 工具（Tools）— 9 个

| 工具名 | 说明 | 关键参数 |
|--------|------|----------|
| `tts_generate_audio` | 文本转语音 | `text`, `voice_id`, `speed` |
| `tts_list_voices` | 列出可用声音 | `language`, `gender` |
| `tts_book_synthesis` | 角色配音合成 | `book_id`, `text`, `role_id` |
| `tts_configure_book` | 配置书籍角色 | `book_id`, `roles_json` |
| `tts_get_book_roles` | 获取角色配置 | `book_id` |
| `tts_create_timeline` | 创建音频时间轴 | `book_id`, `text_content`, `audio_url` |
| `tts_audio_to_text_pos` | 音频位置→文字 | `book_id`, `audio_url`, `position_seconds` |
| `tts_text_to_audio_pos` | 文字位置→音频 | `book_id`, `text_content`, `text_position` |
| `tts_delete_audio` | 删除音频文件 | `audio_id` |

### 6.2 资源（Resources）— 3 个

| URI | 说明 |
|-----|------|
| `tts://voices/{language}` | 指定语言的声音列表 |
| `tts://book/{book_id}` | 书籍角色配置 |
| `tts://timeline/{book_id}` | 音频时间轴数据 |

### 6.3 提示词（Prompts）— 2 个

| 提示词名 | 说明 |
|----------|------|
| `tts_audiobook_script` | 让 LLM 生成配音脚本（标注角色/情感） |
| `tts_voice_selection` | 让 LLM 根据角色描述推荐声音 |

---

## 7. API 调用示例

所有工具都通过 MCP 协议（JSON-RPC 2.0）调用。

### 7.1 文本转语音

```json
// 请求
POST /mcp
{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
        "name": "tts_generate_audio",
        "arguments": {
            "text": "你好，我是 FlaskMCP 语音合成助手。",
            "voice_id": "zh-CN-XiaoxiaoNeural",
            "speed": 1.0
        }
    },
    "id": "1"
}

// 响应
{
    "jsonrpc": "2.0",
    "result": {
        "content": [{
            "type": "text",
            "text": "{\"url\": \"static/audio/anonymous_xxx.mp3\", \"name\": \"anonymous_xxx.mp3\", \"size\": \"61.3KB\", \"duration\": \"00:09\", \"id\": \"anonymous_xxx.mp3\"}"
        }],
        "isError": false
    },
    "id": "1"
}
```

### 7.2 列出可用声音

```json
POST /mcp
{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
        "name": "tts_list_voices",
        "arguments": {
            "language": "zh-CN",
            "gender": "female"
        }
    },
    "id": "2"
}
```

### 7.3 Python 直接调用

```python
import asyncio
from flask_mcp.plugins.tts.engines import EdgeTTSEngine

async def main():
    engine = EdgeTTSEngine()

    # 列出声音
    voices = await engine.list_voices(language="zh-CN", gender="female")
    for v in voices[:5]:
        print(f"{v['id']}  {v['name']}  {v['gender']}")

    # 合成语音
    await engine.synthesize(
        text="你好世界！这是一段测试语音。",
        voice_id="zh-CN-XiaoxiaoNeural",
        speed=1.0,
        output_path="output.mp3",
    )
    print("已保存 output.mp3")

asyncio.run(main())
```

### 7.4 MCP 客户端（Claude Desktop / Cursor）

在 Claude Desktop 或 Cursor 的 MCP 配置中添加：

```json
{
    "mcpServers": {
        "flask-tts": {
            "url": "http://localhost:5000/mcp/sse"
        }
    }
}
```

连接后，AI 助手可直接调用 `tts_generate_audio` 等工具。

---

## 8. 自定义引擎开发

### 8.1 实现自己的引擎

只需继承 `TTSEngine` 并实现两个异步方法：

```python
from flask_mcp.plugins.tts import TTSEngine

class MyCloudTTSEngine(TTSEngine):
    def __init__(self, api_key: str):
        self.api_key = api_key

    async def synthesize(self, text, voice_id, speed, output_path):
        """调用你的 TTS SDK 生成音频"""
        import your_tts_sdk
        audio_bytes = your_tts_sdk.synthesize(
            text=text,
            voice=voice_id,
            speed=speed,
            api_key=self.api_key,
        )
        with open(output_path, "wb") as f:
            f.write(audio_bytes)

    async def list_voices(self, language=None, gender=None):
        """返回可用声音列表"""
        return [
            {"id": "voice-001", "name": "女声甜美", "gender": "female", "language": "zh-CN"},
            {"id": "voice-002", "name": "男声磁性", "gender": "male", "language": "zh-CN"},
        ]
```

### 8.2 注册使用

```python
app = FlaskMCPApp("MyApp")
engine = MyCloudTTSEngine(api_key="your-key")
app.plugin_manager.register(TTSPlugin(
    config=TTSConfig(default_voice="voice-001"),
    engine=engine,
))
```

### 8.3 可对接的 TTS 服务

| 服务 | SDK | 说明 |
|------|-----|------|
| 阿里通义语音合成 | `dashscope` | 支持多种音色，付费 |
| 腾讯云语音合成 | `tencentcloud-sdk` | 长文本合成，付费 |
| 百度语音合成 | `baidu-aip` | 短文本免费额度 |
| CosyVoice | 开源模型 | 本地部署，零成本 |
| GPT-SoVITS | 开源模型 | 声音克隆，本地部署 |
| VITS | 开源模型 | 高质量，本地部署 |

### 8.4 阿里通义语音合成示例

```python
class TongyiTTSEngine(TTSEngine):
    def __init__(self, api_key: str):
        import dashscope
        dashscope.api_key = api_key

    async def synthesize(self, text, voice_id, speed, output_path):
        import dashscope
        result = dashscope.audio.tts.SpeechSynthesizer.call(
            model=voice_id,
            text=text,
            sample_rate=48000,
        )
        with open(output_path, "wb") as f:
            f.write(result.get_audio_data())

    async def list_voices(self, language=None, gender=None):
        return [
            {"id": "sambert-zhichu-v1", "name": "知楚", "gender": "male", "language": "zh-CN"},
            {"id": "sambert-zhiwei-v1", "name": "知薇", "gender": "female", "language": "zh-CN"},
        ]
```

---

## 9. 进阶功能

### 9.1 角色配音

为书籍/剧本中不同角色分配不同声音：

```json
POST /mcp
{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
        "name": "tts_configure_book",
        "arguments": {
            "book_id": "novel-001",
            "version": "VIP",
            "roles_json": "[{\"role_id\": \"narrator\", \"role_name\": \"旁白\", \"role_type\": 2, \"vip_voice_actor\": {\"voice_actor_id\": \"zh-CN-XiaoxiaoNeural\", \"voice_actor_name\": \"晓晓\", \"gender\": 0}}, {\"role_id\": \"hero\", \"role_name\": \"男主角\", \"role_type\": 0, \"vip_voice_actor\": {\"voice_actor_id\": \"zh-CN-YunxiNeural\", \"voice_actor_name\": \"云希\", \"gender\": 1}}]"
        }
    },
    "id": "3"
}
```

然后按角色合成：

```json
POST /mcp
{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
        "name": "tts_book_synthesis",
        "arguments": {
            "book_id": "novel-001",
            "text": "他转身看向远方，轻声说道：我会回来的。",
            "role_id": "hero"
        }
    },
    "id": "4"
}
```

### 9.2 音频时间轴

创建音频与文字的逐句对齐关系：

```json
POST /mcp
{
    "jsonrpc": "2.0",
    "method": "tools/call",
    "params": {
        "name": "tts_create_timeline",
        "arguments": {
            "book_id": "novel-001",
            "text_content": "第一句话。第二句话。第三句话。",
            "audio_url": "/audio/chapter1.mp3"
        }
    },
    "id": "5"
}
```

### 9.3 OSS 云存储

将生成的音频自动上传到阿里云 OSS：

```python
from flask_mcp.plugins.tts.config import TTSConfig, OSSConfig

config = TTSConfig(
    default_voice="zh-CN-XiaoxiaoNeural",
    oss=OSSConfig(
        enabled=True,
        access_key_id="your-access-key",
        access_key_secret="your-secret",
        endpoint="oss-cn-hangzhou.aliyuncs.com",
        bucket_name="my-audio-bucket",
    ),
)
```

### 9.4 配置参数说明

```python
TTSConfig(
    audio_dir="static/audio",     # 音频文件保存目录
    default_voice="default",      # 默认声音 ID
    default_speed=1.0,            # 默认语速
    max_text_length=100_000,      # 最大文本长度
    chars_per_second=3.5,         # 时间轴估算：每秒字符数
    segment_gap_seconds=0.2,      # 时间轴句间停顿
)
```

---

## 10. 常见问题

### Q: EdgeTTS 需要 API Key 吗？

**不需要。** EdgeTTS 使用微软 Edge 浏览器的公开 TTS 接口，完全免费，无需注册或申请 Key。

### Q: EdgeTTS 有调用限制吗？

官方没有公布明确的速率限制，但不建议用于大规模商业场景。如需商用，建议使用阿里云/腾讯云等付费 TTS 服务。

### Q: 如何在没有网络的环境使用？

EdgeTTS 需要联网。离线场景可以使用本地部署的开源 TTS 模型（CosyVoice、GPT-SoVITS、VITS 等），实现 `TTSEngine` 接口即可接入。

### Q: 如何添加新声音？

声音由 TTS 引擎提供。EdgeTTS 的声音列表由微软维护，无法自行添加。如需自定义声音，可以使用支持声音克隆的引擎（如 GPT-SoVITS）。

### Q: 生成的音频格式是什么？

EdgeTTS 默认输出 **MP3** 格式（24kHz, 48kbps, mono）。其他引擎可以输出任意格式。

### Q: MCP 客户端如何连接？

在 Claude Desktop、Cursor 等 MCP 客户端配置文件中添加服务器地址即可：

```json
{
    "mcpServers": {
        "tts-service": {
            "url": "http://your-server:5000/mcp/sse"
        }
    }
}
```

### Q: 如何同时使用多个 TTS 引擎？

目前每个 `TTSPlugin` 实例绑定一个引擎。如需多引擎，可以：
1. 注册多个 `TTSPlugin` 实例（使用不同的工具名前缀）
2. 或实现一个路由引擎，内部根据 `voice_id` 分发到不同引擎

---

## 附录：完整示例代码

```python
"""完整 TTS 服务示例"""

import os
from flask import render_template, send_from_directory
from flask_mcp import FlaskMCPApp, MCPConfig
from flask_mcp.core.config import LLMConfig, AgentConfig
from flask_mcp.plugins.tts import TTSPlugin, TTSConfig
from flask_mcp.plugins.tts.engines import EdgeTTSEngine

# 配置
tts_config = TTSConfig(
    audio_dir="static/audio",
    default_voice="zh-CN-XiaoxiaoNeural",
)
app_config = MCPConfig(
    agent=AgentConfig(
        enabled=True,
        system_prompt="你是语音合成助手，可以调用 TTS 工具生成语音。",
    ),
)

# 创建应用
app = FlaskMCPApp("TTS-Service", config=app_config)
engine = EdgeTTSEngine()
app.plugin_manager.register(TTSPlugin(config=tts_config, engine=engine))

# 前端路由
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
app.flask_app.template_folder = os.path.join(SCRIPT_DIR, "templates")

@app.flask_app.route("/")
def index():
    return render_template("tts.html")

@app.flask_app.route("/audio/<path:filename>")
def serve_audio(filename):
    return send_from_directory(os.path.abspath(tts_config.audio_dir), filename)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
```

---

*FlaskMCP TTS Guide v1.0 — 更新于 2026-03*

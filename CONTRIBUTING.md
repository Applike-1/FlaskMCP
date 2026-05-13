# Contributing to FlaskMCP

感谢你对 FlaskMCP 的关注！欢迎任何形式的贡献。

## 开发环境

```bash
git clone https://github.com/flask-mcp/flask-mcp-framework.git
cd flask-mcp-framework
pip install -e ".[dev,all]"
```

## 项目结构

```
flask_mcp/plugins/
├── base.py              # PluginBase 抽象基类
├── tts/                 # 语音合成 — TTSEngine 接口
├── llm/                 # 大语言模型 — LLMEngine 接口
├── video/               # 视频生成 — VideoEngine 接口
├── dify/                # Dify 工作流
├── digital_human/       # 数字人
└── api_hub/             # 接口平台
```

## 核心设计原则

### 1. 三层解耦

每种能力遵循：**Abstract Engine → Engine Registry → Plugin**

```python
# Layer 1: 抽象引擎
class LLMEngine(ABC):
    async def chat(self, messages, ...) -> dict: ...

# Layer 2: 引擎注册表
registry = LLMEngineRegistry()
registry.register("deepseek", DeepSeekEngine(...))

# Layer 3: 插件
app.plugin_manager.register(LLMPlugin(engine_registry=registry))
```

### 2. 插件零耦合

- 插件之间 **不能** 互相 import
- 插件通过 MCP 工具名调用其他能力（经由 API Hub）
- 每个插件可以独立启用/禁用

### 3. 环境变量驱动

- API Key 和 URL 通过环境变量配置
- 未设置的能力优雅跳过，不报错

## 贡献指南

### 添加新引擎

最常见的贡献是为现有插件添加新引擎：

1. 在 `engines.py` 中实现抽象接口
2. 在 `__init__.py` 中导出
3. 在 `main.py` 的 `build_xxx_registry()` 中添加环境变量检测
4. 在 `.env.example` 中添加对应变量
5. 添加测试

```python
# flask_mcp/plugins/llm/engines.py

class MyNewEngine(LLMEngine):
    def __init__(self, api_key: str, base_url: str = "https://api.example.com"):
        self.api_key = api_key
        self.base_url = base_url

    async def chat(self, messages, model="", temperature=0.7, max_tokens=4096):
        # 实现 API 调用
        ...

    async def list_models(self):
        return [{"id": "model-1", "name": "Model 1", "description": "..."}]
```

### 添加新插件

1. 在 `flask_mcp/plugins/` 下创建新目录
2. 实现 `config.py`、`engines.py`（如果有）、`plugin.py`、`__init__.py`
3. 继承 `PluginBase`，实现 `setup()` 和 `teardown()`
4. 在 `main.py` 中注册（API Hub 之前）
5. 可选：在 `dashboard.html` 中添加管理 Tab

### 代码规范

```bash
# 格式化
black flask_mcp/ --line-length 100

# Lint
ruff check flask_mcp/

# 测试
pytest
```

### 提交规范

```
feat: 添加 Qwen 引擎支持
fix: 修复 TTS 超时问题
docs: 更新 README 引擎列表
refactor: 抽象 VideoEngine 接口
```

## 测试

```bash
# 全部测试
pytest

# 单个插件
pytest tests/test_llm.py

# 带覆盖率
pytest --cov=flask_mcp
```

## 许可

贡献的代码将以 [MIT License](LICENSE) 发布。

"""
FlaskMCP Plugin System.

Provides a base class for plugins and a manager to load/unload them.
Plugins can register tools, resources, and prompts dynamically.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

from loguru import logger

if TYPE_CHECKING:
    from flask_mcp.core.app import FlaskMCPApp


class PluginBase(ABC):
    """
    Base class for FlaskMCP plugins.

    Subclass this and implement `setup()` to register tools, resources,
    and prompts on the application.

    Example:
        class MyPlugin(PluginBase):
            name = "my_plugin"
            description = "A sample plugin"

            def setup(self, app):
                @app.tool()
                def my_tool(x: int) -> int:
                    '''Double a number'''
                    return x * 2
    """

    name: str = "unnamed_plugin"
    description: str = ""
    version: str = "0.1.0"
    author: str = ""

    @abstractmethod
    def setup(self, app: "FlaskMCPApp"):
        """
        Called when the plugin is loaded.
        Register tools, resources, prompts here.
        """
        ...

    def teardown(self, app: "FlaskMCPApp"):
        """Called when the plugin is unloaded. Override for cleanup."""
        pass

    def get_info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "version": self.version,
            "author": self.author,
        }


class PluginManager:
    """
    Discovers, loads, and manages plugins.

    Plugins can be:
    - Python modules in configured plugin directories
    - Installed packages with entry points
    """

    def __init__(self, app: "FlaskMCPApp"):
        self.app = app
        self._plugins: dict[str, PluginBase] = {}

    def load_all(self):
        """Load all plugins from configured directories."""
        for plugin_dir in self.app.config.plugins.plugin_dirs:
            self._load_from_directory(plugin_dir)
        logger.info(f"Loaded {len(self._plugins)} plugins")

    def _load_from_directory(self, directory: str):
        """Load plugins from a directory."""
        plugin_path = Path(directory)
        if not plugin_path.exists():
            logger.debug(f"Plugin directory not found: {directory}")
            return

        for item in plugin_path.iterdir():
            if item.is_file() and item.suffix == ".py" and not item.name.startswith("_"):
                self._load_plugin_file(item)
            elif item.is_dir() and (item / "__init__.py").exists():
                self._load_plugin_file(item / "__init__.py")

    def _load_plugin_file(self, filepath: Path):
        """Load a single plugin file."""
        module_name = f"flaskmcp_plugin_{filepath.stem}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, str(filepath))
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                spec.loader.exec_module(module)

                # Find PluginBase subclasses in the module
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type)
                        and issubclass(attr, PluginBase)
                        and attr is not PluginBase
                    ):
                        self.register(attr())
        except Exception as e:
            logger.error(f"Failed to load plugin from {filepath}: {e}")

    def register(self, plugin: PluginBase):
        """Register and set up a plugin."""
        if plugin.name in self._plugins:
            logger.warning(f"Plugin '{plugin.name}' already registered, skipping")
            return

        try:
            plugin.setup(self.app)
            self._plugins[plugin.name] = plugin
            logger.info(f"Plugin loaded: {plugin.name} v{plugin.version}")
        except Exception as e:
            logger.error(f"Failed to setup plugin '{plugin.name}': {e}")

    def unregister(self, name: str):
        """Unregister and tear down a plugin."""
        plugin = self._plugins.pop(name, None)
        if plugin:
            try:
                plugin.teardown(self.app)
                logger.info(f"Plugin unloaded: {name}")
            except Exception as e:
                logger.error(f"Error during plugin teardown '{name}': {e}")

    def get_plugin(self, name: str) -> Optional[PluginBase]:
        return self._plugins.get(name)

    def list_plugins(self) -> list[dict[str, Any]]:
        return [p.get_info() for p in self._plugins.values()]

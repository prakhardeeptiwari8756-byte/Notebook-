"""The common shape every AI engine must follow.

The rest of the app only talks to `AIProvider`, never to Gemini directly.
To add a new engine (ChatGPT, Claude, Ollama...), write a class that inherits
from AIProvider, implement the methods, and register it in app/ai/__init__.py.
"""
from abc import ABC, abstractmethod


class AIProviderError(Exception):
    """Raised when an AI engine can't answer (missing key, network error, ...)."""


class AIProvider(ABC):
    #: Short id used in the AI_PROVIDER setting, e.g. "gemini".
    name: str = "base"

    @property
    @abstractmethod
    def model(self) -> str:
        """The model this engine uses, shown in the UI."""

    @abstractmethod
    def is_configured(self) -> bool:
        """True when the engine has what it needs (e.g. an API key)."""

    @abstractmethod
    def generate_text(self, prompt: str) -> str:
        """Send a text prompt and return the reply as plain text."""

    @abstractmethod
    def read_handwriting(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        """Turn an image of a handwritten page into typed text (used from Day 3)."""

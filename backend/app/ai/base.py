"""The common shape every AI engine must follow.

The rest of the app only talks to `AIProvider`, never to Gemini directly.
To add a new engine (ChatGPT, Claude, Ollama...), write a class that inherits
from AIProvider, implement the methods, and register it in app/ai/__init__.py.

Five abilities are enough for every feature in Notebook:
  generate_text     prompt in, text out          (summaries, answers, explanations)
  generate_json     prompt in, JSON out          (day plan, flashcards)
  read_handwriting  page image in, text out      (handwriting to text)
  describe_image    image + prompt in, text out  ("Explain this" on a circled area)
  embed             texts in, vectors out        ("Ask your notebook" search)
"""
from abc import ABC, abstractmethod


class AIProviderError(Exception):
    """Raised when an AI engine can't answer (missing key, network error, bad JSON...)."""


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
    def generate_json(self, prompt: str):
        """Send a prompt that asks for JSON, and return it parsed (a dict or a list)."""

    @abstractmethod
    def read_handwriting(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        """Turn an image of a handwritten page into typed text."""

    @abstractmethod
    def describe_image(self, image_bytes: bytes, prompt: str, mime_type: str = "image/png") -> str:
        """Answer a prompt about an image (used by "Explain this")."""

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Turn each text into a vector (a list of numbers) that captures its meaning."""

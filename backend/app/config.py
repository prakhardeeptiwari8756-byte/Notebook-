"""Reads settings from the backend/.env file (or real environment variables)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load backend/.env if it exists. Real environment variables (e.g. on Render) win.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


@dataclass
class Settings:
    ai_provider: str = field(default_factory=lambda: os.getenv("AI_PROVIDER", "gemini").strip().lower())
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = field(default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip())
    # Model used to turn notes into vectors for "Ask your notebook".
    gemini_embed_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_EMBED_MODEL", "gemini-embedding-001").strip()
    )
    # How hard Gemini thinks when reading handwriting: low, medium or high. Empty = the model's default.
    handwriting_thinking: str = field(
        default_factory=lambda: os.getenv("HANDWRITING_THINKING", "low").strip().lower()
    )
    # Connect to Gemini over IPv4 only. Avoids minutes of waiting on networks with broken IPv6.
    gemini_ipv4_only: bool = field(
        default_factory=lambda: os.getenv("GEMINI_IPV4_ONLY", "true").strip().lower() != "false"
    )
    # Where note vectors live: "auto" uses ChromaDB if it is installed, else SQLite.
    vector_store: str = field(default_factory=lambda: os.getenv("VECTOR_STORE", "auto").strip().lower())
    chroma_path: str = field(
        default_factory=lambda: os.getenv("CHROMA_PATH", str(Path(__file__).resolve().parent.parent / "chroma"))
    )
    # The SQLite database file. Created automatically the first time the backend starts.
    database_path: str = field(
        default_factory=lambda: os.getenv("DATABASE_PATH", str(Path(__file__).resolve().parent.parent / "notebook.db"))
    )
    frontend_origins: list[str] = field(
        default_factory=lambda: [
            o.strip() for o in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173").split(",") if o.strip()
        ]
    )


settings = Settings()

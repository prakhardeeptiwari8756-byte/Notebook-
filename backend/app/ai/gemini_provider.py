"""Gemini engine, the default. Uses Google's official `google-genai` SDK."""
from .base import AIProvider, AIProviderError

HANDWRITING_PROMPT = (
    "This image is a page from a student's handwritten notebook. "
    "Transcribe the handwriting into plain typed text. Keep the line breaks and "
    "bullet points. Keep arrows as ->. Do not add anything that is not written. "
    "If a word is unclear, write your best guess followed by (?)."
)


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str):
        self._api_key = api_key
        self._model = model
        self._client = None

    @property
    def model(self) -> str:
        return self._model

    def is_configured(self) -> bool:
        return bool(self._api_key) and self._api_key != "paste-your-key-here"

    def _get_client(self):
        if not self.is_configured():
            raise AIProviderError(
                "No Gemini API key found. Add GEMINI_API_KEY to backend/.env and restart the backend."
            )
        if self._client is None:
            from google import genai  # imported lazily so tests don't need it

            self._client = genai.Client(api_key=self._api_key)
        return self._client

    def generate_text(self, prompt: str) -> str:
        client = self._get_client()
        try:
            response = client.models.generate_content(model=self._model, contents=prompt)
        except Exception as exc:  # the SDK raises several error types
            raise AIProviderError(f"Gemini error: {exc}") from exc
        return (response.text or "").strip()

    def read_handwriting(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        from google.genai import types

        client = self._get_client()
        try:
            response = client.models.generate_content(
                model=self._model,
                contents=[types.Part.from_bytes(data=image_bytes, mime_type=mime_type), HANDWRITING_PROMPT],
            )
        except Exception as exc:
            raise AIProviderError(f"Gemini error: {exc}") from exc
        return (response.text or "").strip()

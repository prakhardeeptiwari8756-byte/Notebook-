"""Gemini engine, the default. Uses Google's official `google-genai` SDK."""
import json

from .base import AIProvider, AIProviderError

HANDWRITING_PROMPT = (
    "This image is a page from a student's handwritten notebook. "
    "Transcribe the handwriting into plain typed text. Keep the line breaks and "
    "bullet points. Keep arrows as ->. Write maths in plain text (x^2, sqrt(x)). "
    "Do not add anything that is not written. "
    "If a word is unclear, write your best guess followed by (?). "
    "If the page is empty, reply with nothing."
)


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, embed_model: str):
        self._api_key = api_key
        self._model = model
        self._embed_model = embed_model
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

    def _generate(self, contents, config=None) -> str:
        client = self._get_client()
        try:
            response = client.models.generate_content(model=self._model, contents=contents, config=config)
        except Exception as exc:  # the SDK raises several error types
            raise AIProviderError(f"Gemini error: {exc}") from exc
        return (response.text or "").strip()

    def generate_text(self, prompt: str) -> str:
        return self._generate(prompt)

    def generate_json(self, prompt: str):
        from google.genai import types

        # response_mime_type asks Gemini to reply with JSON only, no extra words.
        text = self._generate(prompt, types.GenerateContentConfig(response_mime_type="application/json"))
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise AIProviderError("Gemini did not return valid JSON. Try again.") from exc

    def read_handwriting(self, image_bytes: bytes, mime_type: str = "image/png") -> str:
        return self.describe_image(image_bytes, HANDWRITING_PROMPT, mime_type)

    def describe_image(self, image_bytes: bytes, prompt: str, mime_type: str = "image/png") -> str:
        from google.genai import types

        return self._generate([types.Part.from_bytes(data=image_bytes, mime_type=mime_type), prompt])

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        client = self._get_client()
        try:
            response = client.models.embed_content(model=self._embed_model, contents=texts)
        except Exception as exc:
            raise AIProviderError(f"Gemini embedding error: {exc}") from exc
        return [list(e.values) for e in response.embeddings]

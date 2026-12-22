"""Gemini engine, the default. Uses Google's official `google-genai` SDK."""
import json
import logging
import time

from .base import AIProvider, AIProviderError

log = logging.getLogger(__name__)

HANDWRITING_PROMPT = (
    "This image is a page from a student's handwritten notebook. "
    "Transcribe the handwriting into plain typed text. Keep the line breaks and "
    "bullet points. Keep arrows as ->. Write maths in plain text (x^2, sqrt(x)). "
    "Do not add anything that is not written. "
    "If a word is unclear, write your best guess followed by (?). "
    "If the page is empty, reply with nothing."
)


# How long to wait for one Gemini reply, and how many times to try in total.
TIMEOUT_SECONDS = 90
ATTEMPTS = 3
# Google's server has several addresses. How long to wait for each one to pick up.
CONNECT_SECONDS = 4
RETRY_WAIT_SECONDS = 2
# Google's "try again later" replies: server error, overloaded, took too long.
TEMPORARY_CODES = {500, 502, 503, 504}


def _is_temporary(exc: Exception) -> bool:
    """True for problems that often go away on a second try. A wrong key, for example, does not."""
    import httpx2  # the library Google's SDK uses to talk to its server

    return isinstance(exc, httpx2.TransportError) or getattr(exc, "code", None) in TEMPORARY_CODES


def _with_retries(call):
    """Run call(). If the connection drops or Gemini is overloaded, wait a moment and try again."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return call()
        except Exception as exc:
            if attempt == ATTEMPTS or not _is_temporary(exc):
                raise
            log.warning("Gemini try %s of %s failed (%s). Trying again.", attempt, ATTEMPTS, exc)
            time.sleep(RETRY_WAIT_SECONDS * attempt)


def _make_transport(ipv4_only: bool):
    """The part that opens connections to Google's server."""
    import httpx2

    class QuickConnect(httpx2.HTTPTransport):
        def handle_request(self, request):
            # Some addresses may not answer on your network. Windows would wait about 21 seconds
            # on each one, so we move on to the next address much sooner.
            request.extensions["timeout"] = {**request.extensions.get("timeout", {}), "connect": CONNECT_SECONDS}
            return super().handle_request(request)

    # Addresses come in a new style (IPv6) and an old style (IPv4). "0.0.0.0" means
    # "only connect from an IPv4 address", which skips IPv6.
    return QuickConnect(local_address="0.0.0.0" if ipv4_only else None)


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, embed_model: str, ipv4_only: bool = True,
                 handwriting_thinking: str = "low"):
        self._api_key = api_key
        self._model = model
        self._embed_model = embed_model
        self._ipv4_only = ipv4_only
        self._handwriting_thinking = handwriting_thinking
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

            self._client = genai.Client(api_key=self._api_key, http_options=self._http_options())
        return self._client

    def _http_options(self):
        """How we connect to Google's server."""
        from google.genai import types

        return types.HttpOptions(
            timeout=TIMEOUT_SECONDS * 1000,  # in milliseconds
            client_args={"transport": _make_transport(self._ipv4_only)},
        )

    def _generate(self, contents, config=None) -> str:
        client = self._get_client()
        try:
            response = _with_retries(
                lambda: client.models.generate_content(model=self._model, contents=contents, config=config)
            )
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
        from google.genai import types

        # Copying out words needs little reasoning, so we ask Gemini to think less and answer sooner.
        config = None
        if self._handwriting_thinking:
            thinking = types.ThinkingConfig(thinking_level=self._handwriting_thinking)
            config = types.GenerateContentConfig(thinking_config=thinking)
        return self._ask_about_image(image_bytes, HANDWRITING_PROMPT, mime_type, config)

    def describe_image(self, image_bytes: bytes, prompt: str, mime_type: str = "image/png") -> str:
        return self._ask_about_image(image_bytes, prompt, mime_type)

    def _ask_about_image(self, image_bytes: bytes, prompt: str, mime_type: str, config=None) -> str:
        from google.genai import types

        return self._generate([types.Part.from_bytes(data=image_bytes, mime_type=mime_type), prompt], config)

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        client = self._get_client()
        try:
            response = _with_retries(lambda: client.models.embed_content(model=self._embed_model, contents=texts))
        except Exception as exc:
            raise AIProviderError(f"Gemini embedding error: {exc}") from exc
        return [list(e.values) for e in response.embeddings]

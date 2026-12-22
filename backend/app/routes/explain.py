""""Explain this" (V3): circle a confusing part of a page, get a simple explanation.

  POST /api/explain   form fields: image (PNG of the circled part), page_id (optional), question (optional)

The browser cuts out just the circled area as an image. We also send the page's typed
text (if any) as context, so the AI knows the topic around the circled part.
"""
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from .. import db
from ..ai import AIProvider
from ..deps import provider_dep
from ..services.timing import call_ai

router = APIRouter(prefix="/api")

EXPLAIN_PROMPT = """FEATURE: explain
The image is a part of a student's handwritten notes that they circled because it confuses them.
First write one line: "You wrote: ..." with what the handwriting says.
Then explain it simply, like a friendly tutor, in at most 150 words. Use a small everyday
example if it helps. If it is maths or a formula, show one short worked step.
{question}
{context}"""


@router.post("/explain")
def explain(
    image: UploadFile = File(...),
    page_id: int | None = Form(default=None),
    question: str = Form(default=""),
    provider: AIProvider = Depends(provider_dep),
):
    # A plain "def" (not "async def"): FastAPI runs it in a side thread, so saving and every
    # other request keep working while we wait for the AI.
    image_bytes = image.file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="The image is empty.")
    context = ""
    if page_id:
        with db.connect() as conn:
            page = db.get_page(conn, page_id)
        if page and page["text"]:
            context = f"For context, the whole page says:\n<page>\n{page['text'][:3000]}\n</page>"
    prompt = EXPLAIN_PROMPT.format(
        question=f"The student also asks: {question.strip()}" if question.strip() else "", context=context
    )
    text, ms = call_ai("explain", provider.describe_image, image_bytes, prompt, image.content_type or "image/png")
    return {"explanation": text, "ms": ms}

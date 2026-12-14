# Notebook

A pen-first notebook that reads your handwriting, plans your day, and turns your notes into study material.

Built with **React + tldraw** (the page you write on), **Python FastAPI** (the backend), and the **Gemini API** (the AI). The AI sits behind a small "provider" interface, so ChatGPT, Claude or a local Ollama model can be added later without changing the rest of the app.

## Progress (7 day MVP)

- [x] **Day 1, Setup:** React app with tldraw, FastAPI hello world, Gemini key check
- [x] **Day 2, Canvas:** write with the pen tablet; notebooks and pages saved in SQLite (autosave)
- [ ] Day 3, Handwriting to text with Gemini
- [ ] Day 4, Keyword search across pages
- [ ] Day 5, AI day planner
- [ ] Day 6, Polish, error handling, timing of each AI call
- [ ] Day 7, Deploy (Vercel + Render)

## Folders

```
backend/    FastAPI server (Python)
  app/main.py            the API routes
  app/db.py              the SQLite database: notebooks and pages tables
  app/pages.py           routes to list, create, save, load and delete pages
  app/ai/base.py         the AIProvider interface every AI engine follows
  app/ai/gemini_provider.py   the Gemini engine (default)
  .env.example           copy to .env and add your Gemini key
frontend/   React + tldraw website
  src/components/        TopBar, Sidebar, Canvas, RightPanel, PenCheck
```

## Run it on your computer

You need: [Python 3.11+](https://www.python.org/downloads/), [Node.js 20+](https://nodejs.org/), and a free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

### 1. Backend (terminal 1)

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac / Linux:
source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env      # Mac / Linux: cp .env.example .env
```

Open `backend/.env` and replace `paste-your-key-here` with your Gemini key. Then:

```bash
uvicorn app.main:app --reload
```

Check it at http://localhost:8000/api/health and see all routes at http://localhost:8000/docs.

### 2. Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Press **Test the AI** in the right panel: if Gemini answers, Day 1 is done.

### Tests

```bash
cd backend
pytest
```

## Adding another AI engine later

1. Create `backend/app/ai/openai_provider.py` (or claude / ollama) with a class that inherits from `AIProvider` and fills in `generate_text` and `read_handwriting`.
2. Add it in `_build()` in `backend/app/ai/__init__.py`.
3. Set `AI_PROVIDER=openai` in `backend/.env`.

## Notes

- Pages are saved by the backend in `backend/notebook.db` (a SQLite file, created on first start). Back up that one file to keep your notes. The backend must be running for saving to work.
- Pen tablet: the **Pen check** box in the sidebar shows whether the browser sees your pen as a pen (with pressure). On Windows, if it says "mouse", turn on Windows Ink in your tablet's driver settings.
- tldraw runs free on localhost. To put the site online you need a free [tldraw hobby license key](https://tldraw.dev/get-a-license/hobby); put it in `frontend/.env` as `VITE_TLDRAW_LICENSE_KEY`.
- If Gemini says the model is not found, change `GEMINI_MODEL` in `backend/.env` to a model listed in [Google's model list](https://ai.google.dev/gemini-api/docs/models).

# Notebook

A pen-first notebook that reads your handwriting, plans your day, and turns your notes into study material.

Built with **React + tldraw** (the page you write on), **Python FastAPI** (the backend), **SQLite** (storage), **ChromaDB or SQLite vectors** (search by meaning) and the **Gemini API** (the AI). The AI sits behind a small "provider" interface, so ChatGPT, Claude or a local Ollama model can be added later without changing the rest of the app.

## Features

| Feature | What it does | Where in the code |
|---|---|---|
| Canvas | Write with a pen tablet, mouse or finger. Notebooks and pages, autosaved to SQLite | `frontend/src/components/Canvas.jsx`, `backend/app/routes/pages.py` |
| Handwriting to text | Exports the page as an image, Gemini reads it, typed text shows beside the page. Fix mistakes to measure accuracy | `RightPanel.jsx`, `routes/pages.py` (`/convert`) |
| Keyword search | Search every page's typed text from the top bar; Library lists all pages | `views/LibraryView.jsx`, `routes/search.py` |
| AI day planner | Dump tasks, get a timed plan as JSON, shown as a schedule | `views/PlannerView.jsx`, `routes/planner.py`, `services/planner.py` |
| Ask your notebook | Answers from your own notes with numbered citations that open the page (RAG) | `views/AskView.jsx`, `routes/ask.py`, `services/rag.py` |
| Flashcards | Made from a page; spaced repetition repeats the ones you get wrong | `views/FlashcardsView.jsx`, `routes/flashcards.py`, `services/srs.py` |
| Explain this | Circle a confusing part, select it, press **Explain this** | `Canvas.jsx` (`explainSelection`), `routes/explain.py` |
| Evening review | Tick what you finished; the rest moves to tomorrow; AI summary of the day | `views/ReviewView.jsx`, `routes/review.py` |
| Weekly insight | Time writing per subject and per day, done vs skipped tasks | `views/ReviewView.jsx`, `routes/review.py` |
| Your numbers | AI response times, handwriting accuracy, days used, for your resume | `routes/stats.py`, `services/timing.py` |
| Eval | Scores "Ask your notebook" on 30 test questions | `backend/eval/run_eval.py` |

## Folders

```
backend/
  app/main.py             front door: creates the app and plugs in every router
  app/config.py           settings from backend/.env
  app/db.py               SQLite: every table, plus small helper functions
  app/deps.py             gives routes the AI engine (and lets tests swap it)
  app/ai/                 the AI engines: base.py (interface), gemini_provider.py, mock_provider.py
  app/routes/             one file per feature: the URLs the frontend calls
  app/services/           the logic behind them: rag, planner, spaced repetition, timing, text tools
  eval/                   30-question eval for "Ask your notebook"
  tests/                  pytest tests (run offline with the mock AI)
frontend/
  src/App.jsx             the "brain": which screen, notebook and page are open
  src/api.js              every call to the backend, one function per route
  src/components/         TopBar, Sidebar, Canvas, RightPanel, PenCheck, Icons
  src/views/              the full screens: Library, Planner, Ask, Flashcards, Review
render.yaml               how Render runs the backend
frontend/vercel.json      how Vercel builds the frontend
```

## Run it on your computer

You need: [Python 3.11+](https://www.python.org/downloads/), [Node.js 20+](https://nodejs.org/), and a free Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey). No key yet? Set `AI_PROVIDER=mock` in `backend/.env` to click through every screen with a pretend AI.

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

Optional: `pip install -r requirements-rag.txt` adds ChromaDB for "Ask your notebook". Without it, vectors are kept in SQLite and everything works the same. (ChromaDB needs onnxruntime, which may not support the newest Python yet; if the install fails, skip it.)

### 2. Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

### Tests and eval

```bash
cd backend
pytest                                   # 20 tests, offline, never touch your notes
python -m eval.run_eval                  # 30 questions with your real AI
python -m eval.run_eval --provider mock  # check the eval script itself, offline
python -m eval.run_eval --judge          # also let the AI grade each answer 1 to 5
```

On the free Gemini tier, add `--delay 4` to stay under the rate limit.

## Deploy (Day 7)

**Backend on Render:** on render.com choose New, then Blueprint, and pick this repo. Render reads `render.yaml`. In the dashboard set `GEMINI_API_KEY` and `FRONTEND_ORIGINS` (your Vercel URL). Note: the free plan's disk is wiped when the service restarts, so the SQLite file there is for demos; keep your real notes on your computer or add a Render disk.

**Frontend on Vercel:** import the repo on vercel.com, set the Root Directory to `frontend`, and add two environment variables: `VITE_API_URL` (your Render URL) and `VITE_TLDRAW_LICENSE_KEY` (free [tldraw hobby key](https://tldraw.dev/get-a-license/hobby)).

## Adding another AI engine

1. Create `backend/app/ai/openai_provider.py` (or claude / ollama) with a class that inherits from `AIProvider` and fills in its five methods (copy `gemini_provider.py`).
2. Add it in `_build()` in `backend/app/ai/__init__.py`.
3. Set `AI_PROVIDER=openai` in `backend/.env`.

## Notes

- Your notes live in `backend/notebook.db` (one SQLite file). Back up that file to keep them.
- Pen tablet: the **Pen check** box in the sidebar shows whether the browser sees your pen as a pen (with pressure). On Windows, if it says "mouse", turn on Windows Ink in your tablet's driver settings.
- If Gemini says a model is not found, change `GEMINI_MODEL` or `GEMINI_EMBED_MODEL` in `backend/.env` to a model listed in [Google's model list](https://ai.google.dev/gemini-api/docs/models).
- After changing `GEMINI_EMBED_MODEL`, press **Rebuild index** on the Ask screen.

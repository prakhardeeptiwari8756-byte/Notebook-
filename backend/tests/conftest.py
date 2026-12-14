import os
import tempfile

# These run before `app` is imported, which is why they live in conftest.py.
# A throwaway database, so tests never touch your real notes:
os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
# The offline mock AI, so tests never call the internet or need a key:
os.environ["AI_PROVIDER"] = "mock"
# Keep "Ask" vectors in SQLite during tests, even if ChromaDB is installed:
os.environ["VECTOR_STORE"] = "sqlite"

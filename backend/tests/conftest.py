import os
import tempfile

# Use a throwaway database for tests, so they never touch your real notes.
# This must run before `app` is imported, which is why it lives in conftest.py.
os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")

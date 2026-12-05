import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.setdefault("ARTH_UPLOAD_DIR", _tmp)
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("ARTH_DEMO_MODE", "true")
os.environ.pop("ANTHROPIC_API_KEY", None)

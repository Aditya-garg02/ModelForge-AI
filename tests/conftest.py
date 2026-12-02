import os
from pathlib import Path
from tempfile import mkdtemp

os.environ["MF_DATABASE_URL"] = f"sqlite:///{Path(mkdtemp(prefix='modelforge-test-')).as_posix()}/test.db"
os.environ["MF_SEED_DEMO"] = "false"
os.environ["MF_MLFLOW_URI"] = ""

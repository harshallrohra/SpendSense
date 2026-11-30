"""Train a model once before the API tests if none exists yet (fresh clone / CI)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pytest_sessionstart(session):
    if not (ROOT / "models" / "categorizer.joblib").exists():
        import subprocess, sys
        subprocess.run([sys.executable, "data/generate.py"], cwd=ROOT, check=True)
        subprocess.run([sys.executable, "-m", "spendsense.ml.train"], cwd=ROOT, check=True)

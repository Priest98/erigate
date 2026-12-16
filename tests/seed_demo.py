"""Moved to demo/seed_demo.py. Kept so an older start command still works."""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent.parent / "demo" / "seed_demo.py"), run_name="__main__")

"""Compatibility entry point for the DML pipeline."""

from pathlib import Path
import sys


SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from soco_pv.double_ml import pipeline


if __name__ == "__main__":
    pipeline.main()
else:
    sys.modules[__name__] = pipeline

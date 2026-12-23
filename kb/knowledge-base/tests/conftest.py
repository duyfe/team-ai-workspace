"""Make scripts/ importable (build_index.py and the kb_graph package)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

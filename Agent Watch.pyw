from pathlib import Path
import runpy, sys
base = Path(__file__).resolve().parent
sys.path.insert(0, str(base))
runpy.run_path(str(base / "watch.py"), run_name="__main__")

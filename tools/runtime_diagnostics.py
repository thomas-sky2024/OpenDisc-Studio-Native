"""Read-only environment audit. Run from the source directory."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.studio_runtime import runtime_report
print(runtime_report())
try:
    import PySide6
    from PySide6.QtCore import qVersion
    print('PySide6:',PySide6.__version__,'Qt:',qVersion())
except ImportError:
    print('PySide6: MISSING')

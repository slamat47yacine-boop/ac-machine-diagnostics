"""Direct VS Code launcher. Run after installing the Python dependencies."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent/"src"))
from acdiag.main import main

if __name__=="__main__":
    main()

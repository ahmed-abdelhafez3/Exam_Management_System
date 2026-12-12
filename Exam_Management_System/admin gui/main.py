import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ADMIN = os.path.join(HERE, "admin")
ROOT = os.path.dirname(HERE)
DATABASE = os.path.join(ROOT, "database")

for p in (HERE, ADMIN, ROOT, os.path.join(ROOT, "database")):
    if os.path.isdir(p) and p not in sys.path:
        sys.path.insert(0, p)

try:
    import customtkinter  
except ImportError:
    for candidate in (
        "/home/zombie/.local/lib/python3.14/site-packages",
        "/home/zombie/.venvs/main/lib/python3.14/site-packages",
    ):
        if os.path.isdir(candidate) and candidate not in sys.path:
            sys.path.insert(0, candidate)
            try:
                import customtkinter  
                break
            except ImportError:
                pass

import importlib.util
spec = importlib.util.spec_from_file_location("admin_main", os.path.join(ADMIN, "main.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
mod.main()

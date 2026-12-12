import os
import sys

# Fall back to the user's venv if pytest/customtkinter are not installed system-wide.
for candidate in (
    "/home/zombie/.venvs/main/lib/python3.14/site-packages",
    "/mnt/storage/home/zombie/.venvs/main/lib/python3.14/site-packages",
):
    if os.path.isdir(candidate) and candidate not in sys.path:
        sys.path.insert(0, candidate)

# Make the admin package root importable.
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

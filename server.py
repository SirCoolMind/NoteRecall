"""NoteRecall entry point.

Run:  .venv\\Scripts\\python.exe server.py   then open http://localhost:8756
"""

from noterecall.server import app, main  # noqa: F401

if __name__ == "__main__":
    main()

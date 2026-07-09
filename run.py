"""
Resume Builder — single entrypoint.

Usage:
    python run.py          # starts on 0.0.0.0:8000 with hot-reload
    uv run python run.py   # same, via uv
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "app.backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )

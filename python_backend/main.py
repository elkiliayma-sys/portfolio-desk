"""Alternative entry point: `python -m python_backend.main` (same as `uvicorn python_backend.api:app`)."""
from python_backend.api import app  # noqa: F401  (re-exported for `uvicorn python_backend.main:app`)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("python_backend.api:app", host="0.0.0.0", port=8000, reload=False)

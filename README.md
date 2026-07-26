# LinkRot 🔗

Find dead links in seconds. Paste URLs, check HTTP status, clean up.

## Run

```bash
uv sync
PYTHONPATH=src uv run uvicorn linkrot.main:app --reload
```

Open http://localhost:8000 — paste URLs, hit **Check Links**.

"""Launch the gateway.

    python run.py
    # or, equivalently:
    uvicorn gateway.app:app --host 127.0.0.1 --port 8000 --reload
"""
import os

import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "gateway.app:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        reload=bool(os.environ.get("RELOAD")),
    )

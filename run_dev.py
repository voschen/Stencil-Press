"""Run the Stencil Press API server with uvicorn.

Usage:
    python run.py
"""

import os

import uvicorn
from dotenv import load_dotenv


load_dotenv()

if __name__ == "__main__":
    uvicorn.run(
        "stencil_press.api.app:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        log_level=os.getenv("STENCIL_PRESS_LOG_LEVEL", "info").lower(),
    )

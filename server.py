"""
FastAPI backend for LinkedIn Post Generator + Settings Manager
Run:
    uvicorn server:app --reload --port 8000
"""

import sys
import io
import os
import json
import asyncio
import queue
import threading
from pathlib import Path

from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv, set_key

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
SRC_DIR    = BASE_DIR / "src"
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"
ENV_FILE   = BASE_DIR / ".env"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(SRC_DIR))

load_dotenv(dotenv_path=ENV_FILE)

# ── App ────────────────────────────────────────────────────────────────────────
app = FastAPI(title="LinkedIn Post Generator")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Models ─────────────────────────────────────────────────────────────────────
class GenerateRequest(BaseModel):
    product_name:  str  = "SmartHMS"
    selected_file: str  = ""
    post_length:   str  = "450"
    tone:          str  = "professional"
    emojis:        str  = "🚀 ✅ 💡 🏥 📊"
    auto_post:     bool = False


class PublishRequest(BaseModel):
    post_content: str = ""


# ── Settings Model ─────────────────────────────────────────────────────────────
class SettingsRequest(BaseModel):

    provider: str = "groq"
    model: str = "groq/llama-3.3-70b-versatile"

    GROQ_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    SERPER_API_KEY: str = ""
    STABILITY_API_KEY: str = ""

    LINKEDIN_CLIENT_ID: str = ""
    LINKEDIN_CLIENT_SECRET: str = ""
    LINKEDIN_ORGANIZATION_ID: str = ""
    LINKEDIN_ACCESS_TOKEN: str = ""


# ── SSE helper ─────────────────────────────────────────────────────────────────
def sse(event: str, data: str) -> str:
    data = str(data).replace("\n", "\\n")
    return f"event: {event}\ndata: {data}\n\n"


# ── Crew runner ────────────────────────────────────────────────────────────────
def run_crew(req: GenerateRequest, q: queue.Queue):
    original_stdout = sys.stdout
    original_stderr = sys.stderr

    class StreamCapture(io.TextIOBase):
        def write(self, text):
            text = str(text).strip()
            if text:
                q.put(sse("log", text))
            return len(text)

        def flush(self):
            pass

    sys.stdout = StreamCapture()
    sys.stderr = StreamCapture()

    try:
        q.put(sse("status", "starting"))
        q.put(sse("log", f"▶ Starting LinkedIn generation for: {req.product_name}"))

        if not req.selected_file:
            raise Exception("No file selected.")

        file_path = UPLOAD_DIR / req.selected_file

        if not file_path.exists() or not file_path.is_file():
            raise Exception(f"File not found: {req.selected_file}")

        file_content = file_path.read_text(
            encoding="utf-8",
            errors="ignore"
        )

        q.put(
            sse(
                "log",
                f"✓ Loaded file: {req.selected_file} ({len(file_content)} chars)"
            )
        )

        from linkedin_post.crew import LinkedinPostCrew

        q.put(sse("log", "✓ Crew loaded successfully"))
        q.put(sse("log", "▶ Running agents sequentially"))

        inputs = {
            "product_name": req.product_name,
            "content": file_content,
            "post_length": req.post_length,
            "tone": req.tone,
            "emojis": req.emojis,
            "auto_post": str(req.auto_post).lower(),
        }

        result = LinkedinPostCrew().crew().kickoff(inputs=inputs)

        output_path = OUTPUT_DIR / "linkedin_post.md"

        if output_path.exists():
            post_content = output_path.read_text(
                encoding="utf-8"
            ).strip()
        else:
            post_content = str(
                result.raw if hasattr(result, "raw") else result
            )

        q.put(sse("post", post_content))

        if req.auto_post:
            q.put(
                sse(
                    "published",
                    "LinkedIn post published automatically."
                )
            )

        q.put(sse("log", "✓ Generation completed"))
        q.put(sse("status", "done"))

    except Exception as exc:
        q.put(sse("error", str(exc)))
        q.put(sse("status", "error"))

    finally:
        sys.stdout = original_stdout
        sys.stderr = original_stderr
        q.put(None)


# ── POST /generate ─────────────────────────────────────────────────────────────
@app.post("/generate")
async def generate(req: GenerateRequest):

    q: queue.Queue = queue.Queue()

    threading.Thread(
        target=run_crew,
        args=(req, q),
        daemon=True
    ).start()

    async def event_stream():
        loop = asyncio.get_event_loop()

        while True:
            try:
                item = await loop.run_in_executor(
                    None,
                    q.get,
                    True,
                    0.1
                )
            except queue.Empty:
                continue

            if item is None:
                break

            yield item

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ── Upload ─────────────────────────────────────────────────────────────────────
ALLOWED = {".txt", ".md", ".json", ".log", ".csv"}

@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):

    suffix = Path(file.filename).suffix.lower()

    if suffix not in ALLOWED:
        return {
            "error": f"Type '{suffix}' not allowed."
        }

    dest = UPLOAD_DIR / file.filename

    with open(dest, "wb") as f:
        f.write(await file.read())

    return {
        "filename": file.filename,
        "size": dest.stat().st_size
    }


# ── Files ──────────────────────────────────────────────────────────────────────
@app.get("/files")
async def list_files():

    files = [
        {
            "name": f.name,
            "size": f.stat().st_size
        }
        for f in sorted(UPLOAD_DIR.iterdir())
        if f.is_file() and f.suffix.lower() in ALLOWED
    ]

    return {"files": files}


# ── Publish ────────────────────────────────────────────────────────────────────
@app.post("/publish")
async def publish(req: PublishRequest):

    try:
        from linkedin_post.tools.linkedin_tool import (
            post_to_linkedin
        )

        result = post_to_linkedin(req.post_content)

        return {"result": result}

    except Exception as exc:
        return {"error": str(exc)}


# ── Settings GET ───────────────────────────────────────────────────────────────
@app.get("/settings")
async def get_settings():

    load_dotenv(dotenv_path=ENV_FILE, override=True)

    return {
        "provider": (
            "gemini"
            if "gemini" in os.getenv("MODEL", "").lower()
            else "groq"
        ),

        "model": os.getenv(
            "MODEL",
            "groq/llama-3.3-70b-versatile"
        ),

        "GROQ_API_KEY": os.getenv("GROQ_API_KEY", ""),
        "GEMINI_API_KEY": os.getenv("GEMINI_API_KEY", ""),
        "SERPER_API_KEY": os.getenv("SERPER_API_KEY", ""),
        "STABILITY_API_KEY": os.getenv("STABILITY_API_KEY", ""),

        "LINKEDIN_CLIENT_ID": os.getenv(
            "LINKEDIN_CLIENT_ID",
            ""
        ),

        "LINKEDIN_CLIENT_SECRET": os.getenv(
            "LINKEDIN_CLIENT_SECRET",
            ""
        ),

        "LINKEDIN_ORGANIZATION_ID": os.getenv(
            "LINKEDIN_ORGANIZATION_ID",
            ""
        ),

        "LINKEDIN_ACCESS_TOKEN": os.getenv(
            "LINKEDIN_ACCESS_TOKEN",
            ""
        ),
    }


# ── Settings SAVE ──────────────────────────────────────────────────────────────
@app.post("/settings")
async def save_settings(req: SettingsRequest):

    try:

        settings_map = {

            "MODEL": req.model,

            "GROQ_API_KEY": req.GROQ_API_KEY,
            "GEMINI_API_KEY": req.GEMINI_API_KEY,
            "SERPER_API_KEY": req.SERPER_API_KEY,
            "STABILITY_API_KEY": req.STABILITY_API_KEY,

            "LINKEDIN_CLIENT_ID": req.LINKEDIN_CLIENT_ID,
            "LINKEDIN_CLIENT_SECRET": req.LINKEDIN_CLIENT_SECRET,
            "LINKEDIN_ORGANIZATION_ID": req.LINKEDIN_ORGANIZATION_ID,
            "LINKEDIN_ACCESS_TOKEN": req.LINKEDIN_ACCESS_TOKEN,
        }

        for key, value in settings_map.items():

            set_key(
                dotenv_path=str(ENV_FILE),
                key_to_set=key,
                value_to_set=str(value)
            )

            os.environ[key] = str(value)

        load_dotenv(dotenv_path=ENV_FILE, override=True)

        return {
            "success": True,
            "message": ".env updated successfully"
        }

    except Exception as exc:

        return {
            "success": False,
            "error": str(exc)
        }

# ── Health ─────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    return {"status": "ok"}


# ── UI ─────────────────────────────────────────────────────────────────────────
@app.get("/")
async def root():

    ui = BASE_DIR / "ui.html"

    if ui.exists():
        return FileResponse(ui)

    return {"message": "API running."}


# ── Run ────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "server:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
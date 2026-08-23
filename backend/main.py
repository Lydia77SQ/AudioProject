from datetime import datetime
from pathlib import Path

import aiofiles
from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware

STORAGE_DIR = Path(__file__).resolve().parent / "storage"
STORAGE_DIR.mkdir(exist_ok=True)

app = FastAPI(title="语音约碰面后端")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return "语音约碰面后端已启动"


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/upload")
async def upload_audio(file: UploadFile = File(...)):
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = Path(file.filename or "audio.webm").suffix or ".webm"
    filename = f"audio_{timestamp}{suffix}"
    filepath = STORAGE_DIR / filename

    content = await file.read()
    async with aiofiles.open(filepath, "wb") as out_file:
        await out_file.write(content)

    return {"success": True, "filename": filename}

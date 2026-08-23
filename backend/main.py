from fastapi import FastAPI

app = FastAPI(title="语音约碰面后端")


@app.get("/")
async def root():
    return "语音约碰面后端已启动"


@app.get("/health")
async def health():
    return {"status": "ok"}

from datetime import datetime

import logging

from pathlib import Path



import aiofiles

from fastapi import FastAPI, File, HTTPException, UploadFile

from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel, Field



from services.asr import AsrError, transcribe_audio

from services.extract import ExtractError, extract_meetup_info

from services.amap import AmapError, search_meetup_places

from services.finalize import FinalizeError, finalize_meetup



logging.basicConfig(level=logging.INFO)

logger = logging.getLogger(__name__)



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

    logger.info("[流水线] 步骤1/5 上传音频：开始接收文件 filename=%s", file.filename)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    suffix = Path(file.filename or "audio.webm").suffix or ".webm"

    filename = f"audio_{timestamp}{suffix}"

    filepath = STORAGE_DIR / filename



    content = await file.read()

    if not content:

        logger.error("[流水线] 步骤1/5 上传音频：审核失败，文件为空")

        raise HTTPException(status_code=400, detail="上传的音频文件为空，请重新录音")



    async with aiofiles.open(filepath, "wb") as out_file:

        await out_file.write(content)



    logger.info(

        "[流水线] 步骤1/5 上传音频：审核通过，已保存 %s，大小 %d 字节",

        filename,

        len(content),

    )

    return {"success": True, "filename": filename}





@app.post("/asr")

async def asr_audio(file: UploadFile = File(...)):

    logger.info("[流水线] 步骤2/5 语音识别：开始 filename=%s", file.filename)

    content = await file.read()



    try:

        text = await transcribe_audio(

            content,

            filename=file.filename,

            content_type=file.content_type,

        )

    except AsrError as exc:

        logger.error("[流水线] 步骤2/5 语音识别：审核失败，%s", exc.log_message)

        raise HTTPException(status_code=502, detail=exc.user_message)



    logger.info("[流水线] 步骤2/5 语音识别：审核通过，text=%s", text)

    return {"text": text}





class ExtractRequest(BaseModel):

    text: str = Field(..., min_length=1)





@app.post("/extract")

async def extract_info(body: ExtractRequest):

    logger.info("[流水线] 步骤3/5 信息提取：开始 text=%s", body.text)

    try:

        result = await extract_meetup_info(body.text)

    except ExtractError as exc:

        logger.error("[流水线] 步骤3/5 信息提取：审核失败，%s", exc.log_message)

        raise HTTPException(status_code=502, detail=exc.user_message)



    logger.info(

        "[流水线] 步骤3/5 信息提取：审核通过，address_a=%s，address_b=%s，category=%s",

        result["address_a"],

        result["address_b"],

        result["category"],

    )

    return result





class SearchRequest(BaseModel):

    address_a: str = Field(..., min_length=1)

    address_b: str = Field(..., min_length=1)

    category: str = Field(..., min_length=1)





@app.post("/search")

async def search_places(body: SearchRequest):

    logger.info(

        "[流水线] 步骤4/5 地图搜索：开始 address_a=%s，address_b=%s，category=%s",

        body.address_a,

        body.address_b,

        body.category,

    )

    try:

        result = await search_meetup_places(

            body.address_a,

            body.address_b,

            body.category,

        )

    except AmapError as exc:

        logger.error("[流水线] 步骤4/5 地图搜索：审核失败，%s", exc.log_message)

        raise HTTPException(status_code=502, detail=exc.user_message)



    logger.info(

        "[流水线] 步骤4/5 地图搜索：审核通过，中点 lng=%s lat=%s，找到 %d 个地点",

        result["midpoint"]["lng"],

        result["midpoint"]["lat"],

        len(result["places"]),

    )

    return result





class PlaceItem(BaseModel):

    name: str = Field(..., min_length=1)

    address: str = ""





class Midpoint(BaseModel):

    lng: float

    lat: float





class FinalizeRequest(BaseModel):

    midpoint: Midpoint

    places: list[PlaceItem] = Field(..., min_length=1)

    category: str = ""





@app.post("/finalize")

async def finalize_meetup_endpoint(body: FinalizeRequest):

    logger.info(

        "[流水线] 步骤5/5 收尾播报：开始，地点数=%d，category=%s",

        len(body.places),

        body.category,

    )

    try:

        result = await finalize_meetup(

            body.midpoint.model_dump(),

            [place.model_dump() for place in body.places],

            body.category,

        )

    except FinalizeError as exc:

        logger.error("[流水线] 步骤5/5 收尾播报：审核失败，%s", exc.log_message)

        raise HTTPException(status_code=502, detail=exc.user_message)



    logger.info("[流水线] 步骤5/5 收尾播报：审核通过，reply_text=%s", result["reply_text"])

    return result

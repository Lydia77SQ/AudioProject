import logging

from services.reply import ReplyError, generate_reply_text
from services.tts import TtsError, synthesize_speech

logger = logging.getLogger(__name__)


class FinalizeError(Exception):
    """收尾播报业务错误。"""

    def __init__(self, user_message: str, log_message: str | None = None):
        self.user_message = user_message
        self.log_message = log_message or user_message
        super().__init__(self.log_message)


async def finalize_meetup(
    midpoint: dict,
    places: list[dict],
    category: str = "",
) -> dict:
    logger.info(
        "[流水线] 步骤5/5 生成播报：开始，中点 lng=%s lat=%s，地点数=%d",
        midpoint.get("lng"),
        midpoint.get("lat"),
        len(places),
    )

    try:
        reply_text = await generate_reply_text(midpoint, places, category)
        logger.info("[流水线] 步骤5/5 生成播报：播报语审核通过，text=%s", reply_text)
    except ReplyError as exc:
        logger.error("[流水线] 步骤5/5 生成播报：播报语生成失败，%s", exc.log_message)
        raise FinalizeError(exc.user_message, exc.log_message)

    try:
        audio_base64, audio_format = await synthesize_speech(reply_text)
        logger.info(
            "[流水线] 步骤5/5 生成播报：语音合成审核通过，格式=%s，base64长度=%d",
            audio_format,
            len(audio_base64),
        )
    except TtsError as exc:
        logger.error("[流水线] 步骤5/5 生成播报：语音合成失败，%s", exc.log_message)
        raise FinalizeError(exc.user_message, exc.log_message)

    logger.info("[流水线] 全流程完成：上传→识别→提取→搜索→播报 全部通过")
    return {
        "reply_text": reply_text,
        "audio_base64": audio_base64,
        "audio_format": audio_format,
    }

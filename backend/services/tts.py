import base64
import logging

import httpx

from config import settings

logger = logging.getLogger(__name__)

BAILIAN_TTS_URL = (
    "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
)
TTS_VOICE = "Cherry"


class TtsError(Exception):
    """语音合成业务错误。"""

    def __init__(self, user_message: str, log_message: str | None = None):
        self.user_message = user_message
        self.log_message = log_message or user_message
        super().__init__(self.log_message)


async def synthesize_speech(text: str) -> tuple[str, str]:
    if not settings.BAILIAN_API_KEY:
        raise TtsError(
            "语音播报暂不可用，请稍后再试",
            "语音合成失败：未在 backend/.env 中配置 BAILIAN_API_KEY",
        )

    cleaned = text.strip()
    if not cleaned:
        raise TtsError(
            "没有可播报的内容",
            "语音合成失败：播报文本为空",
        )

    model = settings.TTS_MODEL or "qwen3-tts-flash"
    payload = {
        "model": model,
        "input": {
            "text": cleaned,
            "voice": TTS_VOICE,
            "language_type": "Chinese",
        },
    }
    headers = {
        "Authorization": f"Bearer {settings.BAILIAN_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=60.0) as client:
            response = await client.post(
                BAILIAN_TTS_URL,
                headers=headers,
                json=payload,
            )
    except httpx.TimeoutException:
        raise TtsError(
            "语音播报超时，请稍后重试",
            "语音合成失败：调用百炼 TTS 接口超时",
        )
    except httpx.HTTPError as exc:
        raise TtsError(
            "语音播报服务连接失败，请稍后重试",
            f"语音合成失败：网络请求异常 {exc}",
        )

    try:
        data = response.json()
    except ValueError:
        logger.error(
            "语音合成失败：百炼 TTS 返回非 JSON，HTTP %s",
            response.status_code,
        )
        raise TtsError(
            "语音播报失败，请稍后重试",
            f"语音合成失败：百炼 TTS 返回非 JSON，HTTP {response.status_code}",
        )

    if response.status_code != 200:
        api_message = data.get("message") if isinstance(data, dict) else None
        api_code = data.get("code") if isinstance(data, dict) else None
        logger.error(
            "语音合成失败：百炼 TTS HTTP %s，code=%s，message=%s",
            response.status_code,
            api_code,
            api_message,
        )
        raise TtsError(
            "语音播报失败，请稍后重试",
            f"语音合成失败：百炼 TTS HTTP {response.status_code}，code={api_code}，message={api_message}",
        )

    if isinstance(data, dict) and data.get("code"):
        logger.error(
            "语音合成失败：百炼 TTS 返回错误 code=%s，message=%s",
            data.get("code"),
            data.get("message"),
        )
        raise TtsError(
            "语音播报失败，请稍后重试",
            f"语音合成失败：百炼 TTS code={data.get('code')}，message={data.get('message')}",
        )

    output = data.get("output") if isinstance(data, dict) else None
    audio = output.get("audio") if isinstance(output, dict) else None
    if not isinstance(audio, dict):
        logger.error("语音合成失败：百炼 TTS 响应缺少 audio 字段，data=%s", data)
        raise TtsError(
            "语音播报失败，请稍后重试",
            "语音合成失败：百炼 TTS 响应缺少 audio 字段",
        )

    audio_data = (audio.get("data") or "").strip()
    audio_url = (audio.get("url") or "").strip()

    if audio_data:
        audio_format = "wav"
        if audio_url.endswith(".mp3"):
            audio_format = "mp3"
        return audio_data, audio_format

    if audio_url:
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=60.0) as client:
                audio_response = await client.get(audio_url)
        except httpx.HTTPError as exc:
            logger.error("语音合成失败：下载音频 URL 异常 %s", exc)
            raise TtsError(
                "语音播报失败，请稍后重试",
                f"语音合成失败：下载音频 URL 异常 {exc}",
            )

        if audio_response.status_code != 200:
            logger.error(
                "语音合成失败：下载音频 HTTP %s，url=%s",
                audio_response.status_code,
                audio_url,
            )
            raise TtsError(
                "语音播报失败，请稍后重试",
                f"语音合成失败：下载音频 HTTP {audio_response.status_code}",
            )

        audio_format = "wav"
        if ".mp3" in audio_url:
            audio_format = "mp3"
        encoded = base64.b64encode(audio_response.content).decode("ascii")
        return encoded, audio_format

    logger.error("语音合成失败：百炼 TTS 未返回音频数据，audio=%s", audio)
    raise TtsError(
        "语音播报失败，请稍后重试",
        "语音合成失败：百炼 TTS 未返回音频 data 或 url",
    )

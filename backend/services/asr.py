import base64
import logging
from pathlib import Path

import httpx

from config import settings

logger = logging.getLogger(__name__)

BAILIAN_ASR_URL = (
    "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"
)

MIME_BY_SUFFIX = {
    ".webm": "audio/webm",
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".mpeg": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
}


class AsrError(Exception):
    """语音识别业务错误，message 为面向用户的友好中文提示。"""

    def __init__(self, user_message: str, log_message: str | None = None):
        self.user_message = user_message
        self.log_message = log_message or user_message
        super().__init__(self.log_message)


def _guess_mime_type(filename: str | None, content_type: str | None) -> str:
    if content_type and content_type.startswith("audio/"):
        return content_type

    suffix = Path(filename or "").suffix.lower()
    if suffix in MIME_BY_SUFFIX:
        return MIME_BY_SUFFIX[suffix]

    return "audio/webm"


def _build_audio_data_uri(audio_bytes: bytes, mime_type: str) -> str:
    encoded = base64.b64encode(audio_bytes).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def _extract_text_from_response(data: dict) -> str | None:
    output = data.get("output")
    if not isinstance(output, dict):
        return None

    choices = output.get("choices")
    if not isinstance(choices, list) or not choices:
        return None

    message = choices[0].get("message")
    if not isinstance(message, dict):
        return None

    content = message.get("content")
    if not isinstance(content, list):
        return None

    parts: list[str] = []
    for item in content:
        if isinstance(item, dict) and item.get("text"):
            parts.append(str(item["text"]))

    text = "".join(parts).strip()
    return text or None


async def transcribe_audio(
    audio_bytes: bytes,
    filename: str | None = None,
    content_type: str | None = None,
) -> str:
    if not settings.BAILIAN_API_KEY:
        raise AsrError(
            "语音服务暂不可用，请稍后再试",
            "语音识别失败：未在 backend/.env 中配置 BAILIAN_API_KEY",
        )

    if not audio_bytes:
        raise AsrError(
            "未收到音频数据，请重新录音后再试",
            "语音识别失败：上传的音频文件为空",
        )

    mime_type = _guess_mime_type(filename, content_type)
    audio_data_uri = _build_audio_data_uri(audio_bytes, mime_type)
    model = settings.ASR_MODEL or "qwen3-asr-flash"

    payload = {
        "model": model,
        "input": {
            "messages": [
                {
                    "role": "user",
                    "content": [{"audio": audio_data_uri}],
                }
            ]
        },
        "parameters": {
            "asr_options": {
                "enable_itn": False,
                "language": "zh",
            }
        },
    }

    headers = {
        "Authorization": f"Bearer {settings.BAILIAN_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=60.0) as client:
            response = await client.post(
                BAILIAN_ASR_URL,
                headers=headers,
                json=payload,
            )
    except httpx.TimeoutException:
        raise AsrError(
            "语音识别超时，请稍后重试",
            "语音识别失败：调用百炼 ASR 接口超时",
        )
    except httpx.HTTPError as exc:
        raise AsrError(
            "语音识别服务连接失败，请稍后重试",
            f"语音识别失败：网络请求异常 {exc}",
        )

    try:
        data = response.json()
    except ValueError:
        logger.error(
            "语音识别失败：百炼 ASR 返回非 JSON 响应，HTTP %s",
            response.status_code,
        )
        raise AsrError(
            "语音识别失败，请稍后重试",
            f"语音识别失败：百炼 ASR 返回非 JSON，HTTP {response.status_code}",
        )

    if response.status_code != 200:
        api_message = data.get("message") if isinstance(data, dict) else None
        api_code = data.get("code") if isinstance(data, dict) else None
        logger.error(
            "语音识别失败：百炼 ASR HTTP %s，code=%s，message=%s",
            response.status_code,
            api_code,
            api_message,
        )
        raise AsrError(
            "未能识别语音内容，请靠近麦克风清晰说话后重试",
            f"语音识别失败：百炼 ASR HTTP {response.status_code}，code={api_code}，message={api_message}",
        )

    if isinstance(data, dict) and data.get("code"):
        logger.error(
            "语音识别失败：百炼 ASR 返回错误 code=%s，message=%s",
            data.get("code"),
            data.get("message"),
        )
        raise AsrError(
            "未能识别语音内容，请靠近麦克风清晰说话后重试",
            f"语音识别失败：百炼 ASR code={data.get('code')}，message={data.get('message')}",
        )

    text = _extract_text_from_response(data)
    if not text:
        logger.error("语音识别失败：百炼 ASR 返回结果为空，response=%s", data)
        raise AsrError(
            "未能听清你说的话，请重新录音试试",
            "语音识别失败：百炼 ASR 识别结果为空",
        )

    return text

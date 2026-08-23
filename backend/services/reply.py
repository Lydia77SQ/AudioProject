import logging

import httpx

from config import settings

logger = logging.getLogger(__name__)

REPLY_SYSTEM_PROMPT = """你是一个碰面地点推荐助手。根据用户的中点位置和附近地点列表，生成一句自然、口语化的中文播报语，用于语音播报。

要求：
1. 只输出一句话，不要 JSON、markdown 或多余解释。
2. 语气亲切自然，适合语音朗读。
3. 说明你们中间的位置附近，推荐具体店铺名称和地址。
4. 若有多个地点，重点推荐第一家，可简要提及还有其他选择。
5. 字数控制在 80 字以内。"""


class ReplyError(Exception):
    """播报语生成业务错误。"""

    def __init__(self, user_message: str, log_message: str | None = None):
        self.user_message = user_message
        self.log_message = log_message or user_message
        super().__init__(self.log_message)


def _chat_completions_url() -> str:
    base = settings.DEEPSEEK_BASE_URL.rstrip("/")
    return f"{base}/chat/completions"


def _build_user_prompt(
    midpoint: dict,
    places: list[dict],
    category: str,
) -> str:
    place_lines = []
    for index, place in enumerate(places, start=1):
        name = place.get("name", "")
        address = place.get("address", "")
        place_lines.append(f"{index}. {name}，地址：{address}")

    category_text = category or "碰面地点"
    return (
        f"碰面类型：{category_text}\n"
        f"中点坐标：经度 {midpoint['lng']}，纬度 {midpoint['lat']}\n"
        f"附近地点：\n" + "\n".join(place_lines)
    )


async def generate_reply_text(
    midpoint: dict,
    places: list[dict],
    category: str = "",
) -> str:
    if not settings.DEEPSEEK_API_KEY:
        raise ReplyError(
            "播报语生成暂不可用，请稍后再试",
            "播报语生成失败：未在 backend/.env 中配置 DEEPSEEK_API_KEY",
        )

    if not places:
        raise ReplyError(
            "没有可推荐的地点",
            "播报语生成失败：地点列表为空",
        )

    model = settings.LLM_MODEL or "deepseek-v4-flash"
    user_prompt = _build_user_prompt(midpoint, places, category)

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": REPLY_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.7,
    }
    headers = {
        "Authorization": f"Bearer {settings.DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(trust_env=False, timeout=60.0) as client:
            response = await client.post(
                _chat_completions_url(),
                headers=headers,
                json=payload,
            )
    except httpx.TimeoutException:
        raise ReplyError(
            "播报语生成超时，请稍后重试",
            "播报语生成失败：调用 DeepSeek 接口超时",
        )
    except httpx.HTTPError as exc:
        raise ReplyError(
            "播报语生成服务连接失败，请稍后重试",
            f"播报语生成失败：网络请求异常 {exc}",
        )

    try:
        data = response.json()
    except ValueError:
        logger.error(
            "播报语生成失败：DeepSeek 返回非 JSON，HTTP %s",
            response.status_code,
        )
        raise ReplyError(
            "播报语生成失败，请稍后重试",
            f"播报语生成失败：DeepSeek 返回非 JSON，HTTP {response.status_code}",
        )

    if response.status_code != 200:
        api_message = data.get("error", {}).get("message") if isinstance(data, dict) else None
        logger.error(
            "播报语生成失败：DeepSeek HTTP %s，message=%s",
            response.status_code,
            api_message,
        )
        raise ReplyError(
            "播报语生成失败，请稍后重试",
            f"播报语生成失败：DeepSeek HTTP {response.status_code}，message={api_message}",
        )

    try:
        content = data["choices"][0]["message"]["content"]
    except (IndexError, KeyError, TypeError) as exc:
        logger.error("播报语生成失败：DeepSeek 响应结构异常，data=%s", data)
        raise ReplyError(
            "播报语生成失败，请稍后重试",
            f"播报语生成失败：DeepSeek 响应结构异常 {exc}",
        )

    reply = str(content).strip()
    if not reply:
        logger.error("播报语生成失败：DeepSeek 返回空文本")
        raise ReplyError(
            "播报语生成失败，请稍后重试",
            "播报语生成失败：DeepSeek 返回空文本",
        )

    return reply

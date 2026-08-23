import json
import logging
import re

import httpx

from config import settings

logger = logging.getLogger(__name__)

DEFAULT_CATEGORY = "咖啡店"

SYSTEM_PROMPT = """你是一个地址与碰面意图提取助手。用户会描述自己和朋友的位置，以及碰面想做什么。
请从用户输入中提取信息，只输出一个 JSON 对象，不要输出任何其他文字、markdown 或代码块。

JSON 格式固定为：
{
  "address_a": "<我的地址>",
  "address_b": "<朋友的地址>",
  "category": "<碰面想做什么>"
}

规则：
1. address_a 是说话者（用户）自己的位置或地址。
2. address_b 是朋友的位置或地址。
3. category 是碰面想做的事或想找的场所类型，例如「咖啡店」「餐厅」「吃饭」。
4. 如果用户没有说明碰面想做什么，category 使用「咖啡店」。
5. 地址尽量简洁，但保留可用于地图搜索的关键信息（地标名、地铁站、商圈等）。
6. 不要编造用户未提及的地址；若确实无法判断某个地址，将该字段设为空字符串。"""


class ExtractError(Exception):
    """信息提取业务错误，user_message 为面向用户的友好中文提示。"""

    def __init__(self, user_message: str, log_message: str | None = None):
        self.user_message = user_message
        self.log_message = log_message or user_message
        super().__init__(self.log_message)


def _chat_completions_url() -> str:
    base = settings.DEEPSEEK_BASE_URL.rstrip("/")
    return f"{base}/chat/completions"


def _parse_json_content(content: str) -> dict:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _validate_extracted(data: dict) -> dict:
    if not isinstance(data, dict):
        raise ExtractError(
            "未能理解你说的话，请说清楚两个位置和想做什么",
            f"信息提取失败：模型返回非对象 JSON，data={data}",
        )

    address_a = str(data.get("address_a", "")).strip()
    address_b = str(data.get("address_b", "")).strip()
    category = str(data.get("category", "")).strip() or DEFAULT_CATEGORY

    if not address_a:
        logger.error("信息提取失败：缺少 address_a，data=%s", data)
        raise ExtractError("没听清你的位置，请说明你在哪里")

    if not address_b:
        logger.error("信息提取失败：缺少 address_b，data=%s", data)
        raise ExtractError("没听清朋友的位置，请说明朋友在哪里")

    return {
        "address_a": address_a,
        "address_b": address_b,
        "category": category,
    }


async def extract_meetup_info(text: str) -> dict:
    if not settings.DEEPSEEK_API_KEY:
        raise ExtractError(
            "信息提取服务暂不可用，请稍后再试",
            "信息提取失败：未在 backend/.env 中配置 DEEPSEEK_API_KEY",
        )

    cleaned_text = text.strip()
    if not cleaned_text:
        raise ExtractError(
            "没有可提取的文字，请先录音",
            "信息提取失败：输入文本为空",
        )

    model = settings.LLM_MODEL or "deepseek-v4-flash"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": cleaned_text},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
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
        raise ExtractError(
            "信息提取超时，请稍后重试",
            "信息提取失败：调用 DeepSeek 接口超时",
        )
    except httpx.HTTPError as exc:
        raise ExtractError(
            "信息提取服务连接失败，请稍后重试",
            f"信息提取失败：网络请求异常 {exc}",
        )

    try:
        data = response.json()
    except ValueError:
        logger.error(
            "信息提取失败：DeepSeek 返回非 JSON 响应，HTTP %s",
            response.status_code,
        )
        raise ExtractError(
            "信息提取失败，请稍后重试",
            f"信息提取失败：DeepSeek 返回非 JSON，HTTP {response.status_code}",
        )

    if response.status_code != 200:
        api_message = data.get("error", {}).get("message") if isinstance(data, dict) else None
        logger.error(
            "信息提取失败：DeepSeek HTTP %s，message=%s",
            response.status_code,
            api_message,
        )
        raise ExtractError(
            "未能理解你说的话，请重新说清楚两个位置",
            f"信息提取失败：DeepSeek HTTP {response.status_code}，message={api_message}",
        )

    try:
        choices = data.get("choices", [])
        content = choices[0]["message"]["content"]
    except (IndexError, KeyError, TypeError) as exc:
        logger.error("信息提取失败：DeepSeek 响应结构异常，data=%s", data)
        raise ExtractError(
            "信息提取失败，请稍后重试",
            f"信息提取失败：DeepSeek 响应结构异常 {exc}",
        )

    try:
        parsed = _parse_json_content(content)
    except json.JSONDecodeError as exc:
        logger.error("信息提取失败：JSON 解析失败，content=%s", content)
        raise ExtractError(
            "未能理解你说的话，请重新说清楚两个位置",
            f"信息提取失败：JSON 解析失败 {exc}，content={content}",
        )

    return _validate_extracted(parsed)

from pathlib import Path

from dotenv import dotenv_values

_ENV_PATH = Path(__file__).resolve().parent / ".env"
_env = dotenv_values(_ENV_PATH)


class Settings:
    """配置仅从 backend/.env 读取，不依赖系统环境变量。"""

    BAILIAN_API_KEY: str = _env.get("BAILIAN_API_KEY") or ""
    DEEPSEEK_API_KEY: str = _env.get("DEEPSEEK_API_KEY") or ""
    DEEPSEEK_BASE_URL: str = _env.get("DEEPSEEK_BASE_URL") or "https://api.deepseek.com"
    AMAP_API_KEY: str = _env.get("AMAP_API_KEY") or ""
    ASR_MODEL: str = _env.get("ASR_MODEL") or "qwen3-asr-flash"
    TTS_MODEL: str = _env.get("TTS_MODEL") or "qwen3-tts-flash"
    LLM_MODEL: str = _env.get("LLM_MODEL") or "deepseek-v4-flash"
    BACKEND_PORT: str = _env.get("BACKEND_PORT") or ""


settings = Settings()

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parent.parent.parent / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE) if _ENV_FILE.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "SK Platform"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True
    API_PREFIX: str = "/api"

    # Database
    MYSQL_HOST: str = "127.0.0.1"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "sk"
    MYSQL_PASSWORD: str = "sk_1234"
    MYSQL_DB: str = "sk_platform"

    # File storage root (absolute or relative to cwd)
    STORAGE_ROOT: str = "./storage"

    # Optional absolute path to pandoc.exe (Windows 上若未加入 PATH 可在此指定)
    # 例: C:\Program Files\Pandoc\pandoc.exe
    PANDOC_PATH: str = ""

    # Price
    PRICE_PER_PAGE: float = 1.0  # CNY

    # Payment switch (False = skip payment, start job directly; for local debug)
    PAYMENT_ENABLED: bool = False

    # Translation
    # TRANSLATE_PROVIDER: auto | google | libre | lingva | mymemory | chain
    # auto → Google if key set, else free chain: LibreTranslate → Lingva → MyMemory
    TRANSLATE_PROVIDER: str = "auto"
    GOOGLE_TRANSLATE_API_KEY: str = ""
    # Optional self-hosted LibreTranslate, e.g. http://127.0.0.1:5000
    LIBRETRANSLATE_URL: str = ""

    # Large Language Model (OpenAI compatible, e.g. DeepSeek / Qwen / OpenAI / Ollama)
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.deepseek.com/v1"
    LLM_MODEL: str = "deepseek-chat"

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"mysql+pymysql://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DB}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()

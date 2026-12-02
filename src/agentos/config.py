from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGENTOS_", env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    api_key: SecretStr | None = None
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-flash"
    model_timeout: float = 90
    max_model_calls: int = 40

    def key(self) -> str:
        return self.api_key.get_secret_value() if self.api_key else ""

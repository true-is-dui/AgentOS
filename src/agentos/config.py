import re
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGENTOS_", env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    api_key: SecretStr | None = None
    api_key_file: Path | None = None
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-flash"
    model_timeout: float = 90
    max_model_calls: int = 40

    def key(self) -> str:
        if self.api_key:
            return self.api_key.get_secret_value()
        if self.api_key_file and self.api_key_file.is_file():
            content = self.api_key_file.read_text(encoding="utf-8-sig").strip()
            match = re.search(r"\bsk-[A-Za-z0-9_-]+\b", content)
            return match[0] if match else content
        return ""

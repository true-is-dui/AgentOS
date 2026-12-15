from hashlib import sha256
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from agentos.domain import Conflict, ModelChoice, Provider


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGENTOS_", env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    provider: Provider = Provider.DEEPSEEK
    api_key: SecretStr | None = None
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-flash"
    openai_api_key: SecretStr | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4.1-mini"
    extra_models: list[ModelChoice] = []
    model_timeout: float = 90
    max_model_calls: int = 40
    max_retries: int = 1

    def primary(self, provider: Provider) -> ModelChoice:
        name = self.model if provider == Provider.DEEPSEEK else self.openai_model
        return ModelChoice(provider=provider, model=name)

    @property
    def default(self) -> ModelChoice:
        return self.primary(self.provider)

    def key(self, provider: Provider) -> str:
        key = self.api_key if provider == Provider.DEEPSEEK else self.openai_api_key
        return key.get_secret_value() if key else ""

    def endpoint(self, provider: Provider) -> str:
        url = self.base_url if provider == Provider.DEEPSEEK else self.openai_base_url
        return url.rstrip("/")

    def endpoint_id(self, provider: Provider) -> str:
        return sha256(self.endpoint(provider).encode()).hexdigest()

    def choices(self) -> list[ModelChoice]:
        models = [self.default, *(self.primary(p) for p in Provider), *self.extra_models]
        return [m for m in dict.fromkeys(models) if self.key(m.provider)]

    def validate_choice(self, choice: ModelChoice):
        if not self.key(choice.provider):
            raise Conflict(f"请配置 {choice.provider} 的 API 密钥")
        if choice not in self.choices():
            raise Conflict(f"请先在服务端配置 {choice.provider} / {choice.model}")

    def redact(self, error: Exception) -> str:
        text = str(error)
        for provider in Provider:
            if key := self.key(provider):
                text = text.replace(key, "[redacted]")
        return text

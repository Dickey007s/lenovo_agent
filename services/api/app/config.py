from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    api_cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    langgraph_checkpoint_dsn: str = ""
    database_dsn: str = ""
    state_store_mode: str = "auto"
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "deepseek-v4.1-flash"
    llm_timeout_seconds: float = 60
    llm_analysis_timeout_seconds: float = 180
    llm_trust_env: bool = True
    llm_thinking_mode: str = "disabled"
    policy_version: str = "2026-07-v1"
    permit_private_key_path: str = ""
    permit_public_key_path: str = ""
    permit_ttl_seconds: int = 300
    tool_mode: str = "simulator"
    log_level: str = "INFO"

    @property
    def cors_origins(self) -> list[str]:
        origins = [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]
        expanded: list[str] = []
        for origin in origins:
            if origin not in expanded:
                expanded.append(origin)
            if "://localhost:" in origin:
                alt = origin.replace("://localhost:", "://127.0.0.1:", 1)
                if alt not in expanded:
                    expanded.append(alt)
            elif "://127.0.0.1:" in origin:
                alt = origin.replace("://127.0.0.1:", "://localhost:", 1)
                if alt not in expanded:
                    expanded.append(alt)
        return expanded


@lru_cache
def get_settings() -> Settings:
    return Settings()

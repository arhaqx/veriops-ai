from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql://veriops:veriops_secret@localhost:5433/veriops"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_models: str = "gemini-3.8-flash,gemini-3.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    embedding_dimensions: int = 768

    auto_approve_max_idr: int = 5_000_000
    tax_rate_percent: int = 11

    n8n_action_webhook_url: str = ""
    n8n_alert_webhook_url: str = ""

    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    langfuse_host: str = "https://cloud.langfuse.com"

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    cors_origin_regex: str = r"https://.*\.vercel\.app"
    demo_rate_limit_per_10m: int = 25

    @property
    def data_dir(self) -> Path:
        return ROOT_DIR / "data"

    @property
    def seed_docs_dir(self) -> Path:
        return self.data_dir / "seed_docs"

    @property
    def sample_invoices_dir(self) -> Path:
        return self.data_dir / "sample_invoices"

    @property
    def uploads_dir(self) -> Path:
        path = self.data_dir / "uploads"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def gemini_model_candidates(self) -> list[str]:
        models = [self.gemini_model.strip()]
        for m in self.gemini_fallback_models.split(","):
            m = m.strip()
            if m and m not in models:
                models.append(m)
        return models


settings = Settings()

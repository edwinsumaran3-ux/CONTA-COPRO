from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "CONTA_PRO Enterprise"
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://contapro:contapro@localhost:5432/contapro"

    @field_validator("database_url", mode="before")
    @classmethod
    def _fix_db_scheme(cls, v: str) -> str:
        if not isinstance(v, str):
            return v
        v = v.strip()
        if v.startswith("postgres://"):
            return "postgresql+asyncpg://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            return "postgresql+asyncpg://" + v[len("postgresql://"):]
        return v

    @field_validator("ledger_hmac_secret")
    @classmethod
    def _require_production_signing_secret(cls, value: str, info) -> str:
        if str(info.data.get("app_env", "")).lower() == "production":
            if len(value) < 32 or value == "change-this-secret-min-32-chars":
                raise ValueError("LEDGER_HMAC_SECRET must be a unique secret of at least 32 characters in production")
        return value
    redis_url: str = "redis://localhost:6379/0"
    ledger_hmac_secret: str = "change-this-secret-min-32-chars"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174,http://localhost:3000,http://127.0.0.1:3000"
    google_client_id: str | None = None
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-3.5-flash"
    claude_api_key: str | None = None
    claude_model: str = "claude-haiku-4-5-20251001"
    expert_accounting_enabled: bool = True
    document_ai_provider: str = "layoutlmv3"
    rag_vector_provider: str = "pgvector"
    rag_corpus_sources: str = "ET_NACIONAL,ESTATUTO_TRIBUTARIO,DECRETO_2650,DECRETO_UNICO_REGLAMENTARIO,CST"
    rag_embedding_dimensions: int = 768
    chroma_persist_directory: str = "./.chroma"
    chroma_collection_name: str = "contapro_legal_docs"

    # --- Agente IA conversacional (razonamiento ReAct) ---
    agent_llm_provider: str = "auto"          # auto | gemini | claude | ollama
    agent_max_reasoning_steps: int = 6        # iteraciones máximas del loop
    agent_memory_max_messages: int = 24       # mensajes de memoria por sesión
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1"
    openai_api_key: str | None = None         # Whisper STT opcional
    whisper_model: str = "whisper-1"

    # --- DIAN (Colombia) ---
    dian_endpoint: str | None = None
    dian_habilitacion_endpoint: str | None = None
    dian_produccion_endpoint: str | None = None
    dian_nit_lookup_url: str | None = None
    dian_cufe_validation_url: str | None = None
    dian_lookup_token: str | None = None
    dian_realtime_guard_enabled: bool = True
    dian_guard_block_on_unavailable: bool = False
    dian_realtime_timeout_seconds: float = 3.0
    dian_nit: str | None = None
    # DIAN factura electronica usa Software ID / PIN de habilitacion, no
    # usuario/clave como DIAN SOL.
    dian_software_id: str | None = None
    dian_software_pin: str | None = None
    dian_technical_key: str | None = None
    dian_xsd_dir: str | None = None
    p12_cert_path: str | None = None
    p12_cert_password: str | None = None

    # --- Legado Colombia (se mantiene mientras se completa la migracion de
    # archivos que aun no fueron actualizados: tax.py, tax_compliance_service.py) ---
    dian_endpoint: str | None = None
    dian_habilitacion_endpoint: str | None = None
    dian_produccion_endpoint: str | None = None
    dian_nit_lookup_url: str | None = None
    dian_cufe_validation_url: str | None = None
    dian_lookup_token: str | None = None
    dian_realtime_guard_enabled: bool = True
    dian_guard_block_on_unavailable: bool = False
    dian_realtime_timeout_seconds: float = 3.0
    dian_nit: str | None = None
    dian_software_id: str | None = None
    dian_software_pin: str | None = None
    dian_xsd_dir: str | None = None

    bank_api_base_url: str | None = None
    odoo_api_base_url: str | None = None
    sap_api_base_url: str | None = None
    fedex_api_base_url: str | None = None
    dhl_api_base_url: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True
    whatsapp_api_base_url: str | None = None
    s3_bucket: str | None = None
    secrets_manager_uri: str | None = None
    otel_exporter_otlp_endpoint: str | None = None
    # SDK deshabilitado cuando no hay colector - evita el flood de StatusCode.UNAVAILABLE
    otel_sdk_disabled:        str = "true"
    otel_traces_exporter:     str = "none"
    otel_metrics_exporter:    str = "none"
    otel_logs_exporter:       str = "none"

settings = Settings()

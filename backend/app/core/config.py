from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_env: str = "development"
    app_name: str = "TDC AI Enterprise"
    database_url: str = (
        "postgresql+psycopg://tdc_admin:tdc_dev_password_change_me@localhost:5432/tdc_enterprise"
    )
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "tdc_s3_admin"
    s3_secret_key: str = "tdc_s3_dev_password_change_me"
    s3_bucket: str = "tdc-media-assets"
    local_media_dir: str = str(Path(__file__).resolve().parents[2] / "media_artifacts")
    content_plan_dir: str = str(Path(__file__).resolve().parents[3] / "VIDEO" / "Kế hoạch")
    content_handbook_path: str = str(Path(__file__).resolve().parents[3] / "docs" / "06-content" / "so-tay-bien-tap.md")
    # Agent C, video editor (ADR-0012)
    video_root: str = str(Path(__file__).resolve().parents[3] / "VIDEO")
    video_work_dir: str = str(Path(__file__).resolve().parents[2] / "media_artifacts" / "video_work")
    video_preset: str = "medium"  # x264 speed; tests use ultrafast
    speech_model_path: str = str(Path(__file__).resolve().parents[2] / ".models" / "phowhisper-medium-ct2")
    speech_device: str = "cpu"
    # Agent E, learning agent (ADR-0014)
    editing_standard_path: str = str(Path(__file__).resolve().parents[3] / "docs" / "06-content" / "tieu-chuan-dung-tdc.md")
    learning_model: str = "claude-opus-5-5"
    tiktok_metrics_dir: str = str(Path(__file__).resolve().parents[3] / "VIDEO" / "So lieu" / "TikTok")
    sample_video_dir: str = str(Path(__file__).resolve().parents[3] / "VIDEO" / "Video mẫu")
    youtube_client_id: str = ""  # set by `python -m app.cli youtube-connect`, kept in .env only
    youtube_client_secret: str = ""
    youtube_refresh_token: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"
    qc_model: str = "claude-opus-5-5"  # Agent D reads for "lấp lửng" sentences (ADR-0013)
    gemini_api_key: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    dashboard_url: str = "http://localhost:3000"

    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional

class Settings(BaseSettings):
    """
    Global settings for the Monitor Tool.
    Following 12-factor app principles: config is stored in environment.
    """
    # Agent Connection
    agent_url: str = "ws://localhost:8000"
    
    # Map PROCEDURA_USER -> agent_user, PROCEDURA_SECRET -> agent_secret
    agent_user: str = Field("admin", validation_alias="PROCEDURA_USER")
    agent_secret: str = Field("secret", validation_alias="PROCEDURA_SECRET")
    
    # API Server Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 9000
    api_reload: bool = True
    
    # Storage
    world_root: Optional[str] = None

    model_config = SettingsConfigDict(
        env_prefix="PROCEDURA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

# Global singleton
settings = Settings()

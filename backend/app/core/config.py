from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', env_file_encoding='utf-8', extra='ignore')

    app_name: str = 'FacadeFlow'
    database_url: str = 'postgresql+psycopg://facadeflow:facadeflow@localhost:5432/facadeflow'
    jwt_secret: str = 'change-me-in-env'
    jwt_algorithm: str = 'HS256'
    jwt_expire_minutes: int = 480
    admin_email: str = 'admin@example.com'
    admin_password: str = 'admin123'
    cors_origins: str = 'http://localhost:5173,http://localhost:3000'
    s3_endpoint: str = 'http://localhost:9000'
    s3_access_key: str = 'minioadmin'
    s3_secret_key: str = 'minioadmin'
    s3_bucket: str = 'facadeflow'
    s3_secure: bool = False


settings = Settings()

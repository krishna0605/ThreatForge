import os


class Settings:
    API_KEY_NAME = "X-API-Key"
    ML_API_KEY = os.environ.get("ML_API_KEY")
    # Counted per caller, and the backend is the only one. It asks once per scan.
    Rate_Limit = os.environ.get("RATE_LIMIT", "600/minute")
    PORT = int(os.environ.get("PORT", 7860))
    MAX_FILE_SIZE_MB = int(os.environ.get("MAX_FILE_SIZE_MB", 50))


settings = Settings()

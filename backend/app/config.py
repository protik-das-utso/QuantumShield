import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent
STORAGE_DIR = BASE_DIR / "storage"
KEYS_DIR = STORAGE_DIR / "keys"
CERTS_DIR = STORAGE_DIR / "certs"
SIGNATURES_DIR = STORAGE_DIR / "signatures"
UPLOADS_DIR = STORAGE_DIR / "uploads"
CRL_DIR = STORAGE_DIR / "crl"
REPORTS_DIR = STORAGE_DIR / "reports"
ML_MODELS_DIR = STORAGE_DIR / "ml_models"
DATA_DIR = ROOT_DIR / "data"
SAMPLE_CERTS_DIR = DATA_DIR / "sample_certificates"
SEED_DATA_DIR = DATA_DIR / "seed"

for directory in [
    STORAGE_DIR, KEYS_DIR, CERTS_DIR, SIGNATURES_DIR,
    UPLOADS_DIR, CRL_DIR, REPORTS_DIR, ML_MODELS_DIR,
    DATA_DIR, SAMPLE_CERTS_DIR, SEED_DATA_DIR,
]:
    directory.mkdir(parents=True, exist_ok=True)

APP_NAME = os.getenv("APP_NAME", "QuantumShield")
APP_ENV = os.getenv("APP_ENV", "development")
DEBUG = os.getenv("DEBUG", "true").lower() == "true"

SECRET_KEY = os.getenv("SECRET_KEY", "quantumshield-dev-secret-key-replace-in-production")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "480"))

DATABASE_PATH = BASE_DIR / "pqc_pki.db"
DEFAULT_SQLITE_URL = f"sqlite:///{DATABASE_PATH}"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_SQLITE_URL)
if DATABASE_URL.startswith("sqlite:///./"):
    DATABASE_URL = DEFAULT_SQLITE_URL

CORS_ORIGINS = [
    o.strip() for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    ).split(",") if o.strip()
]

MAX_UPLOAD_SIZE_BYTES = int(os.getenv("MAX_UPLOAD_SIZE_MB", "10")) * 1024 * 1024
ALLOWED_ARTIFACT_EXTENSIONS = {".pem", ".crt", ".cer", ".der", ".pub", ".csr"}
ALLOWED_FILE_EXTENSIONS = {".pdf", ".txt", ".docx", ".bin", ".dat", ".png", ".jpg", ".json", ".csv"}
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "120"))

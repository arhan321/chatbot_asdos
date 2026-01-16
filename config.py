import os


class Config:
    # untuk keperluan session / flash (kalau nanti perlu)
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")

    # batas minimal kemiripan (0–1) supaya dianggap “yakin”
    CONFIDENCE_THRESHOLD = float(os.environ.get("CONFIDENCE_THRESHOLD", 0.25))
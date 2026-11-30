"""Small shared helpers: distance, upload validation, pagination."""
import math
import os

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
ALLOWED_TYPES = ALLOWED_IMAGE_TYPES | {"application/pdf"}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf"}


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometres between two lat/lng points."""
    radius = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lng / 2) ** 2
    )
    return round(2 * radius * math.asin(math.sqrt(a)), 2)


def validate_upload(filename: str, size_bytes: int, content_type: str) -> None:
    """Validate an uploaded file (images/PDF only, <= 10MB).

    Raises ValueError with a human-readable message when invalid.
    """
    if not filename:
        raise ValueError("No file provided")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Only image files (jpg, png, gif, webp) and PDF are allowed")
    if content_type and content_type not in ALLOWED_TYPES:
        raise ValueError("Only image files and PDF are allowed")
    if size_bytes > MAX_UPLOAD_BYTES:
        raise ValueError("File is too large (max 10 MB)")
    if size_bytes <= 0:
        raise ValueError("File is empty")


def paginate(query, page: int = 1, page_size: int = 20):
    """Apply LIMIT/OFFSET to a SQLAlchemy query; returns (items, total)."""
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    total = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return items, total

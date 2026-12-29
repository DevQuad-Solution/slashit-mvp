import os
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


class StorageBackend(ABC):
    @abstractmethod
    async def save_image(self, file: UploadFile, subdir: str = "products") -> str:
        """Persist an uploaded image and return its public URL/path."""


class LocalStorageBackend(StorageBackend):
    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    async def save_image(self, file: UploadFile, subdir: str = "products") -> str:
        if file.content_type not in ALLOWED_IMAGE_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unsupported image format. Allowed: JPEG, PNG, WebP.",
            )
        ext = ALLOWED_IMAGE_TYPES[file.content_type]
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        contents = await file.read()
        if len(contents) > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"File too large. Maximum size is {settings.MAX_UPLOAD_SIZE_MB}MB.",
            )

        target_dir = self.base_dir / subdir
        target_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{uuid.uuid4().hex}{ext}"
        file_path = target_dir / filename
        with open(file_path, "wb") as f:
            f.write(contents)

        return f"/uploads/{subdir}/{filename}"


def get_storage_backend() -> StorageBackend:
    # Future backends (S3, Cloudflare R2, GCS) can be selected via settings.STORAGE_BACKEND
    if settings.STORAGE_BACKEND == "local":
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
        return LocalStorageBackend(settings.UPLOAD_DIR)
    raise ValueError(f"Unsupported STORAGE_BACKEND: {settings.STORAGE_BACKEND}")

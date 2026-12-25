from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import httpx

from app.core.config import settings


class StorageNotConfigured(RuntimeError):
    pass


@dataclass
class StoredFile:
    content: bytes
    content_type: str | None = None


def _supabase_url(path: str) -> str:
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise StorageNotConfigured("Supabase private document storage is not configured")
    return f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{settings.storage_bucket}/{path}"


def _local_path(storage_path: str) -> Path:
    base = Path(settings.local_storage_dir).resolve()
    base.mkdir(parents=True, exist_ok=True)
    # Strip any leading slashes and reject traversal
    clean = storage_path.lstrip("/").replace("\\", "/")
    target = (base / clean).resolve()
    if base not in target.parents and target != base:
        raise ValueError("Invalid storage path")
    return target


def active_storage_provider() -> str:
    if settings.supabase_storage_configured:
        return "supabase_private_storage"
    return "local_private_storage"


def upload_private(path: str, content: bytes, content_type: str) -> str:
    """Store a private file in Supabase Storage if configured, else local private directory."""
    if settings.supabase_storage_configured:
        response = httpx.post(
            _supabase_url(path),
            content=content,
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "apikey": settings.supabase_service_role_key or "",
                "Content-Type": content_type,
                "x-upsert": "false",
            },
            timeout=30,
        )
        response.raise_for_status()
        return "supabase_private_storage"

    target = _local_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return "local_private_storage"


def download_private(path: str) -> StoredFile:
    if settings.supabase_storage_configured:
        response = httpx.get(
            _supabase_url(path),
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "apikey": settings.supabase_service_role_key or "",
            },
            timeout=30,
        )
        response.raise_for_status()
        return StoredFile(content=response.content, content_type=response.headers.get("Content-Type"))

    target = _local_path(path)
    if not target.exists():
        raise FileNotFoundError("Stored document file is missing")
    return StoredFile(content=target.read_bytes())


def delete_private(path: str) -> None:
    if settings.supabase_storage_configured:
        response = httpx.delete(
            _supabase_url(path),
            headers={
                "Authorization": f"Bearer {settings.supabase_service_role_key}",
                "apikey": settings.supabase_service_role_key or "",
            },
            timeout=30,
        )
        if response.status_code not in (200, 204, 404):
            response.raise_for_status()
        return

    target = _local_path(path)
    if target.exists():
        target.unlink()

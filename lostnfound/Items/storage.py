import mimetypes
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.urls import reverse
from django.utils.deconstruct import deconstructible
from vercel.blob import sync as blob


@deconstructible
class VercelBlobStorage(Storage):
    """Django Storage backend backed by Vercel Blob (supports public and private stores)."""

    def __init__(self, access: str | None = None):
        self.access = access or getattr(settings, "VERCEL_BLOB_ACCESS", "public")

    def _access_for_name(self, name: str) -> str:
        if ".private.blob." in name:
            return "private"
        if ".public.blob." in name:
            return "public"
        return self.access

    def _open(self, name: str, mode: str = "rb") -> ContentFile:
        result = blob.get_blob(name, access=self._access_for_name(name))
        return ContentFile(result.body, name=name)

    def _save(self, name: str, content) -> str:
        clean_name = name.replace("\\", "/").lstrip("/")
        if hasattr(content, "seek"):
            content.seek(0)
        data = content.read()
        if isinstance(data, str):
            data = data.encode("utf-8")

        content_type = (
            getattr(content, "content_type", None)
            or mimetypes.guess_type(clean_name)[0]
            or "application/octet-stream"
        )

        try:
            result = blob.put_blob(
                clean_name,
                data,
                access=self.access,
                content_type=content_type,
                add_random_suffix=True,
            )
        except blob.BlobError as exc:
            msg = str(exc).lower()
            if "private" in msg and self.access != "private":
                self.access = "private"
            elif "public" in msg and self.access != "public":
                self.access = "public"
            else:
                raise
            result = blob.put_blob(
                clean_name,
                data,
                access=self.access,
                content_type=content_type,
                add_random_suffix=True,
            )
        return result.url

    def get_available_name(self, name: str, max_length: int | None = None) -> str:
        return name.replace("\\", "/").lstrip("/")

    def exists(self, name: str) -> bool:
        if not name or not name.startswith(("http://", "https://")):
            return False
        try:
            blob.head_blob(name)
            return True
        except blob.BlobNotFoundError:
            return False

    def delete(self, name: str) -> None:
        if not name:
            return
        try:
            blob.delete_blob(name)
        except blob.BlobNotFoundError:
            return

    def size(self, name: str) -> int:
        return blob.head_blob(name).size

    def url(self, name: str | None) -> str:
        if not name:
            return ""
        if ".private.blob." in name or (self.access == "private" and name.startswith("https://")):
            return f"{reverse('blob_media')}?url={quote(name, safe='')}"
        return name

from dataclasses import dataclass

from app.media.domain.models.media_file import MediaFile


@dataclass(frozen=True)
class MediaLinks:
    """Public addresses of the files. The API is served under the app's address (`/api`)."""

    home_url: str

    def url(self, file: MediaFile) -> str:
        return f"{self.home_url.rstrip('/')}/api/v1/public/media/{file.token}/{file.filename}"

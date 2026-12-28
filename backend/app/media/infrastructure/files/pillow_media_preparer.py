import io

import pymupdf
from anyio import to_thread
from PIL import Image, ImageOps

from app.media.domain.services.ports import MediaPreparer, PreparedMedia
from app.shared.domain.errors import BusinessRuleViolation

MAX_WIDTH = 1200  # emails are 600px wide: sharp on high-density screens, and no heavier than needed
MAX_HEIGHT = 2400
MAX_GIF_BYTES = 3 * 1024 * 1024  # kept as uploaded, or the animation would be lost
HEAVY_PNG_BYTES = 400 * 1024  # an opaque PNG above this is a photo: far lighter in JPEG
_FORMATS = ("PNG", "JPEG", "WEBP", "GIF")


class PillowMediaPreparer(MediaPreparer):
    async def prepare(self, content: bytes) -> PreparedMedia:
        return await to_thread.run_sync(self._prepare, content)

    def _prepare(self, content: bytes) -> PreparedMedia:
        if content.startswith(b"%PDF-"):
            return self._pdf(content)
        try:
            with Image.open(io.BytesIO(content), formats=_FORMATS) as image:
                if image.format == "GIF":
                    return self._gif(image, content)
                return self._image(image)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
            raise BusinessRuleViolation(
                "Fichier illisible : choisissez une image (png, jpg, webp, gif) ou un pdf"
            ) from error

    @staticmethod
    def _pdf(content: bytes) -> PreparedMedia:
        try:
            with pymupdf.open(stream=content, filetype="pdf") as document:
                readable = document.page_count > 0
        except (RuntimeError, ValueError):
            readable = False
        if not readable:
            raise BusinessRuleViolation("Impossible de lire ce pdf")
        return PreparedMedia(content, "application/pdf", ".pdf")

    @staticmethod
    def _gif(image: Image.Image, content: bytes) -> PreparedMedia:
        if len(content) > MAX_GIF_BYTES:
            raise BusinessRuleViolation(
                f"GIF trop lourd pour un email (maximum {MAX_GIF_BYTES // (1024 * 1024)} Mo)"
            )
        image.load()
        return PreparedMedia(content, "image/gif", ".gif", image.width, image.height)

    @staticmethod
    def _image(source: Image.Image) -> PreparedMedia:
        is_jpeg = source.format == "JPEG"
        # Read before converting: a CMYK profile no longer applies to the RGB image.
        profile = source.info.get("icc_profile") if source.mode in ("RGB", "RGBA", "P") else None
        image = ImageOps.exif_transpose(source)
        image = image.convert("RGBA" if image.has_transparency_data else "RGB")
        image.thumbnail((MAX_WIDTH, MAX_HEIGHT), Image.Resampling.LANCZOS)
        if image.mode == "RGBA" and image.getchannel("A").getextrema()[0] == 255:
            image = image.convert("RGB")
        # A new image: `info` (EXIF, comments) would otherwise be written back.
        clean = Image.new(image.mode, image.size)
        clean.paste(image)

        def encode(image_format: str, **options) -> bytes:
            output = io.BytesIO()
            clean.save(output, format=image_format, optimize=True, icc_profile=profile, **options)
            return output.getvalue()

        if not is_jpeg:
            png = encode("PNG")
            if clean.mode == "RGBA" or len(png) <= HEAVY_PNG_BYTES:
                return PreparedMedia(png, "image/png", ".png", *clean.size)
        return PreparedMedia(encode("JPEG", quality=85), "image/jpeg", ".jpg", *clean.size)

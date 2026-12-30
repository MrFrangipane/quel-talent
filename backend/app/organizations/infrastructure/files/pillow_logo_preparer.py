import io

from anyio import to_thread
from PIL import Image, ImageOps

from app.organizations.domain.services.logos import LogoPreparer
from app.shared.domain.errors import BusinessRuleViolation

MAX_SIDE = 512  # shown at 100 px at most, sharp on high-density screens
_FORMATS = ("PNG", "JPEG", "WEBP")


class PillowLogoPreparer(LogoPreparer):
    async def prepare(self, content: bytes) -> bytes:
        return await to_thread.run_sync(self._prepare, content)

    @staticmethod
    def _prepare(content: bytes) -> bytes:
        try:
            with Image.open(io.BytesIO(content), formats=_FORMATS) as source:
                image = ImageOps.exif_transpose(source).convert("RGBA")
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
            raise BusinessRuleViolation(
                "Fichier illisible : choisissez une image (png, jpg ou webp)"
            ) from error
        image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
        # A new image, without the metadata of the original.
        clean = Image.new("RGBA", image.size)
        clean.paste(image)
        output = io.BytesIO()
        clean.save(output, format="PNG", optimize=True)
        return output.getvalue()

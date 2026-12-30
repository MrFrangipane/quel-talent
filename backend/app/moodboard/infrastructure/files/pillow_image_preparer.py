import io

from anyio import to_thread
from PIL import Image, ImageOps

from app.moodboard.domain.services.images import ImagePreparer, PreparedImage
from app.shared.domain.errors import BusinessRuleViolation

LARGE_SIDE = 2000
SMALL_SIDE = 500  # the frontend asks for the large one above this: see `moodboard-model.ts`
_FORMATS = ("PNG", "JPEG", "WEBP", "GIF")


class PillowImagePreparer(ImagePreparer):
    async def prepare(self, content: bytes) -> PreparedImage:
        return await to_thread.run_sync(self._prepare, content)

    @staticmethod
    def _prepare(content: bytes) -> PreparedImage:
        """Always WebP: light, and transparent where the image is. Only the first picture of an animation."""
        try:
            with Image.open(io.BytesIO(content), formats=_FORMATS) as source:
                # Read before converting: a CMYK profile no longer applies to the RGB image.
                profile = source.info.get("icc_profile") if source.mode in ("RGB", "RGBA", "P") else None
                image = ImageOps.exif_transpose(source)
                image = image.convert("RGBA" if image.has_transparency_data else "RGB")
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
            raise BusinessRuleViolation(
                "Fichier illisible : choisissez une image (png, jpg, webp ou gif)"
            ) from error

        def encode(side: int) -> bytes:
            image.thumbnail((side, side), Image.Resampling.LANCZOS)
            # A new image: `info` (EXIF, comments) would otherwise be written back.
            clean = Image.new(image.mode, image.size)
            clean.paste(image)
            output = io.BytesIO()
            clean.save(output, format="WEBP", quality=82, icc_profile=profile)
            return output.getvalue()

        large = encode(LARGE_SIDE)
        return PreparedImage(small=encode(SMALL_SIDE), large=large)

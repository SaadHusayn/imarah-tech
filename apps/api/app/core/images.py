"""Image validation and normalisation for uploads."""

import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 40_000_000  # guard against decompression bombs

_ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


class InvalidImage(ValueError):
    pass


@dataclass(frozen=True)
class ProcessedImage:
    data: bytes
    thumbnail: bytes
    mime_type: str
    extension: str
    width: int
    height: int


def process_image(
    raw: bytes, *, max_dimension: int, thumb_dimension: int, keep_transparency: bool = False
) -> ProcessedImage:
    """Verify, auto-rotate (EXIF), strip metadata, downscale, and make a thumbnail.

    Output is JPEG, or PNG when ``keep_transparency`` and the source has alpha (logos).
    """
    try:
        with Image.open(io.BytesIO(raw)) as probe:
            if probe.format not in _ALLOWED_FORMATS:
                raise InvalidImage(f"Unsupported image format: {probe.format}")
            probe.verify()
        img: Image.Image = Image.open(io.BytesIO(raw))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise InvalidImage("File is not a valid image") from exc

    img = ImageOps.exif_transpose(img)
    has_alpha = img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info)
    as_png = keep_transparency and has_alpha
    img = img.convert("RGBA" if as_png else "RGB")

    img.thumbnail((max_dimension, max_dimension))
    main = _encode(img, as_png)
    thumb_img = img.copy()
    thumb_img.thumbnail((thumb_dimension, thumb_dimension))
    thumb = _encode(thumb_img, as_png)

    return ProcessedImage(
        data=main,
        thumbnail=thumb,
        mime_type="image/png" if as_png else "image/jpeg",
        extension="png" if as_png else "jpg",
        width=img.width,
        height=img.height,
    )


def _encode(img: Image.Image, as_png: bool) -> bytes:
    buf = io.BytesIO()
    if as_png:
        img.save(buf, format="PNG", optimize=True)
    else:
        img.save(buf, format="JPEG", quality=85, optimize=True)
    return buf.getvalue()

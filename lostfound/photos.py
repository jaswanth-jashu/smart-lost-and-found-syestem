"""Saving item photographs."""

import uuid
from pathlib import Path

from PIL import Image, ImageOps

from . import config
from .errors import AppError

MAX_SIDE = 1200


def save_photo(source, photo_dir):
    """Copy a photo into the application folder and return its new file name.

    The picture is resized and re-saved as JPEG, which also removes hidden
    camera details such as the GPS position.
    """
    source = Path(source)
    if not source.is_file():
        raise AppError("The selected photo file was not found.")
    if source.stat().st_size > config.MAX_PHOTO_BYTES:
        raise AppError("The photo must be 5 MB or smaller.")

    try:
        with Image.open(source) as original:
            image = ImageOps.exif_transpose(original).convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise AppError("The selected file is not a valid image.") from error

    # JPEG has no transparency, so place the picture on a white background.
    canvas = Image.new("RGB", image.size, "white")
    canvas.paste(image, mask=image.getchannel("A"))
    canvas.thumbnail((MAX_SIDE, MAX_SIDE))

    photo_dir = Path(photo_dir)
    photo_dir.mkdir(parents=True, exist_ok=True)
    file_name = f"{uuid.uuid4().hex}.jpg"
    canvas.save(photo_dir / file_name, "JPEG", quality=85)
    return file_name

"""Cheap facts about an image: how much of it is white page, and the text Tesseract reads on it.

Pillow and pytesseract are optional: without pytesseract (or the tesseract binary) ``text`` is None.
"""

import io

from PIL import Image

from app.application.media.unit_posters import ImageFacts

try:
    import pytesseract
except ImportError:  # pragma: no cover - depends on the image
    pytesseract = None

_NEAR_WHITE = 225


def _white_share(img: Image.Image) -> float:
    small = img.convert('L').resize((150, max(1, round(150 * img.height / img.width))))
    hist = small.histogram()
    return sum(hist[_NEAR_WHITE + 1 :]) / max(1, sum(hist))


def read_facts(data: bytes, *, ocr_if_white_below: float = 1.0) -> ImageFacts:
    """``ocr_if_white_below`` skips OCR on page-like images (price tables) that cannot be posters."""
    with Image.open(io.BytesIO(data)) as raw:
        img = raw.convert('RGB')
    white = _white_share(img)
    text = None
    if pytesseract is not None and white < ocr_if_white_below:
        try:
            text = pytesseract.image_to_string(img.convert('L'), lang='vie+eng', timeout=60)
        except (RuntimeError, pytesseract.TesseractError, OSError):
            text = None
    return ImageFacts(img.width, img.height, round(white, 3), text)


def to_jpeg(data: bytes, max_side: int = 1280, quality: int = 82) -> bytes:
    """A smaller JPEG copy for serving."""
    with Image.open(io.BytesIO(data)) as raw:
        img = raw.convert('RGB')
    img.thumbnail((max_side, max_side))
    out = io.BytesIO()
    img.save(out, 'JPEG', quality=quality, optimize=True)
    return out.getvalue()

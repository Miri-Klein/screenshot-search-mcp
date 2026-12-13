"""Image clean-up before OCR. Pure functions, easy to test on their own."""

from __future__ import annotations

from PIL import Image, ImageOps, ImageStat

MIN_WIDTH = 1600  # OCR reads small UI text badly; enlarge narrow images to at least this


def prepare_for_ocr(img: Image.Image) -> Image.Image:
    """Fix rotation, grayscale, and enlarge small images."""
    img = ImageOps.exif_transpose(img).convert("L")
    if img.width < MIN_WIDTH:
        scale = MIN_WIDTH / img.width
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    # Dark-mode screenshots (light text on dark background) OCR much better inverted.
    if _mean_brightness(img) < 110:
        img = ImageOps.invert(img)
    return img


_BIDI_MARKS = dict.fromkeys(map(ord, "‎‏‪‫‬‭‮⁦⁧⁨⁩"))


def clean_text(text: str) -> str:
    """Drop invisible direction marks Tesseract adds around Hebrew, and empty lines."""
    lines = (line.translate(_BIDI_MARKS).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def _mean_brightness(img: Image.Image) -> float:
    return ImageStat.Stat(img).mean[0]

"""Caption layers drawn with Pillow.

moviepy 1.x draws text with TextClip, which shells out to ImageMagick and needs
a font by name. That breaks on machines without ImageMagick or Arial, so the
overlays are rendered here instead: plain Pillow, a font picked from a list of
candidates, and wrapping measured in pixels so text stays inside the frame.
"""
import textwrap
from typing import Optional

from PIL import Image, ImageDraw, ImageFont
import numpy as np

FONT_CANDIDATES = (
    "Arial Bold.ttf",
    "arialbd.ttf",
    "Arial-Bold",
    "DejaVuSans-Bold.ttf",
    "LiberationSans-Bold.ttf",
)


def _load_font(fontsize: int) -> "ImageFont.FreeTypeFont":
    for candidate in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(candidate, fontsize)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap_to_width(draw: "ImageDraw.ImageDraw", text: str, font, max_width: int) -> str:
    """Wrap text so every line fits inside max_width pixels."""
    lines = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if not current or draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return "\n".join(lines)


def _caption_image(
    width: int,
    height: int,
    text: str,
    fontsize: int,
    margin: int,
    author: Optional[str] = None,
    author_fontsize: int = 40,
) -> np.ndarray:
    """Render a transparent caption layer with the comment centred."""
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    font = _load_font(fontsize)
    draw.multiline_text(
        (width / 2, height / 2),
        _wrap_to_width(draw, text, font, width - 2 * margin),
        font=font,
        fill="white",
        anchor="mm",
        align="center",
        stroke_width=3,
        stroke_fill="black",
    )
    if author:
        draw.text(
            (30, 30),
            f"u/{author}",
            font=_load_font(author_fontsize),
            fill="#e94560",
            stroke_width=2,
            stroke_fill="black",
        )
    return np.array(image)

#!/usr/bin/env python3
"""Crop Card Viewer screenshots to the card frame and remove its blue backdrop.

Source images are left untouched. The output tree mirrors the input tree.
Requires Pillow (PIL).
"""

from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = Path("/storage/emulated/0/Pictures/CardViewer/cards")
DEFAULT_OUTPUT = ROOT.parent / "card-viewer-processed"

# Every source screenshot has the same 602 x 620 crop. These bounds retain the
# full black card frame and discard the surrounding blue app background.
CARD_BOX = (29, 8, 537, 614)


def is_blue_backdrop(rgba: tuple[int, int, int, int]) -> bool:
    r, g, b, _ = rgba
    return b > 55 and b - r >= 24 and g - r >= 12 and b - g >= 8


def connected_backdrop_mask(image: Image.Image) -> bytes:
    """Find blue pixels connected to the image edge, leaving card artwork."""
    width, height = image.size
    pixels = image.load()
    state = bytearray(width * height)  # 0 unseen, 1 background, 2 card/content
    pending: deque[int] = deque()

    def offer(index: int) -> None:
        if state[index]:
            return
        x, y = index % width, index // width
        state[index] = 1 if is_blue_backdrop(pixels[x, y]) else 2
        if state[index] == 1:
            pending.append(index)

    for x in range(width):
        offer(x)
        offer((height - 1) * width + x)
    for y in range(height):
        offer(y * width)
        offer(y * width + width - 1)

    while pending:
        index = pending.popleft()
        x, y = index % width, index // width
        if x:
            offer(index - 1)
        if x + 1 < width:
            offer(index + 1)
        if y:
            offer(index - width)
        if y + 1 < height:
            offer(index + width)

    return bytes(0 if value == 1 else 255 for value in state)


def clean_image(source: Path, destination: Path) -> int:
    with Image.open(source) as opened:
        if opened.size != (602, 620):
            raise ValueError(f"Unexpected source size {opened.size}: {source}")
        image = opened.convert("RGBA").crop(CARD_BOX)

    mask = connected_backdrop_mask(image)
    image.putalpha(Image.frombytes("L", image.size, mask))

    # Rebuild Kai Rider's six tags from scratch inside the card frame.
    if source.name == "generals-kai-rider-V.png":
        draw = ImageDraw.Draw(image)
        band = (182, 184, 185, 255)
        draw.rectangle((0, 299, image.width - 1, 347), fill=band)
        font_path = "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"
        font = ImageFont.truetype(font_path, 10)
        tags = [
            ("CHAOS", (183, 0, 164, 255)),
            ("DEAD", (255, 69, 111, 255)),
            ("MAGIC", (0, 195, 208, 255)),
            ("GIANT", (255, 174, 0, 255)),
            ("HEAVY", (255, 151, 0, 255)),
            ("GENERAL", (150, 150, 150, 255)),
        ]
        gap, horizontal_padding, tag_height = 5, 8, 24
        widths = [int(draw.textbbox((0, 0), label, font=font)[2] + 2 * horizontal_padding) for label, _ in tags]
        x = (image.width - sum(widths) - gap * (len(tags) - 1)) // 2
        top = 311
        for (label, color), width in zip(tags, widths):
            draw.rounded_rectangle((x, top, x + width, top + tag_height), radius=6, fill=color)
            bounds = draw.textbbox((0, 0), label, font=font)
            text_width, text_height = bounds[2] - bounds[0], bounds[3] - bounds[1]
            draw.text((x + (width - text_width) / 2, top + (tag_height - text_height) / 2 - bounds[1]), label, font=font, fill=(255, 255, 255, 255))
            x += width + gap

    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination, format="PNG", optimize=True)
    return sum(alpha == 0 for alpha in mask)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    sources = sorted(args.input.rglob("*.png"))
    if not sources:
        raise SystemExit(f"No PNG files found in {args.input}")

    removed = 0
    for source in sources:
        target = args.output / source.relative_to(args.input)
        removed += clean_image(source, target)
    print(f"Processed {len(sources)} cards; cleared {removed:,} background pixels.")
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()

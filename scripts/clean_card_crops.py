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
        original = opened.convert("RGBA")
        image = original.crop(CARD_BOX)
        kai_tags = original.crop((0, 307, 594, 341)) if source.name == "generals-kai-rider-V.png" else None

    mask = connected_backdrop_mask(image)
    image.putalpha(Image.frombytes("L", image.size, mask))

    # Keep only Kai Rider's original tags, scaled inside a clean white card.
    if kai_tags is not None:
        image = Image.new("RGBA", image.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((0, 0, image.width - 1, image.height - 1), radius=13, fill=(36, 38, 40, 255))
        draw.rounded_rectangle((5, 5, image.width - 6, image.height - 6), radius=9, fill=(242, 243, 244, 255))
        tag_mask = Image.new("L", kai_tags.size, 0)
        mask_draw = ImageDraw.Draw(tag_mask)
        tag_boxes = [
            (0, 0, 73, 34), (80, 0, 176, 34), (183, 0, 280, 34),
            (286, 0, 384, 34), (390, 0, 488, 34), (495, 0, 594, 34),
        ]
        for box in tag_boxes:
            mask_draw.rounded_rectangle(box, radius=6, fill=255)
        kai_tags.putalpha(tag_mask)
        target_width = image.width - 28
        target_height = round(kai_tags.height * target_width / kai_tags.width)
        kai_tags = kai_tags.resize((target_width, target_height), Image.Resampling.LANCZOS)
        tag_left = (image.width - target_width) // 2
        tag_top = (image.height - target_height) // 2
        image.alpha_composite(kai_tags, (tag_left, tag_top))
        # The screenshot clips the first pill at the screen edge; restore its
        # complete label while keeping the original color and tag proportions.
        first_width = round(73 * target_width / 594)
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((tag_left, tag_top, tag_left + first_width, tag_top + target_height), radius=5, fill=(183, 0, 164, 255))
        font_path = "/data/data/com.termux/files/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"
        font = ImageFont.truetype(font_path, 12)
        label = "CHAOS"
        box = draw.textbbox((0, 0), label, font=font)
        text_width, text_height = box[2] - box[0], box[3] - box[1]
        draw.text((tag_left + (first_width - text_width) / 2, tag_top + (target_height - text_height) / 2 - box[1]), label, font=font, fill=(255, 255, 255, 255))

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

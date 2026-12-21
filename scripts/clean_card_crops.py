#!/usr/bin/env python3
"""Crop Card Viewer screenshots to the card frame and remove its blue backdrop.

Source images are left untouched. The output tree mirrors the input tree.
Requires Pillow (PIL).
"""

from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw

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
        is_kai_rider = source.name == "generals-kai-rider-V.png"

    mask = connected_backdrop_mask(image)
    image.putalpha(Image.frombytes("L", image.size, mask))

    # Clear only Kai Rider's tag strip so it can be edited manually later.
    if is_kai_rider:
        left_edge = [image.getpixel((x, 298)) for x in range(6)]
        right_edge = [image.getpixel((image.width - 6 + x, 298)) for x in range(6)]
        image.paste((182, 184, 185, 255), (0, 299, image.width, 348))
        for y in range(299, 348):
            for x, rgba in enumerate(left_edge):
                image.putpixel((x, y), rgba)
            for x, rgba in enumerate(right_edge):
                image.putpixel((image.width - 6 + x, y), rgba)

        # Assemble one clean sample of each unique tag used by unit cards.
        selections = [
            ("units-albowtross-hidden-V.png", (101, 299, 200, 333)),  # ORDER
            ("units-behemot-bomber-hidden-V.png", (153, 299, 252, 333)),  # CHAOS
            ("units-dead-V.png", (205, 299, 304, 333)),  # DEAD
            ("units-albowtross-hidden-V.png", (204, 299, 303, 333)),  # FLYING
            ("units-albowtross-hidden-V.png", (307, 299, 406, 333)),  # LIGHT
            ("units-enslaved-giant-V.png", (307, 299, 406, 333)),  # HEAVY
            ("units-enslaved-giant-V.png", (204, 299, 303, 333)),  # GIANT
            ("units-magikill-V.png", (307, 299, 406, 333)),  # MAGIC
        ]
        chips = []
        for filename, box in selections:
            with Image.open(ROOT / "cards" / "Units" / filename) as unit_card:
                chip = unit_card.convert("RGBA").crop(box)
            chip_mask = Image.new("L", chip.size, 0)
            ImageDraw.Draw(chip_mask).rounded_rectangle((0, 0, chip.width - 1, chip.height - 1), radius=5, fill=255)
            chip.putalpha(chip_mask)
            chips.append(chip)
        gap = 2
        target_width = image.width - 28
        scale = (target_width - gap * (len(chips) - 1)) / sum(chip.width for chip in chips)
        chip_height = round(chips[0].height * scale)
        x = (image.width - target_width) // 2
        y = 313
        for chip in chips:
            chip_width = round(chip.width * scale)
            chip = chip.resize((chip_width, chip_height), Image.Resampling.LANCZOS)
            image.alpha_composite(chip, (x, y))
            x += chip_width + gap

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

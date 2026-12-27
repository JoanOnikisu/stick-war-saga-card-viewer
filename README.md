# Stick War: Saga Card Viewer

A static card browser with category filters, search, and an animated front-to-back flip.

The viewer is a work in progress. Cards use aligned 508 × 606 PNG crops with the blue screenshot background removed. The Kai Rider reverse uses one sample of each of Kai Rider’s six Gist-listed tags, composited with transparent backgrounds into the cleared strip. Campaign enchantments and Tech Tree upgrades currently show a front image only; their reverse side is identified when flipped. The Tech Tree sector groups its hidden upgrade cards by Economy, Damage, Defense, and Magic. Its description notes that campaign Tech Points begin after Stage 8 and cap at 28.

Open `index.html` locally, or use the GitHub Pages site. To regenerate crops from the source screenshots without changing them, run:

```sh
python scripts/clean_card_crops.py
```

The script reads the original screenshots from `/storage/emulated/0/Pictures/CardViewer/cards/` and writes processed images to `../card-viewer-processed/` by default. You can override either path with `--input` and `--output`.

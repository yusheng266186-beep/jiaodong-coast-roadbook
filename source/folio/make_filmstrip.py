"""Refresh the gallery's contact sheet from the approved WebP illustrations.

Run with a Python environment that has Pillow. The Pages build uses the result.
"""

import json
from pathlib import Path

from PIL import Image, ImageOps


FOLDER = Path(__file__).resolve().parent
ART = FOLDER / "art"
COLUMNS = 12
TILE = (64, 44)


def gallery_files():
    art = json.loads((FOLDER / "art.json").read_text(encoding="utf-8"))
    groups = json.loads((FOLDER / "place-media.json").read_text(encoding="utf-8"))
    for records in groups.values():
        for photo in records:
            if "art" in photo:
                yield art[photo["art"]]["file"]
            else:
                yield "stylized-places/" + Path(photo["file"]).name


def main():
    sources = sorted(set(gallery_files()))
    rows = (len(sources) + COLUMNS - 1) // COLUMNS
    width, height = TILE
    sheet = Image.new("RGB", (COLUMNS * width, rows * height), "#e9e5d7")
    for index, source in enumerate(sources):
        with Image.open(ART / source) as image:
            tile = ImageOps.fit(image.convert("RGB"), TILE, method=Image.Resampling.LANCZOS)
            sheet.paste(tile, (index % COLUMNS * width, index // COLUMNS * height))
    sheet.save(ART / "place-filmstrip.webp", quality=75, method=6)
    metadata = {"columns": COLUMNS, "rows": rows, "files": sources}
    (FOLDER / "place-filmstrip.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

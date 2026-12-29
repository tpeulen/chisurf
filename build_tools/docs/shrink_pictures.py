"""Store screenshots small: a palette of 256 colours where that is not visible, true colour elsewhere.

A window at twice its size has few colours and compresses to less than half with a palette. A
picture with a photograph or a shaded 3-D view has many: there the palette shows as bands, so such a
picture stays in true colour. Run it on finished pictures, before they are committed::

    python build_tools/docs/shrink_pictures.py docs/guides/figures/01_*.png
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

#: Largest mean error (of 255) a palette may cause: over the picture, and over its worst tile.
MEAN, TILE = 0.6, 3.0

#: Side of a tile in pixels.
SIDE = 64

#: So many frequent colours a palette holds unchanged, when they are so far from each other.
EXACT, APART = 160, 6


def with_palette(rgb: np.ndarray) -> Image.Image | None:
    """The picture with 256 colours, or ``None`` where the difference could be seen."""
    wide = rgb.astype(np.uint32)
    packed, index, count = np.unique(
        wide[..., 0] << 16 | wide[..., 1] << 8 | wide[..., 2],
        return_inverse=True,
        return_counts=True,
    )
    colours = np.stack([packed >> 16, packed >> 8 & 255, packed & 255], axis=1).astype(np.uint8)
    # The frequent colours that differ from each other stay as they are (grounds, text, lines). The
    # rest of the palette comes from all other colours, each as often as the root of its pixels:
    # counted by pixels alone, the few pixels of an icon lose theirs.
    order = np.argsort(-count, kind="stable")
    palette = np.empty((0, 3), dtype=np.uint8)
    for colour in colours[order[:4096]]:
        if len(palette) == EXACT:
            break
        away = np.abs(palette.astype(np.int16) - colour).max(axis=1)
        if not len(palette) or away.min() >= APART:
            palette = np.concatenate([palette, colour[None]])
    rest = np.repeat(colours, np.ceil(np.sqrt(count)).astype(int), axis=0)[None]
    rest = Image.fromarray(rest).quantize(256 - len(palette), method=Image.Quantize.MEDIANCUT)
    rest = np.asarray(rest.getpalette(), dtype=np.uint8).reshape(-1, 3)[: 256 - len(palette)]
    palette = np.concatenate([palette, rest])
    nearest = np.empty(len(colours), dtype=np.uint8)
    for start in range(0, len(colours), 4096):
        part = colours[start : start + 4096, None].astype(np.int32) - palette[None]
        nearest[start : start + 4096] = (part * part).sum(axis=2).argmin(axis=1)
    entry = nearest[index].reshape(rgb.shape[:2])
    error = np.abs(rgb.astype(np.int16) - palette[entry]).mean(axis=2)
    h, w = (max(1, n // SIDE) for n in error.shape)
    tiles = error[: h * SIDE, : w * SIDE]
    worst = max(t.mean() for row in np.array_split(tiles, h) for t in np.array_split(row, w, axis=1))
    if error.mean() > MEAN or worst > TILE:
        return None
    small = Image.fromarray(entry, mode="P")
    small.putpalette(palette.ravel().tolist())
    return small


def shrink(path: Path) -> tuple[int, int, bool]:
    """Rewrite *path* when that makes it smaller; its size before and after, and palette or not."""
    before = path.stat().st_size
    image = Image.open(path)
    if image.mode == "P":
        return before, before, True
    image = image.convert("RGB")
    small = with_palette(np.asarray(image))
    scratch = path.with_suffix(".tmp.png")
    (small or image).save(scratch, optimize=True)
    if scratch.stat().st_size < before:
        scratch.replace(path)
    else:
        scratch.unlink()
    return before, path.stat().st_size, small is not None


def main(names: list[str]) -> int:
    total = [0, 0]
    for name in names:
        before, after, palette = shrink(Path(name))
        total = [total[0] + before, total[1] + after]
        kind = "palette" if palette else "colour "
        print(f"{before / 1e3:8.0f} -> {after / 1e3:6.0f} kB  {kind}  {name}")
    print(f"{total[0] / 1e6:.1f} -> {total[1] / 1e6:.1f} MB, {len(names)} pictures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

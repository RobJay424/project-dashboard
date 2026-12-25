#!/usr/bin/env python3
"""Convert sprite images into crisp 32x32 transparent 32-bit pixel-art PNG avatars.

Also includes a batch runner for the initial avatar pack (plus a hand-crafted
32x32 pixel sprite for `shield-pal.png`) and generates a visual contact sheet
for inspection.

Usage:
    # Convert a single source image into a crisp 32x32 transparent avatar:
    python3 scripts/pixelize_avatars.py --input raw.jpg --output assets/avatars/my-project.png

    # Process the initial generated sprites from an artifact directory:
    python3 scripts/pixelize_avatars.py --batch-from /path/to/artifacts --contact-sheet /path/to/sheet.png
"""

from __future__ import annotations

import argparse
from collections import deque
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageEnhance


def remove_edge_background(img: Image.Image, tolerance: float = 42.0) -> Image.Image:
    """Flood-fill remove solid background connected to image borders only.

    Keeping interior bright pixels (eye highlights, teeth, shiny reflections)
    intact as long as the mascot has a dark closed outline.
    """
    rgba = img.convert("RGBA")
    width, height = rgba.size
    pixels = rgba.load()

    corners = [
        pixels[0, 0][:3],
        pixels[width - 1, 0][:3],
        pixels[0, height - 1][:3],
        pixels[width - 1, height - 1][:3],
    ]
    bg_r = sum(c[0] for c in corners) / 4.0
    bg_g = sum(c[1] for c in corners) / 4.0
    bg_b = sum(c[2] for c in corners) / 4.0

    tol_sq = tolerance * tolerance
    visited = bytearray(width * height)
    queue: deque[tuple[int, int]] = deque()

    def is_bg(r: int, g: int, b: int) -> bool:
        dr = r - bg_r
        dg = g - bg_g
        db = b - bg_b
        return (dr * dr + dg * dg + db * db) <= tol_sq

    for x in range(width):
        for y in (0, height - 1):
            r, g, b, _ = pixels[x, y]
            if is_bg(r, g, b):
                idx = y * width + x
                if not visited[idx]:
                    visited[idx] = 1
                    queue.append((x, y))
    for y in range(height):
        for x in (0, width - 1):
            r, g, b, _ = pixels[x, y]
            if is_bg(r, g, b):
                idx = y * width + x
                if not visited[idx]:
                    visited[idx] = 1
                    queue.append((x, y))

    while queue:
        x, y = queue.popleft()
        pixels[x, y] = (0, 0, 0, 0)
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < width and 0 <= ny < height:
                idx = ny * width + nx
                if not visited[idx]:
                    r, g, b, _ = pixels[nx, ny]
                    if is_bg(r, g, b):
                        visited[idx] = 1
                        queue.append((nx, ny))

    return rgba


def pixelize_image(
    src_path: Path,
    out_path: Path,
    size: int = 32,
    tolerance: float = 42.0,
    colors: int = 28,
) -> Image.Image:
    """Remove background, center tightly, downscale to crisp 32x32, and quantize."""
    img = Image.open(src_path)
    cutout = remove_edge_background(img, tolerance=tolerance)

    bbox = cutout.getbbox()
    if bbox is None:
        raise ValueError(f"Image became completely transparent: {src_path}")

    cropped = cutout.crop(bbox)
    cw, ch = cropped.size
    max_dim = max(cw, ch)

    # Leave ~1px margin on the final 32x32 sprite
    inner_size = max(size - 2, 16)
    scale = inner_size / max_dim
    new_w = max(1, round(cw * scale))
    new_h = max(1, round(ch * scale))

    resized = cropped.resize((new_w, new_h), Image.Resampling.BOX)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    offset_x = (size - new_w) // 2
    offset_y = (size - new_h) // 2
    canvas.paste(resized, (offset_x, offset_y))

    px = canvas.load()
    opaque_coords: list[tuple[int, int]] = []
    for y in range(size):
        for x in range(size):
            r, g, b, a = px[x, y]
            if a < 128:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (r, g, b, 255)
                opaque_coords.append((x, y))

    rgb_canvas = Image.new("RGB", (size, size), (24, 20, 46))
    rgb_canvas.paste(canvas.convert("RGB"), mask=canvas.split()[3])
    rgb_canvas = ImageEnhance.Color(rgb_canvas).enhance(1.12)
    rgb_canvas = ImageEnhance.Contrast(rgb_canvas).enhance(1.06)

    if opaque_coords:
        strip = Image.new("RGB", (len(opaque_coords), 1))
        strip_px = strip.load()
        src_rgb = rgb_canvas.load()
        for i, (x, y) in enumerate(opaque_coords):
            strip_px[i, 0] = src_rgb[x, y]

        quantized_strip = strip.quantize(
            colors=colors,
            method=Image.Quantize.FASTOCTREE,
            dither=Image.Dither.NONE,
        ).convert("RGB")
        q_px = quantized_strip.load()

        out_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out_px = out_img.load()
        for i, (x, y) in enumerate(opaque_coords):
            r, g, b = q_px[i, 0]
            out_px[x, y] = (r, g, b, 255)
    else:
        out_img = canvas

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_img.save(out_path, format="PNG")
    return out_img


def craft_shield_pal(out_path: Path) -> Image.Image:
    """Hand-craft a cute 32x32 32-bit pixel-art cyber-shield guardian mascot."""
    palette: dict[str, tuple[int, int, int, int]] = {
        ".": (0, 0, 0, 0),
        "O": (24, 20, 46, 255),      # Closed dark navy pixel outline
        "s": (235, 243, 252, 255),   # Bright silver highlight
        "S": (176, 194, 219, 255),   # Mid silver rim
        "d": (109, 127, 158, 255),   # Shaded silver rim
        "h": (167, 243, 208, 255),   # Mint specular highlight
        "L": (52, 211, 153, 255),    # Bright emerald body
        "G": (16, 185, 129, 255),    # Mid emerald body
        "D": (5, 128, 92, 255),      # Deep emerald shadow
        "E": (17, 24, 52, 255),      # Cute dark eye
        "W": (255, 255, 255, 255),   # Sparkly eye catchlight
        "P": (251, 113, 133, 255),   # Rosy kawaii cheeks
        "Y": (253, 224, 71, 255),    # Golden crest gem
        "y": (245, 158, 11, 255),    # Shaded gold gem
        "c": (103, 232, 249, 255),   # Cyan specular shine
    }

    rows = [
        "................................",
        "...............OO...............",
        "..............OYYO..............",
        "..............OYyO..............",
        ".........OOOOOOSOOOOOO..........",
        ".......OOsssSSSSSSSdddOO........",
        ".....OOsSssSSSSSSSSSdddSOO......",
        "....OsSssOOOOOOOOOOOOSSdddO.....",
        "...OsSsOOchhLLLLLLGGGOOdddO.....",
        "...OSsOOhhLLLLLLLLGGGGGOddO.....",
        "...OSsOOhLLLLLLLLGGGGGGGOdO.....",
        "...OSsOOhLLLLLLLLGGGGGGGOdO.....",
        "...OSsOOLhLLLLLLLGGGGGGGOdO.....",
        "...OSsOOLLLWWLLLLWWGGGGGOdO.....",
        "...OSsOOLLLWEELLLWEEGGGGOdO.....",
        "...OSsOOLLLLEELLLLEEGDDGOdO.....",
        "...OSsOOLLPPLLLLLLPPLGDGOdO.....",
        "....OSOOLLLPLLOOOOPPLGDGOO......",
        "....OSOOLLLLLLLLLLLLGGDGOO......",
        "....OSsOLLLLLLLLLLLGGGDGOO......",
        ".....OSOOLLLLLLLLGGGGDGOO.......",
        ".....OdSOOLLLLLLGGGGDDGOO.......",
        "......OdSOOLLLLGGGGDDGOO........",
        ".......OdSOOLLGGGGDDGOO.........",
        "........OddOOGGGGDDGOO..........",
        ".........OddOOGDDDGOO...........",
        "..........OOdOODDOOO............",
        "...........OsO..OsO.............",
        "..........OsdO..OsdO............",
        "..........OOOO..OOOO............",
        "................................",
        "................................",
    ]

    assert len(rows) == 32, f"Expected 32 rows, got {len(rows)}"
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(rows):
        if len(row) != 32:
            raise ValueError(f"Row {y} length is {len(row)}, expected 32: {row!r}")
        for x, ch in enumerate(row):
            px[x, y] = palette[ch]

    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return img


def build_contact_sheet(
    sprites: Iterable[tuple[str, Image.Image]],
    sheet_path: Path,
    scale: int = 6,
) -> None:
    """Create a dark + light preview contact sheet for visual verification."""
    items = list(sprites)
    tile = 32 * scale + 24
    width = max(1, len(items)) * tile + 24
    height = tile * 2 + 64

    sheet = Image.new("RGB", (width, height), (12, 14, 26))
    draw = ImageDraw.Draw(sheet)

    dark_bg = (21, 24, 43)
    light_bg = (255, 253, 248)

    for idx, (label, sprite) in enumerate(items):
        x0 = 12 + idx * tile
        up = sprite.resize((32 * scale, 32 * scale), Image.Resampling.NEAREST)

        draw.rectangle([x0 + 4, 24, x0 + tile - 4, 24 + tile - 8], fill=dark_bg, outline=(139, 92, 246))
        sheet.paste(up, (x0 + 12, 32), up)
        draw.text((x0 + 10, 6), label, fill=(226, 232, 240))

        y1 = 32 + tile
        draw.rectangle([x0 + 4, y1, x0 + tile - 4, y1 + tile - 8], fill=light_bg, outline=(35, 31, 58))
        sheet.paste(up, (x0 + 12, y1 + 8), up)

    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(sheet_path, format="PNG")


def run_batch(artifact_dir: Path, repo_root: Path, contact_sheet: Path | None) -> None:
    mappings = [
        ("avatar_project_dashboard", "project-dashboard", repo_root / "assets/avatars/project-dashboard.png"),
        ("avatar_pixel_html_game", "pixel-html-game", repo_root / "assets/avatars/pixel-html-game.png"),
        ("avatar_shutterbug_website", "shutterbug-website", repo_root / "assets/avatars/shutterbug-website.png"),
        ("avatar_wizard_cat", "wizard-cat", repo_root / "assets/avatars/gallery/wizard-cat.png"),
        ("avatar_rocket_pup", "rocket-pup", repo_root / "assets/avatars/gallery/rocket-pup.png"),
    ]

    sprites: list[tuple[str, Image.Image]] = []
    for prefix, label, dest in mappings:
        matches = sorted(artifact_dir.glob(f"{prefix}*.jpg")) + sorted(artifact_dir.glob(f"{prefix}*.png"))
        if not matches:
            raise FileNotFoundError(f"Could not find generated image matching {prefix}* in {artifact_dir}")
        sprite = pixelize_image(matches[-1], dest)
        sprites.append((label, sprite))
        print(f"Pixelized {matches[-1].name} -> {dest.relative_to(repo_root)} (32x32)")

    shield_dest = repo_root / "assets/avatars/gallery/shield-pal.png"
    shield_sprite = craft_shield_pal(shield_dest)
    sprites.append(("shield-pal", shield_sprite))
    print(f"Crafted hand-authored 32x32 sprite -> {shield_dest.relative_to(repo_root)}")

    if contact_sheet is not None:
        build_contact_sheet(sprites, contact_sheet)
        print(f"Contact sheet written -> {contact_sheet}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Pixelize sprites into crisp 32x32 RGBA avatars.")
    parser.add_argument("--input", type=Path, help="Single source image path")
    parser.add_argument("--output", type=Path, help="Single output PNG path")
    parser.add_argument("--size", type=int, default=32, help="Target square pixel grid size (default: 32)")
    parser.add_argument("--tolerance", type=float, default=42.0, help="Corner background flood-fill color tolerance")
    parser.add_argument("--colors", type=int, default=28, help="Palette size for quantization (default: 28)")
    parser.add_argument("--batch-from", type=Path, help="Directory with generated avatar_*.jpg/png files")
    parser.add_argument("--contact-sheet", type=Path, help="Optional preview contact sheet PNG path")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent

    if args.batch_from:
        run_batch(args.batch_from, repo_root, args.contact_sheet)
    elif args.input and args.output:
        pixelize_image(args.input, args.output, size=args.size, tolerance=args.tolerance, colors=args.colors)
        print(f"Saved {args.size}x{args.size} pixel avatar to {args.output}")
    else:
        parser.error("Provide either (--input and --output) or --batch-from.")


if __name__ == "__main__":
    main()

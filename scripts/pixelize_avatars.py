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


def _render_grid(
    rows: list[str],
    palette: dict[str, tuple[int, int, int, int]],
    out_path: Path,
) -> Image.Image:
    """Render an exact 32x32 character matrix into a transparent RGBA PNG."""
    if len(rows) != 32:
        raise ValueError(f"Expected 32 rows for {out_path.name}, got {len(rows)}")
    img = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    px = img.load()
    for y, row in enumerate(rows):
        if len(row) != 32:
            raise ValueError(f"{out_path.name} row {y} length is {len(row)}, expected 32: {row!r}")
        for x, ch in enumerate(row):
            px[x, y] = palette[ch]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return img


def craft_coffee_mug(out_path: Path) -> Image.Image:
    """Hand-craft a cute 32x32 kawaii morning coffee mug mascot with steam wisps."""
    palette: dict[str, tuple[int, int, int, int]] = {
        ".": (0, 0, 0, 0),
        "O": (28, 22, 42, 255),      # Dark navy-plum outline
        "q": (168, 184, 206, 255),   # Soft steam pixel (visible on dark & light)
        "Q": (235, 241, 248, 255),   # Bright steam / eye catchlight
        "c": (254, 249, 239, 255),   # Warm cream highlight
        "C": (245, 231, 206, 255),   # Cream mug body
        "d": (214, 194, 165, 255),   # Shaded cream mug edge
        "t": (94, 234, 212, 255),    # Bright teal stripe
        "T": (20, 184, 166, 255),    # Mid teal stripe
        "D": (13, 148, 136, 255),    # Deep teal stripe shade
        "b": (146, 86, 52, 255),     # Coffee crema highlight
        "B": (98, 52, 28, 255),      # Rich coffee surface
        "E": (23, 21, 44, 255),      # Dark eye
        "P": (251, 113, 133, 255),   # Rosy cheeks
    }

    rows = [
        "................................",
        "...........q......q.............",
        "..........qQ.....qQ.............",
        "..........q......q..............",
        "...........qQ.....qQ............",
        "............q......q............",
        "...........q......q.............",
        "................................",
        "......OOOOOOOOOOOOOOOOOO........",
        ".....OccccBBBBBBBBbbCCddO.......",
        "....OccCBBBBBBBBbbbbCCCddO......",
        "....OCCCBBBBbbbBbbbbbbCddO......",
        "....OCCCcOOOOOOOOOOOOOCddOOOO...",
        "....OCCCccccccccCCCCCCdddOCCCO..",
        "....OCCCcCCCCCCCCCCCCCdddOCddO..",
        "....OCCCcCCCCCCCCCCCCCdddO.OdO..",
        "....OCCCttTTTTTTTTTTTTDDdO.OdO..",
        "....OCCCtTTEEQTTTTTEEQTDdO.OdO..",
        "....OCCCtTTEETTTTTTEETTDdO.OdO..",
        "....OCCCtTTPPTTTTTTPPTTDdO.OdO..",
        "....OCCCtTTTTTOOOOTTTTTDdOCddO..",
        "....OCCCtTTTTTTTTTTTTTTDdOCCCO..",
        "....OCCCttTTTTTTTTTTTTDDdOOOO...",
        "....OCCCccCCCCCCCCCCCCdddO......",
        "....OCCCcCCCCCCCCCCCCCdddO......",
        ".....OCCCCcCCCCCCCCCcdddO.......",
        "......OCCCCcccccccccdddO........",
        ".......OOOCCCCCCCCddOOO.........",
        "..........OOOOOOOOOO............",
        "................................",
        "................................",
        "................................",
    ]
    return _render_grid(rows, palette, out_path)


def craft_potion_flask(out_path: Path) -> Image.Image:
    """Hand-craft a cute 32x32 RPG glowing cyan-emerald potion flask mascot."""
    palette: dict[str, tuple[int, int, int, int]] = {
        ".": (0, 0, 0, 0),
        "O": (22, 20, 44, 255),      # Closed dark navy outline
        "w": (217, 165, 102, 255),   # Cork highlight
        "W": (180, 120, 62, 255),    # Cork mid
        "m": (122, 74, 34, 255),     # Cork shade
        "g": (224, 242, 254, 255),   # Glass specular white-blue
        "G": (148, 197, 230, 255),   # Glass tint
        "s": (100, 140, 180, 255),   # Shaded glass edge
        "h": (207, 250, 254, 255),   # Bright liquid foam/bubble
        "c": (56, 235, 245, 255),    # Glowing cyan top
        "C": (14, 185, 212, 255),    # Mid cyan-teal liquid
        "L": (16, 185, 129, 255),    # Emerald gradient mid
        "D": (5, 128, 108, 255),     # Deep teal liquid base
        "E": (17, 24, 52, 255),      # Dark eye
        "Q": (255, 255, 255, 255),   # Eye sparkle
        "P": (251, 113, 133, 255),   # Rosy cheeks
    }

    rows = [
        "................................",
        "................................",
        ".............OOOOOO.............",
        "............OwwwWWmO............",
        "............OwwWWmmO............",
        "............OwwWWmmO............",
        "..........OOOOOOOOOOOO..........",
        ".........OggGGGGGGGGssO.........",
        ".........OgGGGGGGGGGGsO.........",
        "..........OOgGGGGGGsOO..........",
        "...........OgGGGGGGsO...........",
        "...........OggGGGGssO...........",
        "...........OgGGGGGGsO...........",
        "..........OggGhhGGGsOO..........",
        "........OOggGhhchGGGsOO.........",
        ".......OggGhhccccccchGssO.......",
        "......OggGhcchcCCCCCCcGssO......",
        ".....OggGcCCCCCCCCCCCCCGssO.....",
        ".....OgGcCCCCCCCChCCCCCCGsO.....",
        "....OggGcCCQECCCCQECCCCCssO.....",
        "....OgGcCCCEECCCCEECCCCCGsO.....",
        "....OgGcLPPCCCCCCLLPPLLDGsO.....",
        "....OgGcLLLLLLOOLLLLLLLDGsO.....",
        ".....OgGLLLLLLLLLLLLLLDGsO......",
        ".....OggGLLLLLLLLLLLLDDsO.......",
        "......OggGLLhLLLLLLDDDsO........",
        ".......OggGLLLLDDDDDDsO.........",
        "........OOggDDDDDDDDsO..........",
        "..........OOOOOOOOOO............",
        "................................",
        "................................",
        "................................",
    ]
    # Make rows 14, 15, 20-29 crisp and symmetrical
    rows[13] = "..........OggGGGGGGGsO.........."
    rows[14] = "........OOggGGhhhhGGssOO........"
    rows[15] = ".......OggGhhccccccccGGsO......."
    rows[16] = "......OggGhcchcCCCCCCcGssO......"
    rows[17] = ".....OggGcCCCCCCCChCCCCGssO....."
    rows[18] = ".....OgGcCCCCCCCCCCCCCCCGsO....."
    rows[19] = "....OggGcCCCQECCCCQECCCCCGsO...."
    rows[20] = "....OgGcCCCCEECCCCEECCCCCLsO...."
    rows[21] = "....OgGcLLPPCCCCCCLLPPLLDGsO...."
    rows[22] = "....OgGcLLLLLLOOLLLLLLLDGGsO...."
    rows[23] = ".....OgGLLLLLLLLLLLLLLDDGsO....."
    rows[24] = ".....OggGLLLLLLLLLLLLDDDsO......"
    rows[25] = "......OggGLLhLLLLLLDDDDsO......."
    rows[26] = ".......OggGLLLLDDDDDDDsO........"
    rows[27] = "........OOggDDDDDDDDssO........."
    rows[28] = "..........OOOOOOOOOOOO.........."
    return _render_grid(rows, palette, out_path)


def craft_bonsai_bot(out_path: Path) -> Image.Image:
    """Hand-craft a cute 32x32 cozy pixel bonsai tree in a smiling terracotta pot."""
    palette: dict[str, tuple[int, int, int, int]] = {
        ".": (0, 0, 0, 0),
        "O": (26, 20, 40, 255),      # Closed dark navy outline
        "h": (163, 230, 53, 255),    # Bright lime leaf highlight
        "L": (74, 222, 128, 255),    # Bright leaf green
        "G": (34, 197, 94, 255),     # Mid green canopy
        "D": (21, 128, 61, 255),     # Deep canopy shadow
        "f": (249, 168, 212, 255),   # Pink sakura blossom
        "F": (244, 114, 182, 255),   # Bright pink blossom dot
        "t": (168, 102, 58, 255),    # Trunk highlight
        "T": (120, 68, 36, 255),     # Trunk mid
        "m": (82, 44, 24, 255),      # Trunk shade
        "p": (251, 146, 60, 255),    # Terracotta pot highlight
        "P": (234, 88, 12, 255),     # Terracotta pot mid
        "r": (174, 62, 18, 255),     # Terracotta pot shadow
        "E": (23, 20, 40, 255),      # Cute dark eye
        "Q": (255, 255, 255, 255),   # Eye sparkle
        "k": (253, 164, 175, 255),   # Rosy cheeks
    }

    rows = [
        "................................",
        "................................",
        "...........OOOOOOO..............",
        ".........OOhhLLfLLOO............",
        ".......OOhhLLLLFFLLGOO..........",
        ".....OOhhLLLLLLLLGGGGDOO........",
        "....OhhLLfLLLLLGGGGGGGDOOO......",
        "...OhLLLLFFLLLLGGGGGGhLLGOO.....",
        "...OLLLLLLLGGGGGGDGGLLfLLGOO....",
        "..OLLfLLGGGGGGDDDDGLLLFFLLGDO...",
        "..OLLFLLGGGGGDDDOOGGLLLLGGDDO...",
        "...OGGGGGGGDDDOO..OOGGGGDDDDO...",
        "....OOGGGDDDOO.OttO.OODDDDOO....",
        "......OOOOOO...OtTO...OOOO......",
        "..............OtmTO.............",
        "..............OtTO..............",
        ".............OtmTO..............",
        ".............OtTmO..............",
        "............OtmTTO..............",
        "........OOOOOOTTOOOOOO..........",
        ".......OppppppPPPPPPrrO.........",
        "......OpppPPPPPPPPPrrrO.........",
        ".......OOppPPPPPPPPPrrO.........",
        ".......OppPPQE PPPQEPrO.........".replace(" ", ""),
        ".......OppPPEE PPPPEPrO.........".replace(" ", ""),
        ".......OppPPkk PPOOPPrrO........".replace(" ", ""),
        "........OppPPPPPPPPrrO..........",
        "........OOppPPPPPPrrOO..........",
        ".........OOrrrrrrrrOO...........",
        "...........OOOOOOOO.............",
        "................................",
        "................................",
    ]
    rows[22] = ".......OOpPPPPPPPPPrrOO........."
    rows[23] = ".......OppPPQEPPPQEPrrO........."
    rows[24] = ".......OppPPEEPPPPEEPrO........."
    rows[25] = ".......OppPPkkOOPPkkPrO........."
    rows[26] = "........OppPPPPPPPPrrO.........."
    rows[27] = "........OOppPPPPPPrrOO.........."
    rows[28] = ".........OOrrrrrrrrOO..........."
    rows[29] = "...........OOOOOOOO............."
    return _render_grid(rows, palette, out_path)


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

    for label, fn in (
        ("shield-pal", craft_shield_pal),
        ("coffee-mug", craft_coffee_mug),
        ("potion-flask", craft_potion_flask),
        ("bonsai-bot", craft_bonsai_bot),
    ):
        dest = repo_root / f"assets/avatars/gallery/{label}.png"
        sprites.append((label, fn(dest)))
        print(f"Crafted hand-authored 32x32 sprite -> {dest.relative_to(repo_root)}")

    if contact_sheet is not None:
        build_contact_sheet(sprites, contact_sheet)
        print(f"Contact sheet written -> {contact_sheet}")


def craft_blazing_rust(out_path: Path) -> Image.Image:
    """Hand-craft a cute 32x32 Gurren Lagann-inspired Blazing Rust mecha-drill mascot."""
    palette: dict[str, tuple[int, int, int, int]] = {
        ".": (0, 0, 0, 0),
        "O": (24, 18, 38, 255),      # Closed dark navy outline
        "Y": (254, 240, 138, 255),   # Bright golden drill highlight
        "y": (250, 204, 21, 255),    # Mid golden drill
        "b": (180, 83, 9, 255),      # Bronze-rust spiral shadow
        "f": (251, 146, 60, 255),    # Fiery orange highlight
        "r": (239, 68, 68, 255),     # Bright blazing crimson
        "R": (194, 65, 36, 255),     # Blazing rust-red armor
        "d": (127, 29, 29, 255),     # Deep rust armor shadow
        "v": (255, 87, 34, 255),     # Bright Kamina-style visor
        "V": (220, 38, 38, 255),     # Crimson visor shade
        "s": (255, 255, 255, 255),   # Crisp white glint / grin
        "c": (103, 232, 249, 255),   # Spiral energy cyan spark
        "m": (148, 163, 184, 255),   # Silver-steel ear vents
        "M": (71, 85, 105, 255),     # Dark steel vent shadow
    }

    rows = [
        "................................",
        "...............OO...............",
        "..............OYYO..............",
        "..............ObyO..............",
        ".............OYYYYO.............",
        ".............ObyybO.............",
        "............OYYyyYYO............",
        "............ObyyyybO............",
        "...........OYYYYYYYYO...........",
        ".........OOObbyyybbbOOO.........",
        ".......OOffrrrRRRRdddMOO........",
        "......OfrrrRRROccORRRddMO.......",
        ".....OfrrrRRRRRRRRRRRdddO.......",
        "....OOfrrrRRRRRRRRRRRdddOO......",
        ".OOOOOOOOOOOOOOOOOOOOOOOOOOOOOO.",
        "OvvssvvvVVvvvvOOVvvvVVvvvssvvvO.",
        ".OOvvvsvvVVvvvOOvvvVVvvsvvvvOO..",
        "...OOvvvVVvvvOOOOvvvVVvvvOOO....",
        "....OOvvvVVvvORROvvVVvvvOO......",
        ".....OOvVVvvORRRROvvVVvOO.......",
        "......OOVVOORRRRRROOVVOO........",
        "....OfrOOOOrrRRRRrrOOOOrdOO.....",
        "....OfrrRRRRRRrrrRRRRRRddMO.....",
        ".....OfrrRRRRRRRRRRRRRRddO......",
        ".....OfrrRROsssssssORRRddO......",
        ".....OfrrRROsMMMMMsORRRddO......",
        "......OrrrRROOOOOOORRRddO.......",
        ".......OrrrrRRRRRRRRdddO........",
        ".......OObbbOORRRROObbbO........",
        "........OObbbOOOOObbbOO.........",
        "..........OOO.....OOO...........",
        "................................",
    ]
    # Crisp 7-wide toothy grin with neat center smile line & symmetric boots
    rows[24] = ".....OfrrRROsssssssORRRddO......"
    rows[25] = ".....OfrrRROsssssssORRRddO......"
    rows[28] = ".......OObbbOORRRROObbbO........"
    return _render_grid(rows, palette, out_path)


craft_drill_haven = craft_blazing_rust


def run_craft_gallery(repo_root: Path, contact_sheet: Path | None) -> None:
    gallery_dir = repo_root / "assets/avatars/gallery"
    for label, fn in (
        ("shield-pal", craft_shield_pal),
        ("coffee-mug", craft_coffee_mug),
        ("potion-flask", craft_potion_flask),
        ("bonsai-bot", craft_bonsai_bot),
    ):
        dest = gallery_dir / f"{label}.png"
        fn(dest)
        print(f"Crafted hand-authored 32x32 sprite -> {dest.relative_to(repo_root)}")

    drill_dest = repo_root / "assets/avatars/drill-haven.png"
    craft_drill_haven(drill_dest)
    print(f"Crafted hand-authored 32x32 sprite -> {drill_dest.relative_to(repo_root)}")

    if contact_sheet is not None:
        all_pngs = sorted((repo_root / "assets/avatars").rglob("*.png"))
        sprites = [(p.stem, Image.open(p).convert("RGBA")) for p in all_pngs]
        build_contact_sheet(sprites, contact_sheet, scale=5)
        print(f"Contact sheet written ({len(sprites)} sprites) -> {contact_sheet}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Pixelize sprites into crisp 32x32 RGBA avatars.")
    parser.add_argument("--input", type=Path, help="Single source image path")
    parser.add_argument("--output", type=Path, help="Single output PNG path")
    parser.add_argument("--size", type=int, default=32, help="Target square pixel grid size (default: 32)")
    parser.add_argument("--tolerance", type=float, default=42.0, help="Corner background flood-fill color tolerance")
    parser.add_argument("--colors", type=int, default=28, help="Palette size for quantization (default: 28)")
    parser.add_argument("--batch-from", type=Path, help="Directory with generated avatar_*.jpg/png files")
    parser.add_argument("--craft-gallery", action="store_true", help="Generate all 4 hand-crafted gallery sprites")
    parser.add_argument("--contact-sheet", type=Path, help="Optional preview contact sheet PNG path")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent

    if args.craft_gallery:
        run_craft_gallery(repo_root, args.contact_sheet)
    elif args.batch_from:
        run_batch(args.batch_from, repo_root, args.contact_sheet)
    elif args.input and args.output:
        pixelize_image(args.input, args.output, size=args.size, tolerance=args.tolerance, colors=args.colors)
        print(f"Saved {args.size}x{args.size} pixel avatar to {args.output}")
    else:
        parser.error("Provide --craft-gallery, --batch-from, or (--input and --output).")


if __name__ == "__main__":
    main()

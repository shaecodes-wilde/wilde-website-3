from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageFilter


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "assets" / "terrain-source"
OUTPUT = ROOT / "public" / "images" / "terrain"


def cover_crop(image: Image.Image, size: tuple[int, int], position_x: float = 0.5) -> Image.Image:
    target_w, target_h = size
    scale = max(target_w / image.width, target_h / image.height)
    resized = image.resize(
        (round(image.width * scale), round(image.height * scale)),
        Image.Resampling.LANCZOS,
    )
    overflow_x = max(resized.width - target_w, 0)
    overflow_y = max(resized.height - target_h, 0)
    left = round(overflow_x * position_x)
    top = round(overflow_y * 0.5)
    return resized.crop((left, top, left + target_w, top + target_h))


def prepare_mobile_hero_reference() -> Path:
    hero = Image.open(SOURCE / "hero-seam-source.png").convert("RGB")
    # Mirrors the locked mobile hero CSS: cover at 54% center in a 390 x 844 viewport.
    mobile = cover_crop(hero, (390, 844), position_x=0.54)
    path = SOURCE / "hero-mobile-seam-reference.png"
    mobile.save(path, "PNG", optimize=True)
    return path


def feather_overlap(previous: Image.Image, current: Image.Image, ratio: float = 0.15) -> Image.Image:
    current = current.convert("RGB")
    previous = previous.convert("RGB")
    overlap = max(48, round(current.height * ratio))

    scale = current.width / previous.width
    previous = previous.resize(
        (current.width, max(overlap, round(previous.height * scale))),
        Image.Resampling.LANCZOS,
    )
    seam = previous.crop((0, previous.height - overlap, current.width, previous.height))
    base = current.crop((0, 0, current.width, overlap))

    # Keep the inherited terrain dominant through most of the overlap, then
    # feather into the generated continuation before the overlap ends.
    mask = Image.new("L", (1, overlap))
    pixels = mask.load()
    hold = round(overlap * 0.66)
    for y in range(overlap):
        if y <= hold:
            alpha = 255
        else:
            alpha = round(255 * (1 - (y - hold) / max(overlap - hold - 1, 1)))
        pixels[0, y] = max(0, min(255, alpha))
    mask = mask.resize((current.width, overlap)).filter(ImageFilter.GaussianBlur(radius=2.5))

    blended = Image.composite(seam, base, mask)
    result = current.copy()
    result.paste(blended, (0, 0))
    return result


def feather_edge(previous: Image.Image, current: Image.Image, ratio: float = 0.12) -> Image.Image:
    """Match the shared edge without flattening the current panel's contours.

    The old implementation blended a stretched copy of the hero's final row
    over the panel. Although row zero matched, that produced a soft horizontal
    shelf. Here we apply the edge's per-column colour correction to the real
    panel pixels and fade that correction out, preserving all dune geometry.
    """
    current = current.convert("RGB")
    previous = previous.convert("RGB")
    overlap = max(64, round(current.height * ratio))

    scale = current.width / previous.width
    previous = previous.resize(
        (current.width, max(1, round(previous.height * scale))),
        Image.Resampling.LANCZOS,
    )
    edge = previous.crop((0, previous.height - 1, current.width, previous.height))
    edge_pixels = edge.load()
    current_pixels = current.load()
    top_pixels = [current_pixels[x, 0] for x in range(current.width)]

    blended = current.crop((0, 0, current.width, overlap))
    blended_pixels = blended.load()
    for y in range(overlap):
        progress = y / max(overlap - 1, 1)
        strength = (1 - progress) ** 2
        for x in range(current.width):
            source = current_pixels[x, y]
            target = edge_pixels[x, 0]
            origin = top_pixels[x]
            blended_pixels[x, y] = tuple(
                max(0, min(255, round(source[channel] + (target[channel] - origin[channel]) * strength)))
                for channel in range(3)
            )

    result = current.copy()
    result.paste(blended, (0, 0))
    return result


def resize_width(image: Image.Image, width: int) -> Image.Image:
    height = round(image.height * width / image.width)
    return image.resize((width, height), Image.Resampling.LANCZOS)


def save_formats(image: Image.Image, stem: str, width: int) -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    responsive = resize_width(image.convert("RGB"), width)
    responsive.save(OUTPUT / f"{stem}.avif", "AVIF", quality=52, speed=6)
    responsive.save(OUTPUT / f"{stem}.webp", "WEBP", quality=74, method=6)


def build_assets() -> None:
    desktop_sources = [
        SOURCE / "capabilities-central-ridge-v3.png",
        SOURCE / "method-proof-desktop.png",
        SOURCE / "contact-desktop.png",
    ]
    mobile_sources = [
        SOURCE / "capabilities-mobile.png",
        SOURCE / "method-proof-mobile.png",
        SOURCE / "contact-mobile.png",
    ]
    missing = [path for path in desktop_sources + mobile_sources if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing terrain sources: " + ", ".join(str(path) for path in missing))

    hero_desktop = Image.open(SOURCE / "hero-seam-source.png")
    hero_mobile = Image.open(prepare_mobile_hero_reference())

    desktop: list[Image.Image] = []
    previous = hero_desktop
    for index, path in enumerate(desktop_sources, start=1):
        source_panel = Image.open(path)
        if index == 1:
            source_panel = source_panel.crop((0, 124, source_panel.width, source_panel.height))
        panel = feather_edge(previous, source_panel) if index == 1 else feather_overlap(previous, source_panel)
        panel.save(SOURCE / f"panel-{index}-desktop-final.png", "PNG", optimize=True)
        desktop.append(panel)
        previous = panel

    mobile: list[Image.Image] = []
    previous = hero_mobile
    for index, path in enumerate(mobile_sources, start=1):
        panel = feather_edge(previous, Image.open(path)) if index == 1 else feather_overlap(previous, Image.open(path))
        panel.save(SOURCE / f"panel-{index}-mobile-final.png", "PNG", optimize=True)
        mobile.append(panel)
        previous = panel

    stems = ["capabilities", "method-proof", "contact"]
    for stem, panel in zip(stems, desktop):
        save_formats(panel, f"{stem}-desktop", 1920)
    for stem, panel in zip(stems, mobile):
        save_formats(panel, f"{stem}-mobile", 960)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mobile-reference", action="store_true")
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    if args.mobile_reference:
        print(prepare_mobile_hero_reference())
    if args.build:
        build_assets()


if __name__ == "__main__":
    main()

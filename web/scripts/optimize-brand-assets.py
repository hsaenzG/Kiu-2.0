"""Optimiza los assets de marca de Kiu para la web.

Fuente de verdad: la boveda de Obsidian (Projects/Kiu-2.0/Branding/assets/*.png).
Salida: web/public/assets/brand/ (WebP con transparencia + favicons PNG).

Uso (requiere Pillow):
    python web/scripts/optimize-brand-assets.py "<ruta a Branding/assets>"
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "public" / "assets" / "brand"

# (archivo fuente, nombre base, anchos de salida)
WEBP_JOBS = [
    ("kiu-avatar-v2.png", "kiu-avatar", (96, 192, 384)),
    ("kiu-hero-v2.png", "kiu-hero", (800, 1200)),
    ("kiu-companion-v2.png", "kiu-companion", (520, 800)),
    ("kiu-brand-mark-v2.png", "kiu-brand-mark", (256, 512)),
]

# A 16-32 px el arco de nodos del avatar desaparece y el quetzal queda pequeno.
# Para tamanos chicos se usa un recorte ajustado al pajaro (sin el arco): se lee mejor.
COMPACT_BOX = (150, 250, 1100, 1200)  # sobre el avatar de 1254 x 1254
COMPACT_WIDTHS = (72, 144)  # avatar del chat (36 px css, 1x y 2x)

# Favicons de 16 a 48 px usan el recorte; el icono de Apple (180 px) usa el avatar completo.
FAVICON_COMPACT = {"favicon-16.png": 16, "favicon-32.png": 32, "favicon-48.png": 48}
FAVICON_FULL = {"apple-touch-icon.png": 180}


def resize(im: Image.Image, width: int) -> Image.Image:
    height = round(im.height * width / im.width)
    return im.resize((width, height), Image.Resampling.LANCZOS)


def main(src: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    for filename, base, widths in WEBP_JOBS:
        im = Image.open(src / filename).convert("RGBA")
        for width in widths:
            target = OUT / f"{base}-{width}.webp"
            resize(im, width).save(target, "WEBP", quality=88, method=6)
            print(f"{target.name}: {target.stat().st_size // 1024} KB")

    avatar = Image.open(src / "kiu-avatar-v2.png").convert("RGBA")
    compact = avatar.crop(COMPACT_BOX)

    for width in COMPACT_WIDTHS:
        target = OUT / f"kiu-avatar-compact-{width}.webp"
        resize(compact, width).save(target, "WEBP", quality=90, method=6)
        print(f"{target.name}: {target.stat().st_size // 1024 or '<1'} KB")

    for source, icons in ((compact, FAVICON_COMPACT), (avatar, FAVICON_FULL)):
        for filename, size in icons.items():
            target = OUT / filename
            resize(source, size).save(target, "PNG", optimize=True)
            print(f"{target.name}: {target.stat().st_size // 1024 or '<1'} KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser())

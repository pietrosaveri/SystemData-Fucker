#!/usr/bin/env python3
"""Convert floppy.png into a macOS .icns icon for SystemDataFinder.

Usage:
    python3 make_icon.py [output.icns]

Requires Pillow (pip install pillow) and macOS iconutil (built-in).
"""

import os
import subprocess
import sys
import tempfile

SOURCE_PNG = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "logo.png"
)


def _ensure_pillow():
    try:
        from PIL import Image
        return Image
    except ImportError:
        print("Installing Pillow…")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "pillow", "-q"]
        )
        from PIL import Image
        return Image


def make_icon_image(size):
    Image = _ensure_pillow()
    from PIL import ImageDraw

    # Transparent canvas
    base = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)

    # Background sizing
    pad = size // 10
    radius = size // 4
    border_width = max(2, size // 40)

    # White rounded square with black outline
    draw.rounded_rectangle(
        [pad, pad, size - pad, size - pad],
        radius=radius,
        fill=(255, 255, 255, 255),
        outline=(0, 0, 0, 255),
        width=border_width,
    )

    # Load floppy artwork exactly as-is
    floppy_src = Image.open(SOURCE_PNG).convert("RGBA")

    # Scale floppy
    inner = int(size * 0.58)
    floppy = floppy_src.resize((inner, inner), Image.LANCZOS)

    # Center it
    offset = (size - inner) // 2
    base.paste(floppy, (offset, offset), floppy)

    return base


def build_icns(output_path: str) -> None:
    sizes = [16, 32, 128, 256, 512]

    with tempfile.TemporaryDirectory() as tmp:
        iconset = os.path.join(tmp, "app_icon.iconset")
        os.makedirs(iconset)

        for s in sizes:
            img1x = make_icon_image(s)
            img2x = make_icon_image(s * 2)

            img1x.save(
                os.path.join(iconset, f"icon_{s}x{s}.png")
            )
            img2x.save(
                os.path.join(iconset, f"icon_{s}x{s}@2x.png")
            )

        subprocess.run(
            [
                "iconutil",
                "-c",
                "icns",
                iconset,
                "-o",
                output_path,
            ],
            check=True,
        )

    print(f"Icon saved → {output_path}")


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "app_icon.icns"
    build_icns(out)

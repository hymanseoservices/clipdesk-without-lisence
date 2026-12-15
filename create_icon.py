import os as _os, sys as _sys
# PRESERVE_CUSTOM_ICO: keep bundled custom CD brand icon if present
if _os.path.isfile('clipdesk.ico') and _os.path.getsize('clipdesk.ico') > 4000:
    print('Using custom bundled clipdesk.ico')
    _sys.exit(0)

#!/usr/bin/env python3
"""Generates a crisp custom multi-size clipdesk.ico (no default Python icon!)."""
from PIL import Image, ImageDraw

def build_icon(out_path: str = "clipdesk.ico") -> None:
    sizes = [256, 128, 64, 48, 32, 16]
    base = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    draw = ImageDraw.Draw(base)
    draw.rounded_rectangle([16, 16, 240, 240], radius=52, fill=(29, 78, 216, 255))
    draw.rounded_rectangle([24, 24, 232, 232], radius=46, outline=(96, 165, 250, 180), width=4)
    draw.rounded_rectangle([108, 64, 148, 142], radius=10, fill=(255, 255, 255, 255))
    draw.polygon([(74, 128), (182, 128), (128, 186)], fill=(255, 255, 255, 255))
    draw.rounded_rectangle([68, 194, 188, 214], radius=10, fill=(34, 197, 94, 255))
    base.save(out_path, format="ICO", sizes=[(s, s) for s in sizes])
    print(f"Generated custom icon: {out_path}")

if __name__ == "__main__":
    build_icon()

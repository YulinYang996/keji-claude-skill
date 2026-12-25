#!/usr/bin/env python3
"""
Reusable dark-stage drifting watermark backdrop generator for the 科技claude skill.
Default brand lock: solid bold "Juer" + hollow outlined "ORIGINAL" on deep matte charcoal
with subtle centered radial glow, odd rows drifting left and even rows drifting right.
"""

import argparse
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


FONT_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "/System/Library/Fonts/HelveticaNeue.ttc",
    "/System/Library/Fonts/SFNS.ttf",
    "/Library/Fonts/Arial Bold.ttf",
]


def load_font(size: int, font_path: str | None = None) -> ImageFont.FreeTypeFont:
    chosen = font_path or next((p for p in FONT_CANDIDATES if Path(p).exists()), None)
    if not chosen:
        raise RuntimeError("No bold sans-serif font found; pass --font explicitly.")
    if chosen.endswith(".ttc"):
        return ImageFont.truetype(chosen, size, index=1)
    return ImageFont.truetype(chosen, size)


def make_base_bg(w: int, h: int) -> Image.Image:
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w * 0.5, h * 0.48
    dist = np.sqrt(((xx - cx) / (w * 0.55)) ** 2 + ((yy - cy) / (h * 0.65)) ** 2)
    glow = np.clip(1.0 - dist, 0.0, 1.0) ** 1.8
    r = np.clip(11 + glow * 10, 0, 255).astype(np.uint8)
    g = np.clip(11 + glow * 11, 0, 255).astype(np.uint8)
    b = np.clip(14 + glow * 15, 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB").convert("RGBA")


def render_bg(
    out_path: Path,
    width: int = 1920,
    height: int = 1080,
    fps: int = 30,
    duration: float = 10.0,
    speed: float = 36.0,
    text_solid: str = "Juer",
    text_outline: str = "ORIGINAL",
    font_size: int | None = None,
    font_path: str | None = None,
) -> None:
    scale = min(width / 1920.0, height / 1080.0)
    fsize = font_size or max(48, int(round(128 * (height / 1080.0 if width >= height else width / 1080.0))))
    font = load_font(fsize, font_path)
    base_bg = make_base_bg(width, height)

    dummy = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w_solid = int(dummy.textlength(text_solid, font=font))
    w_outline = int(dummy.textlength(text_outline, font=font))
    gap1 = max(24, int(round(fsize * 0.44)))
    gap2 = max(28, int(round(fsize * 0.50)))
    tile_w = w_solid + gap1 + w_outline + gap2
    row_pitch = int(round(fsize * 1.44))
    row_h = int(round(fsize * 1.36))
    stroke_w = max(2, int(round(2 * max(1.0, scale))))

    strip_w = tile_w * math.ceil((width + tile_w * 2) / tile_w)
    row_strip = Image.new("RGBA", (strip_w, row_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(row_strip)
    x = 0
    while x < strip_w:
        d.text((x, int(fsize * 0.09)), text_solid, font=font, fill=(255, 255, 255, 13))
        d.text(
            (x + w_solid + gap1, int(fsize * 0.09)),
            text_outline,
            font=font,
            fill=(0, 0, 0, 0),
            stroke_width=stroke_w,
            stroke_fill=(255, 255, 255, 18),
        )
        x += tile_w

    n_rows = math.ceil((height + row_pitch) / row_pitch)
    row_ys = [-int(fsize * 0.16) + i * row_pitch for i in range(n_rows)]
    stagger = [0.0, 0.45, 0.15, 0.62, 0.30, 0.78, 0.22, 0.55, 0.08, 0.70, 0.38, 0.85]
    init_offsets = [int(tile_w * stagger[i % len(stagger)]) for i in range(n_rows)]

    n_frames = max(1, int(round(fps * duration)))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for f_idx in range(n_frames):
            t = f_idx / fps
            canvas = base_bg.copy()
            for r_idx, ry in enumerate(row_ys):
                direction = -1 if (r_idx % 2 == 0) else 1
                shift = (init_offsets[r_idx] + direction * speed * t) % tile_w
                src_x = int(round((tile_w - shift) % tile_w))
                crop_row = row_strip.crop((src_x, 0, src_x + width, row_h))
                canvas.alpha_composite(crop_row, dest=(0, ry))
            canvas.convert("RGB").save(tmp_dir / f"f_{f_idx:05d}.png")

        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-framerate", str(fps),
                "-i", str(tmp_dir / "f_%05d.png"),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-movflags", "+faststart",
                str(out_path),
            ],
            check=True,
        )


def main() -> None:
    p = argparse.ArgumentParser(description="Render Juer ORIGINAL drifting dark-stage backdrop")
    p.add_argument("--out", required=True, help="Output MP4 path")
    p.add_argument("--width", type=int, default=1920)
    p.add_argument("--height", type=int, default=1080)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--duration", type=float, default=10.0)
    p.add_argument("--speed", type=float, default=36.0, help="Horizontal drift px/sec (36 for 16:9, 30 for 9:16)")
    p.add_argument("--text-solid", default="Juer")
    p.add_argument("--text-outline", default="ORIGINAL")
    p.add_argument("--font-size", type=int, default=None)
    p.add_argument("--font", default=None)
    args = p.parse_args()
    render_bg(
        out_path=Path(args.out),
        width=args.width,
        height=args.height,
        fps=args.fps,
        duration=args.duration,
        speed=args.speed,
        text_solid=args.text_solid,
        text_outline=args.text_outline,
        font_size=args.font_size,
        font_path=args.font,
    )
    print(f"OK: {args.out}")


if __name__ == "__main__":
    main()

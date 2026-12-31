#!/usr/bin/env python3
"""Render assets/screenshot-flake-check.png from real `nix flake check` output.

Usage:
    nix shell --impure --expr \\
      'with import <nixpkgs> {}; python3.withPackages (ps: [ ps.pillow ])' \\
      -c python3 scripts/make-screenshots.py [captured-output.txt]

If a captured-output file is given, render from it; otherwise run
`nix flake check` in the repo root and capture its combined output.
Store paths in the output are trimmed (``/nix/store/<hash>-`` -> ``.../``)
so the image carries no store-path spam.
"""

import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "screenshot-flake-check.png"
TITLE = "lucy — nixweave"
PROMPT_CMD = "nix flake check"

BG = (24, 24, 37)
TITLE_BG = (49, 50, 68)
FG = (205, 214, 244)
DIM = (147, 153, 178)
GREEN = (166, 227, 161)
RED, YELLOW, TRAFFIC_GREEN = (243, 139, 168), (249, 226, 175), (166, 227, 161)

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
STORE_RE = re.compile(r"/nix/store/[a-z0-9]+-")


def font_path(bold=False):
    query = "DejaVuSansMono:bold" if bold else "DejaVuSansMono"
    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{file}", query], text=True
        ).strip()
    except Exception:
        out = ""
    if out and Path(out).exists():
        return out
    for cand in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ):
        if Path(cand).exists():
            return cand
    raise SystemExit(f"DejaVuSansMono not found via fc-match ({query!r})")


def capture():
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).read_text()
    result = subprocess.run(
        ["nix", "flake", "check"],
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout)
        raise SystemExit(f"nix flake check failed with exit code {result.returncode}")
    return result.stdout


def clean_lines(text):
    lines = []
    for raw in ANSI_RE.sub("", text).splitlines():
        line = raw.rstrip()
        if not line.strip() or line.startswith("warning: Git tree"):
            continue
        lines.append(STORE_RE.sub(".../", line))
    if not lines:
        raise SystemExit("no output captured from nix flake check")
    return lines


def main():
    lines = clean_lines(capture())
    font_size = 22
    font = ImageFont.truetype(font_path(), font_size)
    bold = ImageFont.truetype(font_path(bold=True), font_size)
    title_font = ImageFont.truetype(font_path(bold=True), 20)

    prompt = f"$ {PROMPT_CMD}"
    all_text = [prompt] + lines
    padding = 32
    title_h = 48
    line_h = int(font_size * 1.5)

    tmp = Image.new("RGB", (10, 10))
    d = ImageDraw.Draw(tmp)
    text_w = max(d.textlength(t, font=font) for t in all_text)
    width = int(text_w + 2 * padding)
    height = title_h + padding + line_h * len(all_text) + padding // 2

    img = Image.new("RGB", (width, height), BG)
    draw = ImageDraw.Draw(img)

    # Title bar with traffic lights and centered title.
    draw.rectangle([0, 0, width, title_h], fill=TITLE_BG)
    for i, color in enumerate((RED, YELLOW, TRAFFIC_GREEN)):
        cx = 24 + i * 28
        cy = title_h // 2
        r = 7
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=color)
    tw = draw.textlength(TITLE, font=title_font)
    draw.text(((width - tw) / 2, title_h / 2 - 10), TITLE, font=title_font, fill=FG)

    y = title_h + padding
    # Prompt line: "$" in green, command in normal fg.
    draw.text((padding, y), "$ ", font=bold, fill=GREEN)
    x_cmd = padding + draw.textlength("$ ", font=bold)
    draw.text((x_cmd, y), PROMPT_CMD, font=font, fill=FG)
    y += line_h

    for line in lines:
        if line.strip() == "all checks passed!":
            draw.text((padding, y), line, font=bold, fill=GREEN)
        elif line.startswith(("building ", "derivation evaluated")):
            draw.text((padding, y), line, font=font, fill=DIM)
        else:
            draw.text((padding, y), line, font=font, fill=FG)
        y += line_h

    OUT.parent.mkdir(parents=True, exist_ok=True)
    img.save(OUT)
    print(f"wrote {OUT} ({img.width}x{img.height}, {OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

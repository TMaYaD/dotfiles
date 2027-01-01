#!/usr/bin/env python3
"""Take a picture of every static screen of a design, at twice its size.

    python3 shoot.py <design-folder> [screen ...]

Reads <design-folder>/source/canvas.json for the sizes and
<design-folder>/screens/html/*.html for the screens; writes
<design-folder>/screens/<screen>.png. With names, only those screens.
Needs the network: the fonts come from Google Fonts.
"""
import json
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BROWSER = "/Applications/Helium.app/Contents/MacOS/Helium"
SCALE = 2
WORKERS = 8
TIMEOUT_SECONDS = 90


def png_size(path):
    with open(path, "rb") as f:
        return struct.unpack(">II", f.read(24)[16:24])


def shoot(design, name, width, height):
    html = design / "screens" / "html" / f"{name}.html"
    if not html.is_file():
        return f"{name}: no {html}"
    png = design / "screens" / f"{name}.png"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        # Written beside the profile first, so a failure leaves the old picture alone.
        shot = Path(work) / "shot.png"
        try:
            subprocess.run(
                [BROWSER, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                 "--no-first-run", "--allow-file-access-from-files",
                 f"--user-data-dir={work}/profile",
                 f"--force-device-scale-factor={SCALE}",
                 "--virtual-time-budget=8000",
                 f"--window-size={width},{height}",
                 f"--screenshot={shot}", html.as_uri()],
                capture_output=True, timeout=TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            return f"{name}: timed out"
        if not shot.is_file():
            return f"{name}: the browser made no picture"
        expected = (width * SCALE, height * SCALE)
        if png_size(shot) != expected:
            return f"{name}: is {png_size(shot)}, expected {expected}"
        png.write_bytes(shot.read_bytes())
    return None


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    design = Path(sys.argv[1]).resolve()
    boards = json.loads((design / "source" / "canvas.json").read_text())["boards"]
    sizes = {file.removesuffix(".dc.html"): (round(b["w"]), round(b["h"]))
             for file, b in boards.items()}
    names = sys.argv[2:] or list(sizes)
    unknown = [n for n in names if n not in sizes]
    if unknown:
        sys.exit(f"not in canvas.json: {' '.join(unknown)}")
    with ThreadPoolExecutor(WORKERS) as pool:
        problems = [p for p in pool.map(lambda n: shoot(design, n, *sizes[n]), names) if p]
    print(f"{len(names) - len(problems)} of {len(names)} pictures in {design / 'screens'}")
    if problems:
        sys.exit("\n".join(problems))


if __name__ == "__main__":
    main()

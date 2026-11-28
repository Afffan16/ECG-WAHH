"""Generate every image in HARDWARE/images as SVG, plus PNG copies rendered with headless Edge/Chrome.

usage (from WAHHECG/HARDWARE, any Python 3.9+, no packages needed):
    python tools\\make_images.py            SVG + PNG
    python tools\\make_images.py --no-png   SVG only

The pin positions in the wiring images and the circuit diagram come from parts.py, and the
connections from wiring.py, which match the pin map in HARDWARE/README.md.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import components  # noqa: E402
import screens  # noqa: E402
import wiring  # noqa: E402

HW = Path(__file__).resolve().parents[1]
IMG = HW / "images"
BROWSERS = (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "msedge", "google-chrome", "chromium", "chrome")


def find_browser():
    for b in BROWSERS:
        path = shutil.which(b) or (b if Path(b).exists() else None)
        if path:
            return path
    return None


def render_png(browser, svg, profile, scale=2):
    """Screenshot the SVG with a headless browser. profile: a private, temporary user-data
    folder, so the render never attaches to (or waits for) a browser window you have open."""
    head = svg.read_text(encoding="utf-8")[:300]
    w, h = (int(v) for v in re.search(r'width="(\d+)" height="(\d+)"', head).groups())
    png = svg.with_suffix(".png")
    png.unlink(missing_ok=True)
    proc = subprocess.Popen([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                             "--no-default-browser-check", f"--user-data-dir={profile}",
                             f"--force-device-scale-factor={scale}", f"--window-size={w},{h}",
                             f"--screenshot={png}", svg.resolve().as_uri()],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Headless Edge sometimes keeps running after it has written the file, so wait for
    # the PNG itself, then end the whole process tree.
    deadline = time.time() + 90
    last_size = -1
    while time.time() < deadline:
        if png.exists():
            size = png.stat().st_size
            if size > 0 and size == last_size:
                break
            last_size = size
        elif proc.poll() is not None:
            break
        time.sleep(0.4)
    if proc.poll() is None:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            proc.kill()
        proc.wait(timeout=30)
    if not png.exists() or png.stat().st_size == 0:
        raise RuntimeError(f"browser did not write {png.name}")
    return png


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-png", action="store_true")
    ap.add_argument("--only", help="regenerate only images whose name contains this text")
    args = ap.parse_args()

    jobs = [(IMG / "components" / f"{name}.svg", fn) for name, fn in components.ALL]
    jobs += [(IMG / "wiring" / f"{name}.svg", fn) for name, fn in wiring.ALL]
    jobs += [(IMG / "wiring" / "07_electrode_placement.svg", components.electrode_placement),
             (IMG / "block_diagram.svg", wiring.block_diagram),
             (IMG / "circuit_diagram.svg", wiring.circuit_diagram),
             (IMG / "oled_screens.svg", screens.oled_screens)]
    if args.only:
        jobs = [(p, f) for p, f in jobs if args.only in p.name]

    browser = None if args.no_png else find_browser()
    if not args.no_png and browser is None:
        print("No Edge or Chrome found: writing SVG only.")
    profile = tempfile.mkdtemp(prefix="wahhecg-render-")
    try:
        for path, fn in jobs:
            fn(path)
            line = f"{path.relative_to(HW)}"
            if browser:
                render_png(browser, path, profile)
                line += " + .png"
            print(line)
    finally:
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()

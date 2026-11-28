#!/usr/bin/env python3
"""
Generate 10-second vertical (720x1280, 9:16) promo videos from products.json.

For each product:
  - product photo fullscreen with a slow zoom-in (Ken Burns style)
  - hook text at the top for the first ~3.5 s
  - dark band at the bottom with product name + price
  - "Cek keranjang kuning" end text (last ~4 s)

If a product has no usable photo, a clean branded gradient card is rendered
instead (never a fake/AI product photo).

Only ffmpeg + Python stdlib are used, so the script runs unchanged on
GitHub-hosted Ubuntu runners (ubuntu-latest ships ffmpeg + DejaVu fonts).

Usage:
  python3 scripts/generate_videos.py [--date YYYY-MM-DD] [--limit N] [--force]
"""
import argparse
import datetime
import json
import os
import subprocess
import sys
import textwrap
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRODUCTS_JSON = os.path.join(ROOT, "products.json")
OUTPUT_ROOT = os.path.join(ROOT, "output", "videos")

WIDTH, HEIGHT = 720, 1280
DURATION = 10
FPS = 25

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def fontfile_opt():
    """':fontfile=...' fragment if DejaVu Bold exists, else '' (ffmpeg default)."""
    return ":fontfile=" + FONT_BOLD if os.path.exists(FONT_BOLD) else ""


def esc(text):
    """Escape text for ffmpeg drawtext (inside single quotes)."""
    return (
        text.replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace(":", "\\:")
        .replace("%", "\\%")
        .replace(",", "\\,")
    )


def wrap_lines(text, width, max_lines=3):
    """Wrap text to at most max_lines lines; add ellipsis if truncated."""
    lines = textwrap.wrap(text, width=width) or [""]
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip()
        if len(lines[-1]) > 3:
            lines[-1] = lines[-1][:-3].rstrip() + "..."
        else:
            lines[-1] += "..."
    return lines


def build_filter(product, image_path):
    """Build the ffmpeg -vf filterchain for one product."""
    filters = []

    if image_path and os.path.exists(image_path):
        # 1) Cover a 2x canvas (1440x2560), then slow zoom-in crop to 720x1280.
        filters.append(
            "scale=1440:2560:force_original_aspect_ratio=increase:flags=lanczos,"
            "crop=1440:2560"
        )
        filters.append(
            "crop=w='1440-720*n/250':h='2560-1280*n/250':"
            "x='(in_w-out_w)/2':y='(in_h-out_h)/2',"
            "scale=720:1280:flags=lanczos"
        )
    else:
        # No photo: the caller feeds a gradients lavfi source as input,
        # so the filterchain here only adds the text overlays.
        pass

    # 2) Bottom band (two stacked translucent boxes = soft gradient feel).
    filters.append("drawbox=x=0:y=800:w=720:h=480:color=black@0.45:t=fill")
    filters.append("drawbox=x=0:y=1000:w=720:h=280:color=black@0.35:t=fill")

    # 3) Hook text at the top, first ~3.5 s.
    hook = (product.get("hook") or "").strip()
    if hook:
        hook_lines = wrap_lines(hook, width=20, max_lines=3)
        hook_text = "\n".join(hook_lines)
        filters.append(
            "drawtext=text='" + esc(hook_text) + "'"
            ":x=(w-text_w)/2:y=90:fontsize=46"
            ":fontcolor=white:borderw=2:bordercolor=black@0.9"
            + fontfile_opt()
            + ":box=1:boxcolor=black@0.55:boxborderw=18"
            ":enable='between(t,0,3.5)'"
        )

    # 4) Product name (bottom band).
    name = product.get("product_name", "").strip()
    name_lines = wrap_lines(name, width=26, max_lines=3)
    name_text = "\n".join(name_lines)
    n_lines = len(name_lines)
    name_y = 850
    filters.append(
        "drawtext=text='" + esc(name_text) + "'"
        ":x=(w-text_w)/2:y=" + str(name_y) + ":fontsize=38"
        ":fontcolor=white:borderw=2:bordercolor=black@0.9"
        + fontfile_opt()
        + ":line_spacing=8"
    )

    # 5) Price (big, yellow) under the name.
    price_y = name_y + n_lines * 48 + 18
    if product.get("price_max"):
        price_text = "Mulai Rp{:,}".format(product["price"]).replace(",", ".")
    elif product.get("price"):
        price_text = "Rp{:,}".format(product["price"]).replace(",", ".")
    else:
        price_text = product.get("price_display", "")
    filters.append(
        "drawtext=text='" + esc(price_text) + "'"
        ":x=(w-text_w)/2:y=" + str(price_y) + ":fontsize=58"
        ":fontcolor=#FFD60A:borderw=2:bordercolor=black@0.9"
        + fontfile_opt()
    )

    # 6) End CTA (last 4 seconds).
    filters.append(
        "drawtext=text='Cek keranjang kuning!'"
        ":x=(w-text_w)/2:y=1150:fontsize=38"
        ":fontcolor=#FF8A3D:borderw=2:bordercolor=black@0.9"
        + fontfile_opt()
        + ":enable='between(t,6,10)'"
    )

    return ",".join(filters)


def ensure_image(p):
    """Return a local image path for the product.

    Uses the bundled assets/<id> file when present; otherwise downloads the
    product photo from products.json `image_url` (Shopee CDN) into assets/
    so the GitHub Action never needs binary files committed to the repo.
    Returns None when no usable photo is available (gradient fallback).
    """
    if p.get("image_file"):
        cand = os.path.join(ROOT, p["image_file"])
        if os.path.exists(cand) and os.path.getsize(cand) > 0:
            return cand
    url = (p.get("image_url") or "").strip()
    if not url:
        return None
    lower = url.lower()
    ext = ".webp" if ".webp" in lower else ".png" if lower.endswith(".png") else ".jpg"
    assets_dir = os.path.join(ROOT, "assets")
    os.makedirs(assets_dir, exist_ok=True)
    dest = os.path.join(assets_dir, "{:02d}{}".format(p["id"], ext))
    if os.path.exists(dest) and os.path.getsize(dest) > 1024:
        return dest
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as f:
            f.write(resp.read())
        with open(dest, "rb") as f:
            magic = f.read(12)
        ok = (magic[:3] == b"\xff\xd8\xff" or magic[:8] == b"\x89PNG\r\n\x1a\n"
              or magic[:4] == b"RIFF")
        if not ok or os.path.getsize(dest) < 1024:
            os.remove(dest)
            return None
        print(f"[{p['id']:02d}] downloaded photo: {url[:60]}...")
        return dest
    except Exception as e:
        print(f"[{p['id']:02d}] image download failed: {e}")
        if os.path.exists(dest):
            os.remove(dest)
        return None


def manifest_entry(p, fname, has_image):
    return {
        "id": p["id"], "file": fname,
        "product_name": p["product_name"],
        "price": p.get("price"), "price_display": p.get("price_display"),
        "commission_percent": p.get("commission_percent"),
        "product_link": p.get("product_link"),
        "short_link": p.get("short_link"),
        "caption": p.get("caption"), "hashtags": p.get("hashtags"),
        "image": has_image,
    }


def main():
    ap = argparse.ArgumentParser(description="Generate daily Shopee promo videos.")
    ap.add_argument("--date", default=None,
                    help="Batch date YYYY-MM-DD (default: today, local time).")
    ap.add_argument("--limit", type=int, default=None,
                    help="Render only the first N products (for testing).")
    ap.add_argument("--force", action="store_true",
                    help="Re-render even if the output file already exists.")
    args = ap.parse_args()

    date_str = args.date or datetime.date.today().isoformat()
    out_dir = os.path.join(OUTPUT_ROOT, date_str)
    os.makedirs(out_dir, exist_ok=True)

    with open(PRODUCTS_JSON, encoding="utf-8") as f:
        products = json.load(f)
    if args.limit:
        products = products[: args.limit]

    manifest = {"date": date_str, "videos": []}
    failures = []

    for p in products:
        image_path = ensure_image(p)
        fname = "{:02d}-{}.mp4".format(p["id"], p["slug"])
        out_path = os.path.join(out_dir, fname)

        if os.path.exists(out_path) and not args.force:
            print(f"[{p['id']:02d}] skip (exists): {fname}")
            manifest["videos"].append(manifest_entry(p, fname, bool(image_path)))
            continue

        vf = build_filter(p, image_path)
        if image_path:
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-loop", "1", "-i", image_path,
                "-vf", vf,
                "-t", str(DURATION),
                "-r", str(FPS),
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-crf", "23", "-preset", "veryfast",
                "-movflags", "+faststart",
                "-an", out_path,
            ]
        else:
            # Gradient background comes from a lavfi source input.
            cmd = [
                "ffmpeg", "-y", "-loglevel", "error",
                "-f", "lavfi", "-i",
                "gradients=s=720x1280:c0=EE4D2D:c1=7A1F0D:x0=360:y0=0:x1=360:y1=1280",
                "-vf", vf,
                "-t", str(DURATION),
                "-r", str(FPS),
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-crf", "23", "-preset", "veryfast",
                "-movflags", "+faststart",
                "-an", out_path,
            ]
        print(f"[{p['id']:02d}] rendering {fname} "
              f"({'photo' if image_path else 'gradient fallback'}) ...", flush=True)
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"[{p['id']:02d}] FAILED: {r.stderr.strip()[:500]}")
            failures.append(p["id"])
            continue
        size = os.path.getsize(out_path)
        print(f"[{p['id']:02d}] done: {fname} ({size // 1024} KB)")
        manifest["videos"].append(manifest_entry(p, fname, bool(image_path)))

    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print(f"\nDone: {len(manifest['videos'])} videos in {out_dir}")
    if failures:
        print(f"Failures: {failures}")
        sys.exit(1)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Build output/index.html — a self-contained download page (Indonesian) for one
day's batch of videos.

Reads output/videos/<date>/manifest.json and writes:
  - output/index.html            (the page Ardho opens to download the batch)
  - output/videos/<date>/index.html (a per-batch copy)

No external JS/CSS/CDN dependencies. Copy buttons use navigator.clipboard
with a textarea fallback.
"""
import argparse
import datetime
import html
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VIDEOS_ROOT = os.path.join(ROOT, "output", "videos")
OUT_INDEX = os.path.join(ROOT, "output", "index.html")


def esc(s):
    return html.escape(s or "")


def rupiah(n):
    if n is None:
        return ""
    return "Rp{:,}".format(n).replace(",", ".")


def card(v, date_str):
    name = esc(v["product_name"])
    price = esc(v.get("price_display") or rupiah(v.get("price")))
    comm = v.get("commission_percent")
    comm_txt = f"Komisi {comm}%" if comm is not None else "Komisi — cek dashboard"
    link = v.get("short_link") or v.get("product_link") or ""
    caption = esc(v.get("caption") or "")
    hashtags = esc(v.get("hashtags") or "")
    caption_full = (v.get("caption") or "") + ("\n" + (v.get("hashtags") or "") if v.get("hashtags") else "")
    video_src = f"videos/{date_str}/{esc(v['file'])}"
    img_note = "Foto produk asli" if v.get("image") else "Kartu gradient (tanpa foto produk)"
    return f"""
  <article class="card">
    <div class="vid"><video src="{video_src}" controls preload="metadata" playsinline></video></div>
    <div class="body">
      <h2>{v['id']:02d}. {name}</h2>
      <p class="meta"><b>{price}</b> &middot; {esc(comm_txt)} &middot; {esc(img_note)}</p>
      <a class="btn download" href="{video_src}" download="{esc(v['file'])}">⬇ Download video (MP4, 10 dtk)</a>
      <label>Link affiliate</label>
      <div class="row">
        <input type="text" readonly value="{esc(link)}" onclick="this.select()">
        <button class="btn" onclick="copyText(this, {json.dumps(link)})">Salin link</button>
      </div>
      <label>Caption + hashtag (tempel di Shopee Video)</label>
      <div class="row">
        <textarea readonly rows="4" onclick="this.select()">{caption}
{hashtags}</textarea>
        <button class="btn" onclick="copyText(this, {json.dumps(caption_full)})">Salin caption</button>
      </div>
      <p class="hint">Posting manual dari aplikasi Shopee: upload video &rarr; pasang musik viral di aplikasi &rarr; tempel link di keranjang kuning &rarr; tempel caption di atas.</p>
    </div>
  </article>"""


PAGE = """<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Video Shopee Affiliate — {date}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: system-ui, -apple-system, "Segoe UI", sans-serif; background: #f6f6f6; color: #222; }}
  header {{ background: #ee4d2d; color: #fff; padding: 20px 16px; }}
  header h1 {{ margin: 0 0 6px; font-size: 22px; }}
  header p {{ margin: 0; opacity: .95; font-size: 14px; line-height: 1.5; }}
  main {{ max-width: 760px; margin: 0 auto; padding: 16px; }}
  .card {{ background: #fff; border-radius: 12px; overflow: hidden; margin-bottom: 20px; box-shadow: 0 1px 4px rgba(0,0,0,.12); }}
  .vid video {{ display: block; width: 100%; max-height: 480px; background: #000; }}
  .body {{ padding: 16px; }}
  .body h2 {{ margin: 0 0 6px; font-size: 18px; line-height: 1.35; }}
  .meta {{ margin: 0 0 12px; color: #555; font-size: 14px; }}
  .btn {{ display: inline-block; background: #ee4d2d; color: #fff; border: 0; border-radius: 8px; padding: 10px 14px; font-size: 14px; cursor: pointer; text-decoration: none; }}
  .btn.download {{ display: block; text-align: center; margin-bottom: 14px; font-weight: 600; }}
  label {{ display: block; font-size: 13px; font-weight: 600; margin: 12px 0 6px; color: #444; }}
  .row {{ display: flex; gap: 8px; align-items: flex-start; }}
  .row input, .row textarea {{ flex: 1; min-width: 0; font: inherit; font-size: 13px; padding: 8px; border: 1px solid #ccc; border-radius: 8px; background: #fafafa; }}
  .row textarea {{ resize: vertical; }}
  .hint {{ font-size: 12px; color: #777; line-height: 1.5; margin: 12px 0 0; }}
  footer {{ text-align: center; color: #888; font-size: 12px; padding: 8px 16px 24px; line-height: 1.6; }}
</style>
</head>
<body>
<header>
  <h1>Video Shopee Affiliate — {date}</h1>
  <p>{count} video promo 10 detik (720&times;1280, vertikal). Download semuanya, lalu posting manual dari aplikasi Shopee. Video ini dibuat dari foto produk asli + teks — bukan rekaman unboxing, jadi tetap cek kebenaran harga &amp; klaim sebelum posting.</p>
</header>
<main>
{cards}
</main>
<footer>Dibuat otomatis oleh GitHub Actions setiap hari &plusmn;08:00 WIB. Hanya batch terbaru yang disimpan di repo ini.<br>Video tanpa musik — tambahkan musik viral di aplikasi Shopee saat upload.</footer>
<script>
function copyText(btn, text) {{
  function done() {{ var old = btn.textContent; btn.textContent = "Disalin!"; setTimeout(function() {{ btn.textContent = old; }}, 1500); }}
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(text).then(done).catch(function() {{ fallback(); }});
  }} else {{ fallback(); }}
  function fallback() {{
    var ta = document.createElement("textarea");
    ta.value = text; document.body.appendChild(ta); ta.select();
    try {{ document.execCommand("copy"); }} catch (e) {{}}
    document.body.removeChild(ta); done();
  }}
}}
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Build the daily download page.")
    ap.add_argument("--date", default=None,
                    help="Batch date YYYY-MM-DD (default: today).")
    args = ap.parse_args()

    date_str = args.date or datetime.date.today().isoformat()
    manifest_path = os.path.join(VIDEOS_ROOT, date_str, "manifest.json")
    if not os.path.exists(manifest_path):
        raise SystemExit(f"Manifest not found: {manifest_path}\n"
                         f"Run scripts/generate_videos.py --date {date_str} first.")
    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)

    cards = "\n".join(card(v, date_str) for v in manifest["videos"])
    page = PAGE.format(date=esc(date_str), count=len(manifest["videos"]), cards=cards)

    with open(OUT_INDEX, "w", encoding="utf-8") as f:
        f.write(page)
    batch_index = os.path.join(VIDEOS_ROOT, date_str, "index.html")
    shutil.copyfile(OUT_INDEX, batch_index)
    print(f"Wrote {OUT_INDEX} ({len(manifest['videos'])} videos, {date_str})")
    print(f"Also copied to {batch_index}")


if __name__ == "__main__":
    main()

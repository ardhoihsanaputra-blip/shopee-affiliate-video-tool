# Shopee Video Tool — Video Promo Affiliate Harian

Tool ini menyiapkan **20 video promo vertikal 10 detik per hari** untuk
Shopee Affiliate, lengkap dengan link affiliate + caption + hashtag.
Ardho mendownload videonya dari halaman `output/index.html`, lalu **posting
sendiri secara manual** dari aplikasi Shopee (tambah musik viral di aplikasi,
tempel link di keranjang kuning).

Tidak ada auto-login dan tidak ada auto-posting — sengaja, supaya akun Shopee
tetap aman.

## Cara kerja

```
products.json  (20 produk: nama, harga, komisi, link, hook, caption, hashtag)
      |
      v
scripts/generate_videos.py  (ffmpeg: foto produk + zoom pelan + teks)
      |
      v
output/videos/<tanggal>/NN-<slug>.mp4   + manifest.json
      |
      v
scripts/build_page.py  ->  output/index.html (halaman download)
```

Setiap hari GitHub Actions (`.github/workflows/daily-videos.yml`, jam 01:00
UTC = 08:00 WIB) menjalankan dua script di atas, lalu commit hasilnya ke repo.
Hanya batch hari terbaru yang disimpan (lihat "Penyimpanan" di bawah).

## Menjalankan lokal

```bash
python3 scripts/generate_videos.py --date 2026-11-28 --limit 2   # coba 2 video
python3 scripts/build_page.py --date 2026-11-28
# buka output/index.html di browser
```

Syarat: `ffmpeg` terinstall (Ubuntu: `sudo apt install ffmpeg`), Python 3.8+.
Tidak butuh package pip tambahan.

## Isi video

- 720×1280 (9:16), 10 detik, MP4 (H.264), tanpa suara/musik.
- Foto produk asli memenuhi layar dengan zoom-in pelan (efek Ken Burns).
- Teks hook 0–3,5 detik di bagian atas.
- Nama produk + harga di panel bawah.
- "Cek keranjang kuning!" di 4 detik terakhir.
- Kalau produk tidak punya foto, yang dipakai adalah kartu gradient oranye
  bermerek — **bukan** foto produk palsu dan **bukan** gambar hasil AI.

## Menambah / mengganti produk

Edit `products.json` (satu objek per produk):

| field | isi |
|---|---|
| `id` | nomor urut 1–20 (dipakai untuk nama file) |
| `product_name` | nama produk (tampil di video) |
| `price` | harga IDR (angka, tanpa titik) |
| `price_max` | harga tertinggi, kalau harga berupa rentang |
| `price_display` | teks harga apa adanya, mis. "Rp15.000 - Rp30.000" |
| `commission_percent` | persen komisi (angka) atau `null` |
| `category` | kategori |
| `product_link` | link penawaran affiliate (halaman offer) |
| `short_link` | link pendek (mis. `s.shopee.co.id/...`) kalau ada |
| `image_url` | URL foto produk asli (host Shopee) |
| `image_source` | catatan asal foto |
| `image_file` | path lokal di `assets/NN.jpg` |
| `hook`, `caption`, `hashtags` | teks dari Shopee Affiliate Video Studio |

Foto produk: simpan file JPG ke `assets/NN.jpg` (NN = id 2 digit) dan isi
`image_url` + `image_file`. Kalau file lokal tidak ada, generator otomatis
mengunduh foto dari `image_url` (CDN Shopee) saat render — jadi repo tidak
perlu menyimpan file foto (binary) dan GitHub Action tetap bisa render
dengan foto asli. Kalau tidak ada foto sama sekali, isi `image_url` dan
`image_file` dengan `null` — generator otomatis pakai kartu gradient.

## Penyimpanan (rolling)

Hanya batch terbaru yang ada di repo. Setiap run harian menghapus folder
`output/videos/<tanggal-lama>/`. Detailnya ada di
`.github/workflows/README.md`.

## Batasan — jujur

1. **Riset produk belum live.** `products.json` saat ini dikurasi manual dari
   Shopee Affiliate Video Studio. Supaya riset produk otomatis dari Shopee,
   dibutuhkan **Shopee Affiliate API App ID + secret** (diminta aksesnya di
   dashboard Affiliate — aksesnya tidak otomatis diberikan Shopee). Sampai
   itu ada, produk baru ditambahkan manual ke `products.json`.
2. **Video ini foto-bergerak, bukan rekaman AI atau unboxing asli.** AI video
   gratis hanya cukup untuk ~1 video/hari, jadi volume 20/hari dipenuhi
   dengan video motion dari foto produk. Menurut aturan Shopee, video seperti
   ini bisa diposting, tapi tidak dihitung sebagai konten valid untuk naik
   level kreator — video unboxing asli tetap yang paling kuat.
3. **Harga & komisi bisa berubah.** Harga di `products.json` adalah snapshot
   saat produk dikumpulkan. Selalu cek harga di halaman produk sebelum
   posting; kalau sudah berubah, update `products.json` dan render ulang.
4. **Tidak ada kredensial di repo ini.** Tidak ada password, token, atau API
   key yang disimpan di mana pun. Tool ini tidak login ke Shopee.
5. **Foto produk adalah foto listing Shopee.** Foto diambil dari halaman
   produk Shopee yang bersangkutan (atau, untuk 1 produk, foto Shopee yang
   sejenis). Jangan pakai video ini untuk produk yang berbeda dari foto.

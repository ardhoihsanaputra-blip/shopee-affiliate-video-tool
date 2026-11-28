# Catatan workflow

## Penyimpanan bergilir (rolling storage)

Setiap hari job ini membuat 20 video MP4 (~0,5–1 MB per video, total
~10–20 MB/hari). Kalau semua batch disimpan, repo membengkak ~300–600 MB
per bulan dan cepat menyentuh batas praktis ukuran repo GitHub.

Karena itu **hanya batch hari terbaru yang disimpan**: langkah
"Delete older batches" di `daily-videos.yml` menghapus semua folder
`output/videos/<tanggal-lama>/` sebelum commit. Video bisa di-render ulang
kapan saja dari `products.json` + `assets/`, jadi yang hilang hanya file MP4
lama — bukan datanya.

Kalau suatu saat ingin menyimpan riwayat lebih lama, jangan commit MP4 ke git.
Pindah ke GitHub Releases (satu release per hari berisi zip video) atau object
storage eksternal, dan biarkan repo hanya menyimpan halaman + manifest.

# Cara memasang paket ini

Berdasarkan `main` commit 824980a ("Agya panel per tampak, tiang kaca dan pilar belakang panel sendiri").

1. `git pull` di branch main, lalu buat branch: `git checkout -b perbaikan-library-model`.
2. Ekstrak isi zip ke ROOT repo, timpa file yang ada (index.html, README.md, .gitignore ikut tertimpa).
3. `pip install numpy scipy pillow` lalu `python3 tools/verify_all.py` (harus SEMUA LULUS).
4. Commit dan push branch, buka pull request. **Bangun APK dan coba di HP dulu** (tap panel, arsiran Kiri dan Kanan,
   urutan huruf titik, cetak satu label). Setelah yakin, merge ke main (merge memicu build-apk.yml dan update ke HP bengkel;
   tanda tangan/secret tidak diubah).

Bila `main` berubah lagi (mis. data Agya di index.html diperbarui) SEBELUM paket ini dipasang, jangan timpa index.html.
Jalankan migrasi pada versi terbaru: `python3 tools/migrate_v2/migrate.py`, lalu langkah 3-4.
Setelah terpasang, hapus folder `tools/migrate_v2` (sekali pakai).

## Untuk agen
Beri agenmu prompt di `docs/PROMPT-AGEN.md` (bagian A). Aturan keras: `AGENTS.md`. Prosedur: `docs/AGEN-TAMBAH-MODEL.md`.
Panduan menambah model (referensi): `docs/TAMBAH-MODEL.md`.

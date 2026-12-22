# Cara memasang paket ini (versi 2: arsiran dirapikan + penanda line point)

Berdasarkan `main` commit 824980a. Paket ini MENGGANTIKAN zip sebelumnya (pakai yang ini saja).

1. `git pull` di branch main, lalu `git checkout -b perbaikan-library-model`.
2. Ekstrak isi zip ke ROOT repo, timpa file yang ada (index.html, README.md, .gitignore ikut tertimpa).
3. `pip install numpy scipy pillow` lalu `python3 tools/verify_all.py` (harus SEMUA LULUS).
4. Commit dan push branch, buka pull request. **Bangun APK dan coba di HP dulu** (arsiran tampak Kiri/Kanan/Depan/Atas,
   tap panel, penanda nomor dan huruf, cetak satu label). Setelah yakin, merge ke main (memicu build-apk.yml dan update ke
   HP bengkel; tanda tangan/secret tidak diubah).

Bila `main` berubah lagi SEBELUM paket ini dipasang (mis. data Agya di index.html diperbarui), jangan timpa index.html.
Jalankan migrasi pada versi terbaru: `python3 tools/migrate_v2/migrate.py`, lalu langkah 3-4.
Setelah terpasang, hapus folder `tools/migrate_v2` (sekali pakai).

## Untuk agen
Prompt: `docs/PROMPT-AGEN.md` (bagian A). Aturan keras: `AGENTS.md`. Prosedur: `docs/AGEN-TAMBAH-MODEL.md`.
Referensi: `docs/TAMBAH-MODEL.md`.

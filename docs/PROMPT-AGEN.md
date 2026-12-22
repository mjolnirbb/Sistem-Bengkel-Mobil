# Prompt siap pakai

## A. Prompt untuk agen (salin, ganti isian dalam kurung siku)

```
Tambahkan model mobil baru ke repo Sistem-Bengkel-Mobil.

Mobil: [NAMA MOBIL, mis. Toyota Avanza]
Generasi / tahun: [mis. Grand Avanza 2015-2021]  -> id: [mis. avanza-2015]
Nama lain yang harus dikenali (alias): [mis. Veloz, atau kosongkan]
Gambar: [jalur file sheet 5 sisi, atau "buat sendiri sesuai prompt generate gambar"]

Baca dan ikuti persis, berurutan:
1. AGENTS.md  (aturan keras)
2. docs/AGEN-TAMBAH-MODEL.md  (prosedur langkah 0-7)
3. docs/TAMBAH-MODEL.md  (referensi format dan tabel nomor panel)

Wajib:
- Kerjakan di branch model/<id> dan buka pull request. JANGAN push ke main, JANGAN merge.
- Jangan ubah build-apk.yml, file gradle, Kotlin, atau secret tanda tangan.
- Lihat sendiri setiap gambar pratinjau (_preview/*.png) dan cocokkan tiap nomor dengan nama panelnya.
- python3 tools/verify_all.py harus SEMUA LULUS sebelum PR dibuka.
- Bila satu tampilan gagal 3 kali, atau kamu tidak bisa melihat gambar, BERHENTI dan laporkan. Jangan menebak.
Akhiri dengan laporan sesuai templat di langkah 7.
```

## B. Prompt generate gambar

Pakai generator gambar apa saja. Hasil terbaik: kanvas landscape resolusi tinggi (4096 px atau lebih).

### B1. Satu sheet berisi 5 sisi
```
Technical orthographic line drawing sheet of a [Toyota Avanza 2015].
Pure white background, black outlines only, uniform line weight, no shading, no gradients, no colors,
no shadows, no reflections, no text, no labels, no frame.
Layout as a grid with very wide empty margins between views (at least 10% of the image width):
top row: left side view (car facing left) and right side view (car facing right);
bottom row: front view, rear view, and top-down view (front of the car at the top of the image).
All views strictly orthographic, same scale, perfectly straight, not rotated.
Draw every body panel seam clearly as closed shapes: hood, front bumper, both fenders, all doors,
rear quarter panels, roof, trunk/tailgate, rear bumper, side mirrors, A-pillar glass pillar.
Draw windows, headlights, taillights, grille and wheels as separate closed shapes.
The outer silhouette and every panel outline must be completely closed with no gaps.
```
Bila hasilnya berdempetan, miring, atau ada teks: generate ulang dengan menambah
`"much larger spacing between the views"`. Bila hanya satu sisi jelek, jangan ulang semuanya, pakai B2.

### B2. Satu tampilan (ulang tampilan yang gagal)
```
Technical orthographic line drawing of a [Toyota Avanza 2015], [LEFT SIDE / RIGHT SIDE / FRONT / REAR / TOP-DOWN]
view only, centered, filling the frame. Pure white background, black outlines only, uniform line weight,
no shading, no colors, no shadows, no perspective, no text. Same style as the other views of this car.
All panel seams drawn as closed shapes (hood, bumper, fenders, doors, quarter panels, roof, trunk, mirrors).
Windows, lights, grille and wheels as separate closed shapes. Outer silhouette fully closed.
```
(Untuk TOP-DOWN tambahkan: `front of the car at the top of the image`. Untuk tampak kiri: `car facing left`.)

### B3. Pemeriksaan cepat sebelum diterima
Gambar ditolak bila: ada warna/arsiran/bayangan, ada teks, perspektif atau miring, mobil terpotong,
garis siluet putus, atau panel-panel tidak punya garis pemisah.

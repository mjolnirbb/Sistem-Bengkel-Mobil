# Prosedur agen: menambah model mobil

Masukan dari pemilik: **nama mobil**, **rentang tahun / generasi**, dan gambar (satu sheet 5 sisi atau
5 gambar terpisah). Keluaran: **satu pull request** berisi model itu, plus laporan.
Aturan keras ada di `AGENTS.md`. Referensi format ada di `docs/TAMBAH-MODEL.md`.

## Prasyarat (cek dulu, jangan lanjut kalau tidak terpenuhi)
```bash
python3 --version && node --version && git --version
pip install numpy scipy pillow
python3 tools/verify_all.py        # harus SEMUA LULUS SEBELUM kamu mengubah apa pun
```
Kamu harus **bisa membuka dan melihat file gambar** (PNG). Tanpa itu, kamu tidak bisa memverifikasi nomor
panel (langkah 4). Berhenti dan minta pemilik mengecek pratinjau.

## Langkah 0 - Tentukan id
Huruf kecil, tanda hubung, ada tahun/generasi bila perlu: `avanza-2015`, `ertiga-2018`. Id = nama folder.
Bila model punya beberapa generasi, buat satu folder per generasi.

## Langkah 1 - Siapkan gambar
**Sheet 5 sisi dalam satu gambar:**
```bash
python3 tools/split_sheet.py /jalur/sheet.png --id avanza-2015
# sheet hanya 4 sisi (tanpa kanan):          tambahkan --no-kanan
# urutan tata letak tidak standar:           tambahkan --order kiri,kanan,depan,belakang,atas
```
Lihat `car-models/<id>/_preview/_potongan.png`: kotak merah harus mengitari tiap tampilan dengan benar dan
labelnya cocok (kiri/kanan/depan/belakang/atas).

**Lima gambar terpisah:** simpan sebagai `car-models/<id>/{kiri,kanan,depan,belakang,atas}.png`, lalu
`python3 tools/split_sheet.py --check-only car-models/<id>`. Buat `model.json` dari
`car-models/_template/model.json`.

### Gerbang mutu gambar (hasil `split_sheet.py`)
- `LULUS` atau `PERINGATAN`: lanjut. Untuk `PERINGATAN`, catat di laporan.
- `GAGAL` pada satu tampilan: **minta/generate ulang HANYA tampilan itu** (jangan semuanya), tempel ke
  folder dengan nama yang sama, jalankan `--check-only` lagi. Maksimal 3 percobaan per tampilan, lalu berhenti
  dan lapor.
- Lihat sendiri tiap gambar. Tolak bila: miring/berperspektif, ada teks atau bayangan, mobil terpotong,
  tampak depan/belakang tidak simetris jelas, tampak atas bukan tegak lurus dari atas.

### Prompt generate gambar
Ada di `docs/PROMPT-AGEN.md` (bagian "Prompt generate gambar").

## Langkah 2 - Tandai panel di `model.json`
Aturan: nomor panel tetap (tabel di `docs/TAMBAH-MODEL.md`), kiri/kanan = kiri/kanan **mobil**.
Tampak kiri: depan mobil di sisi **kiri** gambar. Tampak depan: fender kiri mobil di sisi **kanan** gambar.
Tampak belakang: quarter kiri mobil di sisi **kiri** gambar. Tampak atas: depan mobil di **atas**.

Untuk tiap tampilan (mulai dari `kiri`):
```bash
python3 tools/build_models.py --suggest <id> kiri
```
Buka `car-models/<id>/_preview/kiri.wilayah.png`: tiap area tertutup diberi nomor merah, dan tabel di terminal
memberi koordinat `[x%, y%]` tiap nomor. Pilih area yang sesuai tiap panel, lalu isi di `model.json`:
- `panels`: `"nomor panel": [[x, y]]`. Satu titik per area; bila satu panel terdiri atas beberapa area, beri
  beberapa titik.
- `exclude`: titik di **kaca, lampu, gril, roda, ban** (semua area yang tidak dicat).
- `kanan`: biarkan `{"mirror_from": "kiri"}` kecuali gambar kanan berbeda nyata.
- `depan`/`belakang`/`atas`: boleh `"symmetric": true` dan isi satu sisi saja. Jangan pakai bila titik cerminnya
  jatuh di panel lain (alat akan menolak).
- Dua panel yang tidak dipisah garis (alat bilang `WILAYAH YANG SAMA`): tambahkan `dividers`, mis.
  `"dividers": [[[85,10],[95,30]]]`.
Panel yang tidak ada di mobil itu **jangan** diberi titik (mobil 2 pintu tidak punya 7, 8; pickup tidak punya 9, 10, dll.).

## Langkah 3 - Bangun
```bash
python3 tools/build_models.py --only <id>
```
Kalau error, ikuti tabel di bagian "Pesan error" `docs/TAMBAH-MODEL.md`. Perbaiki `model.json` atau gambar,
ulangi. Maksimal 3 kali per tampilan.

## Langkah 4 - Verifikasi VISUAL (wajib)
Buka tiap `car-models/<id>/_preview/<tampilan>.png`. Warna = panel, abu = exclude, lingkaran hitam bernomor = titik
nomor. Untuk **setiap nomor**, cocokkan dengan tabel nama panel: apakah lingkaran itu benar berada di panel
yang bernama itu? Contoh: nomor 5 harus di pintu depan sisi kiri mobil, nomor 2 di kap mesin.

Daftar periksa per tampilan:
- [ ] tiap nomor ada di panel dengan nama yang benar
- [ ] sisi kiri/kanan tidak tertukar (cek tampak depan, belakang, atas dengan hati-hati)
- [ ] kaca, lampu, gril, roda berwarna abu (ter-exclude), bukan berwarna panel
- [ ] tidak ada panel besar yang tidak berwarna padahal seharusnya ada
- [ ] tidak ada satu warna yang menutup dua panel berbeda

Ada yang salah: perbaiki `model.json` dan kembali ke langkah 3. **Alat hanya memastikan garis tertutup dan
titik berada dalam wilayahnya; benar tidaknya NAMA panel hanya bisa kamu pastikan dengan melihat.**

## Langkah 5 - Daftarkan di registry
Edit `app/src/main/assets/models/registry.js` (contoh bentuk ada di komentar atas file itu).
Alias (mis. Veloz untuk Avanza) ditaruh **di atas** model induknya. Lalu:
```bash
python3 tools/build_models.py          # menulis pack.js
python3 tools/verify_all.py            # harus SEMUA LULUS
```
Uji deteksi: tulis nama mobil dengan beberapa variasi (mis. "Avanza G 2016", "avanza 2015") dan pastikan
terdeteksi ke model yang benar:
```bash
node -e "const fs=require('fs'),vm=require('vm');const c={module:{exports:{}}};vm.createContext(c);
['registry','legacy','pack'].forEach(f=>vm.runInContext(fs.readFileSync('app/src/main/assets/models/'+f+'.js','utf8'),c));
const h=fs.readFileSync('app/src/main/assets/index.html','utf8');
vm.runInContext('\"use strict\";'+h.slice(h.indexOf('/*PURE_START*/'),h.indexOf('/*PURE_END*/')),c);
['Avanza G 2016','avanza 2015'].forEach(t=>console.log(t,'->',c.module.exports.detectModel(t).display))"
```

## Langkah 6 - Pull request
```bash
git checkout -b model/<id>
git add car-models/<id> app/src/main/assets/models/registry.js app/src/main/assets/models/pack.js
git commit -m "Tambah model <nama mobil> (<tahun>)"
git push -u origin model/<id>
# buka PR ke main; JANGAN merge
```
Jangan menambahkan folder `_preview/` (sudah di `.gitignore`).

## Langkah 7 - Laporan ke pemilik (tempel di PR dan kirim ke pemilik)
```
Model: <nama> <tahun/generasi>   id: <id>   PR: <link>
Gambar: sumber <sheet/terpisah>, percobaan generate: <jumlah>, peringatan: <daftar atau "tidak ada">
Tampilan: kiri ✔  kanan ✔(cermin/gambar)  depan ✔  belakang ✔  atas ✔   (tandai yang bermasalah)
Panel per tampilan: kiri <n>, kanan <n>, depan <n>, belakang <n>, atas <n>
Verifikasi visual: sudah melihat semua pratinjau; nomor yang meragukan: <daftar atau "tidak ada">
verify_all.py: SEMUA LULUS
Perlu dicek pemilik di HP: tap tiap panel di kiri dan depan, lihat arsiran cat full, cetak satu label.
```

## Kapan berhenti dan melapor (jangan memaksa)
- Satu tampilan GAGAL setelah 3 percobaan generate/perbaikan.
- Tidak bisa melihat gambar pratinjau.
- `verify_all.py` gagal dan penyebabnya bukan dari model barumu.
- Kamu merasa perlu mengubah file terlarang atau `index.html`.
- Nama mobil/tahun ambigu (mis. dua generasi dengan bodi berbeda dan tidak jelas yang mana).

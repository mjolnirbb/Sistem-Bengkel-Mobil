# Jalur cepat publish model

Nambah model tidak harus build ulang semua model dan tidak harus build APK.

## Kenapa jalur lama berat

`tools/build_models.py` memproses **semua** model tiap jalan (segmentasi +
encode WebP 5 tampilan per model). Di 54 model itu belasan menit, dan
`tools/verify_all.py` mengulang build penuh yang sama lewat `--check`.
Publish 1 model baru jadi semahal rilis besar.

## Jalur cepat

```bash
python3 tools/fast_publish.py            # build incremental + verify ringan + tulis pack.js & models.json
python3 tools/fast_publish.py --check    # laporan model mana yang berubah, tanpa menulis
python3 tools/fast_publish.py --publish  # sekalian PUT models.json ke KV bengkel-models
python3 tools/fast_publish.py --full     # paksa build semua (abaikan cache)
```

Cara kerjanya:

1. **Cache hash per model** di `.cache-models/` (lokal, jangan di-commit).
   Hash = isi semua file di `car-models/<id>/` (di luar `_preview`) +
   hash `tools/build_models.py`. Hash sama = hasil build diambil dari
   cache, model tidak diproses ulang. Ubah `build_models.py` = semua
   model otomatis dibangun ulang (hash ikut berubah).
2. **Seed dari pack.js.** Run pertama cache diisi dari `pack.js` resmi
   terakhir, jadi langsung cepat. Model yang belum ada di pack atau
   file-nya berubah sesudah pack dibuat tetap dibangun penuh. Bila mtime
   file model lebih baru dari pack.js (biasa terjadi sesudah checkout
   git), seed ditahan; pakai `--seed` sekali sesudah pack resmi terbit
   untuk memaksanya.
3. **Verify yang berubah + smoke.** Model baru/berubah dibangun penuh
   lewat `build_model()` yang sama (validasi panel, exclude, spakbor,
   tiang tengah). Semua model lalu di-smoke-test: 5 tampilan lengkap,
   panel tidak kosong, gambar data URI, registry menunjuk model yang
   ada. `verify_all.py` penuh tetap wajib sebelum rilis APK / merge
   besar, bukan tiap publish model online.
4. **Publish online tanpa APK.** Hasilnya `models.json`
   (`{version, registry, pack}`, versi `YYYYMMDDNN` selalu naik dari
   yang online) untuk worker `bengkel-models`. App mengunduhnya sekali,
   menyimpan di IndexedDB, sesudah itu offline. APK baru hanya perlu
   bila `index.html`/kode Android berubah, bukan bila hanya model.

Publish butuh env `CF_MODELS_KV_ID` (namespace KV bengkel-models);
`CF_ACCOUNT_ID` dan `CF_PUT_KV` (helper PUT KV) ada default-nya.
Sesudah PUT, tool memverifikasi URL publik
`https://bengkel-models.dani-ridwan0893.workers.dev/models.json`.

## Alur nambah model sekarang

1. Buat `car-models/<id>/` + entri registry (lihat `docs/TAMBAH-MODEL.md`).
2. Preview + QC model itu, user bilang lolos.
3. `python3 tools/fast_publish.py --publish` — hanya model baru yang
   dibangun, sisanya dari cache; models online langsung terupdate.
4. Commit `car-models/<id>/`, `registry.js`, `pack.js` ke repo seperti
   biasa. Jangan commit `.cache-models/` dan `models.json` hasil lokal
   (sudah di `.gitignore`).
5. Kumpulkan beberapa model, publish sekali jalan — makin banyak model
   di antrean, makin terasa hematnya.

## Kapan tetap jalur penuh

- Sebelum rilis APK / merge besar: `python3 tools/verify_all.py`
  harus `SEMUA LULUS`.
- Sesudah mengubah `tools/build_models.py`: cache otomatis invalid,
  run berikutnya build semua — itu memang disengaja.
- Curiga cache rusak: hapus `.cache-models/`, lalu
  `python3 tools/fast_publish.py --seed`.

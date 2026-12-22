# Sistem Bengkel Mobil

Aplikasi Android (WebView) untuk mencatat mobil masuk, menandai pekerjaan di diagram mobil 2D, dan mencetak label tempel.

- Menambah model mobil: [docs/TAMBAH-MODEL.md](docs/TAMBAH-MODEL.md)
- Logika aplikasi: `app/src/main/assets/index.html`
- Data model: `app/src/main/assets/models/` (`registry.js` dibuat manual, `pack.js` dihasilkan alat)
- Sumber gambar model baru: `car-models/`; alat: `tools/build_models.py`
- Tes semuanya: `python3 tools/verify_all.py`
- Agen: baca `AGENTS.md` dan `docs/AGEN-TAMBAH-MODEL.md`; prompt siap pakai di `docs/PROMPT-AGEN.md`
- Build APK: workflow `build-apk.yml` (tanda tangan lewat secret, jangan diubah)

# Aturan untuk agen (baca dulu)

Repo ini adalah aplikasi Android bengkel mobil. Perubahan di `main` otomatis dibangun menjadi APK
dan dibagikan ke HP bengkel, jadi kesalahan langsung terasa di lapangan.

**Tugas yang biasa:** menambah model mobil. Ikuti `docs/AGEN-TAMBAH-MODEL.md` langkah demi langkah.

## Aturan keras
1. **Jangan ubah:** `.github/workflows/build-apk.yml`, `app/build.gradle.kts`, `build.gradle.kts`,
   `settings.gradle.kts`, `gradle.properties`, `AndroidManifest.xml`, `app/src/main/java/`, `update-worker/`.
   Tanda tangan APK (secret `SIGNING_KEY`, `ALIAS`, `KEY_STORE_PASSWORD`, `KEY_PASSWORD`) harus tetap sama.
   `python3 tools/verify_all.py` akan gagal bila file ini berubah.
2. **Jangan push langsung ke `main`.** Kerjakan di branch `model/<id>` dan buka pull request. Jangan merge sendiri.
3. **Jangan edit `app/src/main/assets/models/pack.js` dengan tangan.** Itu hasil `tools/build_models.py`.
4. **Jangan edit `index.html` untuk menambah model.** Model baru = `car-models/<id>/` + satu entri di
   `app/src/main/assets/models/registry.js` + hasil build.
5. **Jangan mengarang.** Bila tidak bisa melihat gambar pratinjau, atau gagal 3 kali pada satu tampilan,
   berhenti dan lapor. Jangan membuka PR dengan model yang panelnya belum kamu verifikasi.
6. Sebelum PR: `python3 tools/verify_all.py` harus berakhir `SEMUA LULUS`.
7. **Publish model saja pakai jalur cepat:** `python3 tools/fast_publish.py --publish`
   (incremental, hanya model berubah yang dibangun, models online terupdate tanpa
   build APK). Lihat `docs/JALUR-CEPAT-PUBLISH.md`. `verify_all.py` penuh tetap
   wajib sebelum rilis APK / merge besar.

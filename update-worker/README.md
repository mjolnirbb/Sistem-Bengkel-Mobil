# Update server Sistem Bengkel Mobil

Worker: https://bengkel-update.dani-ridwan0893.workers.dev
- GET /health
- GET /version.json  -> {"versionCode":n,"versionName":"x","apkUrl":".../app.apk","notes":"..."}
- GET /app.apk       -> APK terbaru (dari KV key app.apk.b64)

Repo GitHub private, jadi APK update disajikan dari Cloudflare Worker + KV milik user,
tanpa token GitHub di dalam APK. GitHub Actions mengunggah APK+version.json ke KV
bila secret CF_API_TOKEN/CF_ACCOUNT_ID/CF_KV_NAMESPACE_ID diisi; sebelum itu,
unggah manual lewat connector Cloudflare oleh agen.
KV namespace: bengkel-update. APK kecil (WebView) sehingga base64 di KV cukup;
bila APK membesar >~15MB pindah ke R2.

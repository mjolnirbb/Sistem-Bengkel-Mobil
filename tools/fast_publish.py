#!/usr/bin/env python3
"""Jalur cepat publish model: incremental build + verify ringan + models.json online.

Masalah jalur lama: nambah 1 model = build_models.py memproses ULANG semua model
(segmentasi + encode WebP tiap tampilan, belasan menit) dan verify_all.py
mengulang build penuh lagi lewat --check.

Jalur cepat ini:
  1. Hash isi tiap folder car-models/<id>/ (di luar _preview) + hash
     tools/build_models.py. Model yang hash-nya sama dengan cache TIDAK
     diproses ulang; hasil build-nya diambil dari cache.
  2. Cache di-seed dari pack.js yang sudah ada (hasil build resmi terakhir),
     jadi run pertama pun langsung cepat. Model yang belum ada di pack.js
     atau file-nya berubah sesudah pack.js dibuat tetap dibangun penuh.
  3. Verify hanya model yang berubah (build_model penuh = validasi panel,
     exclude, spakbor, tiang tengah) + smoke test registry/pack semua model
     (struktur 5 tampilan, panel tidak kosong, data URI gambar, registry
     menunjuk model yang ada). verify_all.py penuh tetap wajib sebelum
     rilis APK / merge besar, bukan tiap publish model online.
  4. Menulis pack.js (sama persis format build_models.py) dan models.json
     {version, registry, pack} untuk worker bengkel-models. Publish model
     saja TIDAK perlu build APK: app mengunduh models.json sekali lalu
     offline dari IndexedDB.

Pemakaian (dari root repo):
  python3 tools/fast_publish.py              build incremental + verify + tulis pack.js & models.json
  python3 tools/fast_publish.py --check      laporan saja: model mana yang berubah, tanpa menulis
  python3 tools/fast_publish.py --publish    seperti default, lalu PUT models.json ke KV bengkel-models
  python3 tools/fast_publish.py --full       paksa build semua (abaikan cache), tetap tulis models.json

Cache lokal di .cache-models/ (jangan di-commit; sudah di .gitignore).
Publish butuh env: CF_ACCOUNT_ID, CF_MODELS_KV_ID, dan helper cf_put_kv.py
(env CF_PUT_KV, default ~/workspace/custom-connectors/custom.cloudflare-wrangler/bin/cf_put_kv.py).
"""
import argparse, datetime, hashlib, json, os, re, subprocess, sys, time, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_models as bm

ROOT = bm.ROOT
CACHE_DIR = os.path.join(ROOT, ".cache-models")
CACHE_INDEX = os.path.join(CACHE_DIR, "index.json")
MODELS_JSON = os.path.join(ROOT, "models.json")
ONLINE_URL = "https://bengkel-models.dani-ridwan0893.workers.dev/models.json"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def model_input_hash(model_dir, builder_hash):
    """Hash semua file input model (model.json + gambar), urut nama, di luar _preview."""
    h = hashlib.sha256()
    h.update(builder_hash.encode())
    for name in sorted(os.listdir(model_dir)):
        p = os.path.join(model_dir, name)
        if name == "_preview" or not os.path.isfile(p):
            continue
        h.update(name.encode())
        h.update(sha256_file(p).encode())
    return h.hexdigest()


def load_cache_index():
    if os.path.exists(CACHE_INDEX):
        with open(CACHE_INDEX, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache_index(index):
    os.makedirs(CACHE_DIR, exist_ok=True)
    with open(CACHE_INDEX, "w", encoding="utf-8", newline="\n") as f:
        json.dump(index, f, indent=1, sort_keys=True)


def cache_entry_path(mid):
    return os.path.join(CACHE_DIR, mid + ".json")


def read_pack_js():
    if not os.path.exists(bm.PACK):
        return {}
    with open(bm.PACK, encoding="utf-8") as f:
        txt = f.read()
    return json.loads(txt[txt.index("var MODEL_PACK=") + len("var MODEL_PACK="):txt.rindex(";")])


def seed_cache_from_pack(models, hashes, index, force=False):
    """Isi cache dari pack.js resmi terakhir untuk model yang belum ter-cache.

    Aman karena: entri hanya dipakai bila hash input saat ini sama dengan hash
    yang dicatat saat seed. Bila file model berubah sesudah pack.js dibuat,
    mtime file > mtime pack.js -> tidak di-seed, model dibangun penuh.
    """
    pack = read_pack_js()
    if not pack:
        return 0
    pack_mtime = os.path.getmtime(bm.PACK)
    seeded = 0
    for mid, (d, spec) in models.items():
        if mid in index or mid not in pack:
            continue
        newest = max((os.path.getmtime(os.path.join(d, n)) for n in os.listdir(d)
                      if n != "_preview" and os.path.isfile(os.path.join(d, n))), default=0)
        if newest > pack_mtime and not force:
            continue
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(cache_entry_path(mid), "w", encoding="utf-8", newline="\n") as f:
            json.dump(pack[mid], f, separators=(",", ":"), ensure_ascii=False)
        index[mid] = hashes[mid]
        seeded += 1
    return seeded


def smoke_pack(pack):
    """Smoke test semua model: struktur sama dengan validOnlineModels() di index.html."""
    errors = []
    if not pack:
        return ["pack kosong"]
    for mid, views in sorted(pack.items()):
        for v in bm.VIEWS:
            e = views.get(v)
            if not e:
                errors.append("%s/%s: tampilan hilang" % (mid, v))
                continue
            img = e.get("img") or (e.get("idmap") or {}).get("line") or ""
            if not img.startswith("data:image/"):
                errors.append("%s/%s: gambar bukan data URI" % (mid, v))
            if not (isinstance(e.get("rect"), list) and len(e["rect"]) == 4):
                errors.append("%s/%s: rect tidak valid" % (mid, v))
            panels = (e.get("idmap") or {}).get("panels")
            if e.get("idmap") is not None and not panels:
                errors.append("%s/%s: panel kosong" % (mid, v))
    return errors


def online_version():
    """Versi models.json yang sedang online, atau None bila tidak terbaca.

    File-nya ~5 MB tapi 'version' ditulis paling depan, jadi cukup baca
    4 KB pertama. Coba 3 kali sebelum menyerah.
    """
    if os.environ.get("MODELS_VERSION"):
        return int(os.environ["MODELS_VERSION"]) - 1
    for _ in range(3):
        try:
            req = urllib.request.Request(ONLINE_URL, headers={"User-Agent": "fast-publish/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                head = r.read(4096).decode("utf-8", "ignore")
            m = re.search(r'"version"\s*:\s*(\d+)', head)
            if m:
                return int(m.group(1))
        except Exception:
            continue
    return None


def next_version():
    """Versi models.json harus naik dari yang online. Format YYYYMMDDNN.

    None = versi online tidak diketahui; publish harus berhenti, karena
    versi yang tidak naik ditolak app (applyOnlineModels).
    """
    current = online_version()
    if current is None:
        return None
    today = int(datetime.date.today().strftime("%Y%m%d")) * 100
    return max(today + 1, current + 1)


def publish_models_json(path):
    account = os.environ.get("CF_ACCOUNT_ID", "09f61f08d4bf15bd07acb2f2a305da82")
    kv = os.environ.get("CF_MODELS_KV_ID", "")
    helper = os.environ.get(
        "CF_PUT_KV",
        os.path.expanduser("~/workspace/custom-connectors/custom.cloudflare-wrangler/bin/cf_put_kv.py"))
    if not kv:
        print("ERROR: env CF_MODELS_KV_ID belum diisi (namespace KV bengkel-models).")
        return 1
    if not os.path.exists(helper):
        print("ERROR: helper publish tidak ada: %s" % helper)
        return 1
    r = subprocess.run([sys.executable, helper, account, kv, "models.json", path])
    if r.returncode != 0:
        return r.returncode
    # verifikasi publik
    try:
        req = urllib.request.Request(ONLINE_URL, headers={"User-Agent": "fast-publish/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            head = resp.read(4096).decode("utf-8", "ignore")
        m = re.search(r'"version"\s*:\s*(\d+)', head)
        print("Online: versi %s." % (m.group(1) if m else "?"))
    except Exception as e:
        print("PERINGATAN: publish terkirim tapi verifikasi publik gagal: %s" % e)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Jalur cepat publish model (incremental)")
    ap.add_argument("--check", action="store_true", help="laporan model berubah saja, tanpa menulis")
    ap.add_argument("--full", action="store_true", help="paksa build semua model, abaikan cache")
    ap.add_argument("--publish", action="store_true", help="PUT models.json ke KV bengkel-models sesudah build")
    ap.add_argument("--seed", action="store_true",
                    help="paksa seed cache dari pack.js walau mtime file model lebih baru "
                         "(pakai sekali sesudah pack resmi terbit; mtime checkout git memang acak)")
    a = ap.parse_args(argv)
    t0 = time.time()

    try:
        models = bm.load_models()
    except bm.BuildError as e:
        print("ERROR:", e)
        return 1
    builder_hash = sha256_file(os.path.join(ROOT, "tools", "build_models.py"))
    hashes = {mid: model_input_hash(d, builder_hash) for mid, (d, spec) in models.items()}

    index = {} if a.full else load_cache_index()
    seeded = 0
    if not a.full and not a.check:
        seeded = seed_cache_from_pack(models, hashes, index, force=a.seed)
    if seeded:
        print("Cache di-seed dari pack.js: %d model." % seeded)

    changed, cached = [], []
    for mid in sorted(models):
        if index.get(mid) == hashes[mid] and os.path.exists(cache_entry_path(mid)):
            cached.append(mid)
        else:
            changed.append(mid)
    print("Model: %d total, %d dari cache, %d dibangun ulang%s"
          % (len(models), len(cached), len(changed), (": " + ", ".join(changed)) if changed else ""))
    if a.check:
        print("Selesai cek dalam %.1f dtk (tidak menulis apa-apa)." % (time.time() - t0))
        return 0

    pack, notes = {}, []
    for mid in cached:
        with open(cache_entry_path(mid), encoding="utf-8") as f:
            pack[mid] = json.load(f)
    for mid in changed:
        d, spec = models[mid]
        t1 = time.time()
        try:
            pack[mid] = bm.build_model(d, spec, notes, preview=False)
        except bm.BuildError as e:
            print("ERROR:", e)
            return 1
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(cache_entry_path(mid), "w", encoding="utf-8", newline="\n") as f:
            json.dump(pack[mid], f, separators=(",", ":"), ensure_ascii=False)
        index[mid] = hashes[mid]
        print("  %s dibangun+terverifikasi (%.1f dtk)" % (mid, time.time() - t1))
    # buang cache model yang sudah tidak ada
    for mid in list(index):
        if mid not in models:
            del index[mid]
    save_cache_index(index)
    for n in notes:
        print(n)

    errors = bm.check_registry(list(pack), notes)
    errors += smoke_pack(pack)
    if errors:
        for e in errors:
            print("ERROR:", e)
        return 1
    print("Smoke registry+pack: OK (%d model)." % len(pack))

    with open(bm.PACK, "w", encoding="utf-8", newline="\n") as f:
        f.write(bm.js_pack(pack))
    registry = bm.node_json(bm.REGISTRY, "typeof MODEL_REGISTRY==='undefined'?null:MODEL_REGISTRY")
    if registry is None:
        print("ERROR: registry.js tidak bisa dibaca (node tidak ada?)")
        return 1
    version = next_version()
    if version is None:
        if a.publish:
            print("ERROR: versi online tidak terbaca, publish dibatalkan "
                  "(versi harus naik dari online). Coba lagi, atau set env MODELS_VERSION.")
            return 1
        print("PERINGATAN: versi online tidak terbaca; models.json lokal ini JANGAN dipublish.")
        version = int(datetime.date.today().strftime("%Y%m%d")) * 100 + 1
    # urutan kunci version-registry-pack disengaja: cek versi cukup baca awal file
    with open(MODELS_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"version": version, "registry": registry,
                   "pack": {k: pack[k] for k in sorted(pack)}}, f,
                  separators=(",", ":"), ensure_ascii=False)
    print("pack.js %d KB, models.json versi %d (%d KB), total %.1f dtk."
          % (os.path.getsize(bm.PACK) // 1024, version,
             os.path.getsize(MODELS_JSON) // 1024, time.time() - t0))
    if a.publish:
        return publish_models_json(MODELS_JSON)
    print("Belum publish online. Jalankan ulang dengan --publish, atau PUT models.json ke KV bengkel-models.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

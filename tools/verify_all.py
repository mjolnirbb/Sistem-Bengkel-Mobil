#!/usr/bin/env python3
"""Satu perintah untuk memastikan semuanya sehat sebelum membuka pull request.

  python3 tools/verify_all.py

Menjalankan: cek library (registry, car-models, pack.js), tes logika aplikasi, tes alat,
lalu memeriksa bahwa file terlarang (build APK, tanda tangan, Kotlin) tidak diubah.
Exit code 0 = aman dilanjutkan, selain itu = berhenti dan perbaiki.
"""
import json, os, shutil, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROTECTED = [".github/workflows/build-apk.yml", "app/build.gradle.kts", "build.gradle.kts",
             "settings.gradle.kts", "gradle.properties", "app/src/main/AndroidManifest.xml",
             "app/src/main/java/", "update-worker/"]
fails = []


def run(title, cmd):
    print("\n=== %s" % title)
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        fails.append(title)


def changed_files():
    if not shutil.which("git"):
        return None
    out = set()
    for cmd in (["git", "diff", "--name-only", "HEAD"], ["git", "ls-files", "--others", "--exclude-standard"]):
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            out |= set(x for x in r.stdout.splitlines() if x)
    r = subprocess.run(["git", "diff", "--name-only", "origin/main...HEAD"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0:
        out |= set(x for x in r.stdout.splitlines() if x)
    return out


def main():
    run("Cek library model (registry, car-models, pack.js)", [sys.executable, "tools/build_models.py", "--check"])
    if shutil.which("node"):
        run("Tes logika aplikasi", ["node", "tools/tests/test_runtime.js"])
    else:
        print("\n=== Tes logika aplikasi: DILEWATI (node tidak ada). Pasang Node.js 18+.")
        fails.append("node tidak terpasang")
    run("Tes alat model", [sys.executable, "tools/tests/test_build_models.py"])
    run("Tes pemotong gambar", [sys.executable, "tools/tests/test_split_sheet.py"])

    print("\n=== File terlarang tidak boleh berubah")
    ch = changed_files()
    if ch is None:
        print("git tidak ada, dilewati")
    else:
        hit = sorted(f for f in ch if any(f == p or f.startswith(p) for p in PROTECTED))
        if hit:
            print("GAGAL: file ini TIDAK BOLEH diubah (build APK / tanda tangan / aplikasi Android):")
            for f in hit:
                print("  -", f)
            fails.append("file terlarang diubah")
        else:
            print("OK, tidak ada.")

    mj = os.path.join(ROOT, "car-models")
    print("\n=== Ringkasan model di car-models/")
    for name in sorted(os.listdir(mj)):
        p = os.path.join(mj, name, "model.json")
        if name.startswith("_") or not os.path.isfile(p):
            continue
        spec = json.load(open(p, encoding="utf-8"))
        parts = []
        for v, s in spec.get("views", {}).items():
            n = len(s.get("panels") or {}) if not spec.get("prebuilt") else len(s.get("panels") or {})
            parts.append("%s:%s" % (v, "cermin" if s.get("mirror_from") else n))
        print("  %-22s panel per tampilan -> %s" % (name, "  ".join(parts)))

    print("\n" + ("SEMUA LULUS" if not fails else "GAGAL: " + "; ".join(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Tes pemotong gambar. Jalankan:  python3 tools/tests/test_split_sheet.py"""
import os, sys, tempfile, shutil
from PIL import Image, ImageDraw
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import split_sheet as S
import build_models as B

ok = fail = 0
def check(n, c, e=""):
    global ok, fail
    if c: ok += 1
    else: fail += 1; print("GAGAL:", n, e)

def toy(w, h):
    im = Image.new("RGB", (w, h), "white"); d = ImageDraw.Draw(im)
    d.rectangle([4, 4, w - 5, h - 5], outline="black", width=4)
    for i in range(1, 5):
        d.line([i * w // 5, 4, i * w // 5, h - 5], fill="black", width=4)
    d.line([4, h // 2, w - 5, h // 2], fill="black", width=4)
    return im

sheet = Image.new("RGB", (3000, 2000), "white"); d = ImageDraw.Draw(sheet)
d.text((50, 30), "JUDUL YANG HARUS DIABAIKAN", fill="black")
for (x, y, w, h) in [(100, 150, 1200, 520), (1700, 150, 1200, 520), (100, 1000, 700, 560), (1100, 1000, 700, 560), (2100, 1000, 500, 800)]:
    sheet.paste(toy(w, h), (x, y))
tmp = tempfile.mkdtemp()
try:
    p = os.path.join(tmp, "s.png"); sheet.save(p)
    boxes, dropped = S.find_views(S.ink_of(sheet))
    check("5 blok terdeteksi", len(boxes) == 5, str(len(boxes)))
    check("teks judul diabaikan", dropped >= 1)
    ordered, rows = S.order_reading(boxes)
    check("baris 2+3", rows == [2, 3], str(rows))
    check("urutan: kiri lebih kiri dari kanan", ordered[0][0] < ordered[1][0])
    st, msgs, m = S.art_report(S.ink_of(toy(1200, 520)))
    check("gambar sederhana dinilai bukan GAGAL fatal soal resolusi", "resolusi" not in " ".join(msgs))
    st2, msgs2, _ = S.art_report(np.zeros((600, 900), bool))
    check("gambar kosong GAGAL", st2 == "GAGAL")
    out = os.path.join(ROOT, "car-models", "_tes_split")
    shutil.rmtree(out, ignore_errors=True)
    rc = S.main([p, "--id", "_tes_split"])
    check("main selesai tanpa crash (exit 0/1)", rc in (0, 1))
    check("5 file + model.json ditulis", all(os.path.exists(os.path.join(out, f)) for f in
          ["kiri.png", "kanan.png", "depan.png", "belakang.png", "atas.png", "model.json"]))
    shutil.rmtree(out, ignore_errors=True)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(os.path.join(ROOT, "car-models", "_tes_split"), ignore_errors=True)
print("%d lulus, %d gagal" % (ok, fail))
sys.exit(1 if fail else 0)

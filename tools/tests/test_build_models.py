#!/usr/bin/env python3
"""Tes alat build_models.py. Jalankan:  python3 tools/tests/test_build_models.py"""
import io, json, os, sys, tempfile, base64
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_models as B

ok = fail = 0
def check(name, cond, extra=""):
    global ok, fail
    if cond: ok += 1
    else:
        fail += 1; print("GAGAL:", name, extra)

def toy_art(path, leak=False, no_divider=False):
    """Siluet persegi panjang 300x120 dengan 2 pembagi (pintu depan | pintu belakang | bagasi)."""
    im = Image.new("RGBA", (400, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle([50, 40, 350, 160], outline=(0, 0, 0, 255), width=3)
    if not no_divider:
        d.line([150, 40, 150, 160], fill=(0, 0, 0, 255), width=3)
    d.line([250, 40, 250, 160], fill=(0, 0, 0, 255), width=3)
    d.rectangle([90, 60, 130, 90], outline=(0, 0, 0, 255), width=3)   # "kaca" di panel kiri
    if leak:
        d.rectangle([49, 95, 53, 105], fill=(0, 0, 0, 0))            # lubang di siluet
    im.save(path)

def run(spec, d, mid="toy", view="kiri"):
    notes = []
    return B.build_art_view(d, mid, view, spec, notes), notes

with tempfile.TemporaryDirectory() as d:
    toy_art(os.path.join(d, "a.png"))
    base = {"art": "a.png", "panels": {"5": [[25, 75]], "7": [[50, 50]], "9": [[75, 50]]}, "exclude": [[27, 40]]}
    (e, info), notes = run(base, d)
    m = e["idmap"]["panels"]
    check("tiga panel terdeteksi", set(m) == {"5", "7", "9"})
    check("warna unik", len({tuple(v["rgb"]) for v in m.values()}) == 3)
    h, w = info["h"], info["w"]
    for n, v in m.items():   # titik nomor harus di dalam panelnya
        x, y = int(v["c"][0] / 100 * w), int(v["c"][1] / 100 * h)
        check("titik nomor %s di dalam panel" % n, tuple(info["idimg"][y, x]) == tuple(v["rgb"]))
    check("exclude (kaca) terisi", info["ex"].sum() > 500)
    check("exclude tidak menimpa panel", not (info["ex"] & (info["idimg"].any(axis=2))).any())
    check("rect pas 640x300", e["rect"][2] <= 640 and e["rect"][3] <= 300 and e["rect"][0] + e["rect"][2] // 2 == 320)
    for part in ("line", "id", "exclude"):
        check("data uri webp " + part, e["idmap"][part].startswith("data:image/webp;base64,"))

    # kebocoran
    toy_art(os.path.join(d, "b.png"), leak=True)
    s = dict(base, art="b.png", panels={"5": [[25, 75]]})
    try: run(s, d); check("bocor harus error", False)
    except B.BuildError as ex: check("pesan BOCOR", "BOCOR" in str(ex), str(ex))
    s["gap"] = 8   # celah 5px tertutup oleh gap yang lebih besar
    try: run(s, d); check("gap besar menutup celah", True)
    except B.BuildError as ex: check("gap besar menutup celah", False, str(ex))

    # garis pemisah hilang
    toy_art(os.path.join(d, "c.png"), no_divider=True)
    try: run(dict(base, art="c.png"), d); check("wilayah sama harus error", False)
    except B.BuildError as ex: check("pesan WILAYAH YANG SAMA", "WILAYAH YANG SAMA" in str(ex), str(ex))

    # exclude di dalam panel
    try: run(dict(base, exclude=[[75, 75]]), d); check("exclude di panel harus error", False)
    except B.BuildError as ex: check("pesan exclude di panel", "jatuh di panel" in str(ex))

    # cermin: kanan dari kiri -> nomor ditukar, bentuk dicerminkan
    ms = B.mirror_spec({"art": "a.png", "panels": {"5": [[25, 75]], "7": [[50, 50]]}, "exclude": [[27, 40]]})
    (e2, info2), _ = run(ms, d, view="kanan")
    check("cermin: 5->6, 7->8", set(e2["idmap"]["panels"]) == {"6", "8"})
    check("cermin: panel 6 ada di sisi kanan", e2["idmap"]["panels"]["6"]["c"][0] > 60, str(e2["idmap"]["panels"]["6"]))

    # symmetric: cukup seed satu sisi
    sym = {"art": "a.png", "symmetric": True, "panels": {"3": [[25, 75]]}, "exclude": []}
    (e3, _), _ = run(sym, d, view="depan")
    check("symmetric: pasangan 4 dibuat otomatis", set(e3["idmap"]["panels"]) == {"3", "4"})

    # panel nomor ngawur
    try: run(dict(base, panels={"99": [[25, 75]]}), d); check("nomor 99 harus error", False)
    except B.BuildError: check("nomor 99 ditolak", True)


# ---- normalize_idmap: warna di luar siluet dibuang, celah di dalam sel diisi
H, W = 160, 260
ink = np.zeros((H, W), bool)
ink[20:24, 20:240] = ink[136:140, 20:240] = True          # kotak siluet tebal 4px
ink[20:140, 20:24] = ink[20:140, 236:240] = True
ink[20:140, 128:132] = True                                # pembagi tengah
idm = np.zeros((H, W, 3), np.uint8)
A, Bc = (200, 10, 10), (10, 200, 10)
idm[26:134, 26:120] = A            # panel kiri: ada celah 8px sebelum garis pembagi (tidak penuh)
idm[26:134, 136:232] = Bc          # panel kanan: penuh
idm[10:20, 30:100] = A             # meluber KELUAR siluet (di atas garis atas)
idm[142:150, 150:220] = Bc         # meluber keluar di bawah
ex = np.zeros((H, W), bool)
out = B.normalize_idmap(idm, ink, ex)
colA = (out == np.array(A)).all(axis=2); colB = (out == np.array(Bc)).all(axis=2)
check("normalize: warna di luar siluet dibuang", not (colA[:20].any() or colB[140:].any()))
check("normalize: celah menuju garis pembagi terisi", colA[30:130, 120:128].all())
check("normalize: panel tidak melewati garis", not colA[:, 128:132].any())
check("normalize: bagian dalam tetap", colA[40:120, 40:100].all() and colB[40:120, 140:220].all())

# ---- dividers: dua panel tanpa garis pemisah di art bisa dipisah lewat model.json
with tempfile.TemporaryDirectory() as d:
    toy_art(os.path.join(d, "c.png"), no_divider=True)   # pemisah di x=37.5% hilang
    sp = {"art": "c.png", "panels": {"5": [[25, 75]], "7": [[50, 50]], "9": [[75, 50]]}, "exclude": [[27, 40]],
          "dividers": [[[37.5, 18], [37.5, 82]]]}
    try:
        (e5, i5), _ = run(sp, d)
        check("dividers memisahkan panel yang tak bergaris", set(e5["idmap"]["panels"]) == {"5", "7", "9"})
        check("pemisah tak kasatmata tidak masuk layer garis", Image.open(io.BytesIO(base64.b64decode(
            e5["idmap"]["line"].split(",", 1)[1]))).convert("RGBA").getpixel((150, 100))[3] == 0)
    except B.BuildError as ex:
        check("dividers memisahkan panel", False, str(ex))
    sp["dividers"] = [{"pts": [[37.5, 18], [37.5, 82]], "visible": True}]
    (e6, i6), _ = run(sp, d)
    check("pemisah visible masuk layer garis", Image.open(io.BytesIO(base64.b64decode(
        e6["idmap"]["line"].split(",", 1)[1]))).convert("RGBA").getpixel((150, 100))[3] == 255)

# ---- strip_wheel_arch: pita spakbor antara ban dan lengkung roda -> exclude, fender utuh
H2, W2 = 300, 400
yy, xx = np.mgrid[0:H2, 0:W2]
dist = np.sqrt((xx - 120) ** 2 + (yy - 220) ** 2)
ink2 = (np.abs(dist - 50) <= 2) | (np.abs(dist - 68) <= 2)
ex2 = dist < 48
idm2 = np.zeros((H2, W2, 3), np.uint8)
idm2[(dist > 52) & (dist < 66)] = (200, 10, 10)     # pita spakbor ikut warna panel (salah)
idm2[(yy < 140) & (dist > 70)] = (200, 10, 10)      # bodi fender di luar lengkung
out2, exout2 = B.strip_wheel_arch(idm2, ex2, ink2, "kiri")
band = (dist > 54) & (dist < 64) & (yy < 200)
check("spakbor: pita antara ban dan lengkung dibuang dari panel", not (out2[band].any(axis=1)).any())
check("spakbor: pita masuk exclude", exout2[band].all())
check("spakbor: bodi fender di luar lengkung utuh", (out2[(yy < 130) & (dist > 75)] == (200, 10, 10)).all(axis=1).all())
out3, _ = B.strip_wheel_arch(idm2, ex2, ink2, "depan")
check("spakbor: tampilan depan tidak disentuh", (out3 == idm2).all())

print("%d lulus, %d gagal" % (ok, fail))
sys.exit(1 if fail else 0)

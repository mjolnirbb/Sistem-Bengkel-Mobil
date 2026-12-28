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


# ---- separate_rear_panels: bagasi/pilar/quarter yang nyambung dipisah
def toy_code():
    code = np.zeros((200, 400), np.uint8); ex = np.zeros((200, 400), bool)
    return code, ex

# belakang: bagasi melebar ke tepi + pilar melengkung di atas kaca + quarter ikut
code, ex = toy_code()
code[10:30, 60:340] = 11            # atap
ex[30:90, 110:290] = True           # kaca belakang
code[20:95, 60:110] = 20; code[20:95, 290:340] = 20   # pilar (kanan salah nomor)
code[15:30, 110:290] = 20           # lengkung pilar di atas kaca
code[90:170, 60:340] = 12           # bagasi sampai tepi bodi
code[120:170, 60:75] = 9            # quarter nyusup di belakang
code[170:195, 60:340] = 13          # bumper
c2, e2, ch = B.separate_rear_panels(code, ex, "belakang")
check("belakang: quarter jadi putih", not (c2 == 9).any() and e2[140, 70])
check("belakang: strip tepi bagasi jadi putih", c2[140, 80] == 0 and c2[140, 200] == 12)
check("belakang: lengkung pilar di atas kaca jadi atap", c2[22, 200] == 11)
check("belakang: pilar kanan ditukar ke 21", c2[60, 315] == 21 and c2[60, 85] == 20)

# kiri: quarter naik menutupi rangka kaca belakang, bagasi menjalar di atap
code, ex = toy_code()
code[10:25, 40:380] = 11
code[25:110, 300:380] = 9           # quarter sampai atap di belakang kaca
ex[30:95, 240:330] = True           # kaca samping belakang
ex[30:95, 120:220] = True           # kaca pintu belakang
code[95:170, 280:380] = 9
code[12:22, 150:380] = 12           # bagasi menjalar di atap
code[60:170, 380:395] = 12          # strip bagasi tepi belakang
code[100:170, 40:80] = 1            # bumper depan (orientasi)
c2, e2, ch = B.separate_rear_panels(code, ex, "kiri")
check("kiri: quarter di atas kaca belakang jadi pilar", c2[40, 355] == 20)
check("kiri: quarter di bawah beltline tetap quarter", c2[140, 330] == 9)
check("kiri: bagasi di atap jadi atap", c2[16, 200] == 11)
check("kiri: strip bagasi belakang tetap bagasi", c2[120, 388] == 12)

# atas: pilar melintang, quarter menjalar ke pintu, bumper makan bagasi
code, ex = toy_code()
code[10:40, 150:250] = 1            # bumper depan (orientasi: depan di atas)
code[40:120, 150:250] = 11
code[120:140, 140:260] = 20         # pilar melintang
code[60:190, 130:150] = 9           # quarter menjalar ke depan
code[140:175, 150:250] = 13         # bumper makan permukaan bagasi
code[175:195, 140:260] = 13
c2, e2, ch = B.separate_rear_panels(code, ex, "atas")
check("atas: pilar melintang tengah jadi putih", c2[130, 200] == 0)
check("atas: quarter depan jadi pintu belakang", c2[80, 140] == 7 and c2[180, 135] == 9)
check("atas: permukaan miring bumper jadi bagasi", c2[160, 200] == 12 and c2[190, 200] == 13)


# ---- tiang tengah 22/23 hanya tampak samping, bukan atas
with tempfile.TemporaryDirectory() as d:
    toy_art(os.path.join(d, "a.png"))
    sp = {"art": "a.png", "panels": {"5": [[25, 75]], "22": [[50, 50]], "7": [[75, 50]]},
          "exclude": [[27, 40]]}
    (e7, _i7), _n7 = run(sp, d, view="atas")
    check("atas: tiang tengah 22 dibuang", set(e7["idmap"]["panels"]) == {"5", "7"},
          str(sorted(e7["idmap"]["panels"])))
    (e8, _i8), _n8 = run(sp, d, view="kiri")
    check("kiri: tiang tengah 22 tetap ada", "22" in e8["idmap"]["panels"])


# ---- check_pack_fresh: titik nomor geser tipis antar versi scipy bukan stale
with tempfile.TemporaryDirectory() as d:
    pack_path = os.path.join(d, "pack.js")
    def _entry(cy):
        return {"kiri": {"rect": [0, 0, 640, 300],
                         "idmap": {"panels": {"9": {"rgb": [1, 2, 3], "c": [13.0, cy]}}}}}
    with open(pack_path, "w") as f:
        f.write("var MODEL_PACK=" + json.dumps({"camry": _entry(81.4)}) + ";")
    _old_pack = B.PACK
    B.PACK = pack_path
    try:
        check("check: pole geser antar versi scipy lolos", B.check_pack_fresh({"camry": _entry(66.2)}) is None)
        check("check: warna panel beda gagal", B.check_pack_fresh({"camry": {"kiri": {"rect": [0, 0, 640, 300], "idmap": {"panels": {"9": {"rgb": [9, 9, 9], "c": [13.0, 81.4]}}}}}}) is not None)
    finally:
        B.PACK = _old_pack

print("%d lulus, %d gagal" % (ok, fail))
sys.exit(1 if fail else 0)

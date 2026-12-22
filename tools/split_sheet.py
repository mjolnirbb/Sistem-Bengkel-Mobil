#!/usr/bin/env python3
"""Potong satu gambar berisi 5 sisi mobil (contact sheet) menjadi file per tampilan,
periksa mutunya, dan buat kerangka model.json.

  python3 tools/split_sheet.py sheet.png --id avanza-2015
  python3 tools/split_sheet.py sheet.png --id avanza-2015 --no-kanan     # sheet cuma 4 sisi, kanan dicermin
  python3 tools/split_sheet.py sheet.png --id avanza-2015 --order kiri,kanan,depan,belakang,atas
  python3 tools/split_sheet.py --check-only car-models/avanza-2015      # periksa file yang sudah ada

Urutan baca default (baris dari atas, tiap baris dari kiri):
  5 gambar : kiri, kanan, depan, belakang, atas
  4 gambar : kiri, depan, belakang, atas      (dengan --no-kanan)
Bila generator menata lain, pakai --order.

Keluaran: car-models/<id>/{kiri,kanan,depan,belakang,atas}.png (garis hitam, latar transparan),
          car-models/<id>/model.json (kerangka, panel masih kosong),
          car-models/<id>/_preview/_potongan.png (kotak hasil potong, untuk dilihat).
Exit code 0 = semua tampilan layak, 1 = ada tampilan GAGAL (lihat pesan), 2 = salah pakai.
"""
import argparse, json, os, sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_models as B

MIN_SIDE = 380      # sisi terpendek minimal (px) supaya garis antar-panel tidak hilang
STRAY = 0.02        # komponen lebih kecil dari 2% komponen terbesar dianggap teks/noise


def ink_of(im):
    rgba = im.convert("RGBA")
    a = np.array(rgba)
    if a[..., 3].min() < 250:
        return a[..., 3] >= 128
    return np.array(rgba.convert("L")) < 128


def find_views(ink):
    """Cari blok gambar yang dipisah ruang kosong. Return list bbox (x0,y0,x1,y1) + info noise."""
    h, w = ink.shape
    k = max(3, int(round(min(h, w) * 0.012)))
    glue = ndi.binary_dilation(ink, structure=np.ones((3, 3)), iterations=k)
    lab, n = ndi.label(glue)
    if n == 0:
        return [], 0
    areas = ndi.sum(ink, lab, index=range(1, n + 1))
    big = max(areas)
    keep, dropped = [], 0
    objs = ndi.find_objects(lab)
    for i, sl in enumerate(objs):
        if areas[i] < STRAY * big:
            dropped += 1
            continue
        keep.append((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop))
    return keep, dropped


def order_reading(boxes):
    """Urut baris dari atas, lalu kiri ke kanan. Baris = pusat-y yang berdekatan."""
    boxes = sorted(boxes, key=lambda b: (b[1] + b[3]) / 2.0)
    rows, cur = [], [boxes[0]]
    for b in boxes[1:]:
        cy = (b[1] + b[3]) / 2.0
        ref = np.mean([(x[1] + x[3]) / 2.0 for x in cur])
        hh = np.mean([x[3] - x[1] for x in cur])
        if abs(cy - ref) < 0.45 * hh:
            cur.append(b)
        else:
            rows.append(cur); cur = [b]
    rows.append(cur)
    return [b for r in rows for b in sorted(r, key=lambda x: x[0])], [len(r) for r in rows]


def art_report(ink):
    """Penilaian kelayakan satu tampilan. Return (status, [pesan], metrik)."""
    h, w = ink.shape
    msgs, status = [], "LULUS"
    def bad(s, m):
        nonlocal status
        msgs.append(m)
        if s == "GAGAL" or status == "LULUS":
            status = s
    if min(h, w) < MIN_SIDE:
        bad("GAGAL", "resolusi terlalu kecil (%dx%d); minta gambar lebih besar" % (w, h))
    frac = ink.mean()
    if frac < 0.004:
        bad("GAGAL", "hampir tidak ada garis (%.2f%%): gambar kosong atau garis terlalu tipis" % (100 * frac))
    elif frac > 0.30:
        bad("GAGAL", "garis terlalu padat (%.0f%%): ada arsiran/bayangan/warna, minta gambar garis bersih" % (100 * frac))
    lab, bg = B.segment(ink, B.DEFAULT_GAP)
    ids, counts = np.unique(lab, return_counts=True)
    cells = [(int(i), int(c)) for i, c in zip(ids, counts) if i != 0 and int(i) not in bg and c >= 30]
    n = len(cells)
    inside = sum(c for _, c in cells)
    if n < 6:
        bad("GAGAL", "hanya %d area tertutup: siluet atau garis antar-panel bocor/putus. Minta gambar dengan garis tertutup rapat" % n)
    elif n < 12:
        bad("PERINGATAN", "hanya %d area tertutup (wajarnya >= 12 untuk tampak samping): kemungkinan sebagian panel menyatu" % n)
    if inside < 0.12 * h * w:
        bad("GAGAL", "bodi tertutup hanya %.0f%% dari bingkai: kemungkinan siluet bocor" % (100.0 * inside / (h * w)))
    return status, msgs, {"area_tertutup": n, "garis_persen": round(100 * float(frac), 1), "ukuran": [w, h]}


def to_line_png(im, box, pad):
    x0, y0, x1, y1 = box
    ink = ink_of(im)
    h, w = ink.shape
    px = int(pad * max(x1 - x0, y1 - y0))
    x0, y0, x1, y1 = max(0, x0 - px), max(0, y0 - px), min(w, x1 + px), min(h, y1 + px)
    crop = ink[y0:y1, x0:x1]
    out = np.zeros(crop.shape + (4,), np.uint8)
    out[crop] = (0, 0, 0, 255)
    return Image.fromarray(out, "RGBA"), crop


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("sheet", nargs="?", help="file gambar berisi beberapa sisi mobil")
    ap.add_argument("--id", help="id model = nama folder di car-models/")
    ap.add_argument("--no-kanan", action="store_true", help="sheet hanya 4 sisi; tampilan kanan dicermin dari kiri")
    ap.add_argument("--order", help="urutan hasil deteksi (baca atas->bawah, kiri->kanan), dipisah koma")
    ap.add_argument("--pad", type=float, default=0.03, help="ruang kosong di sekeliling potongan (fraksi, default 0.03)")
    ap.add_argument("--check-only", metavar="FOLDER", help="hanya periksa file tampilan yang sudah ada di folder")
    ap.add_argument("--force", action="store_true", help="timpa folder model yang sudah ada")
    a = ap.parse_args(argv)

    results = {}
    if a.check_only:
        for v in B.VIEWS:
            p = os.path.join(a.check_only, v + ".png")
            if os.path.exists(p):
                results[v] = art_report(ink_of(Image.open(p)))
    else:
        if not a.sheet or not a.id:
            ap.print_usage(); print("ERROR: butuh file sheet dan --id"); return 2
        out = os.path.join(B.MODELS_DIR, a.id)
        if os.path.exists(os.path.join(out, "model.json")) and not a.force:
            print("ERROR: car-models/%s sudah ada (pakai --force untuk menimpa)" % a.id); return 2
        im = Image.open(a.sheet); im.load()
        ink = ink_of(im)
        boxes, dropped = find_views(ink)
        want = ["kiri", "depan", "belakang", "atas"] if a.no_kanan else list(B.VIEWS)
        if a.order:
            want = [x.strip() for x in a.order.split(",")]
            bad = [x for x in want if x not in B.VIEWS]
            if bad:
                print("ERROR: nama tampilan tidak dikenal:", bad); return 2
        print("Terdeteksi %d blok gambar (%d serpihan/teks diabaikan); dibutuhkan %d." % (len(boxes), dropped, len(want)))
        if len(boxes) != len(want):
            print("GAGAL: jumlah blok tidak cocok. Penyebab umum: dua tampilan terlalu berdempetan (minta jarak "
                  "kosong lebih lebar), atau satu tampilan terpecah karena garisnya putus. Generate ulang sheet-nya, "
                  "atau generate tampilan satu per satu lalu pakai folder + --check-only.")
            return 1
        ordered, rows = order_reading(boxes)
        print("Baris terdeteksi:", rows, "-> urutan:", ", ".join(want))
        os.makedirs(os.path.join(out, "_preview"), exist_ok=True)
        dbg = im.convert("RGB").copy(); dd = ImageDraw.Draw(dbg)
        for name, box in zip(want, ordered):
            pil, crop = to_line_png(im, box, a.pad)
            pil.save(os.path.join(out, name + ".png"))
            results[name] = art_report(crop)
            dd.rectangle(box, outline=(220, 0, 0), width=max(3, im.size[0] // 400))
            dd.text((box[0] + 8, box[1] + 8), name, fill=(220, 0, 0))
        dbg.save(os.path.join(out, "_preview", "_potongan.png"))
        views = {}
        for v in B.VIEWS:
            if v == "kanan" and "kanan" not in results:
                views[v] = {"mirror_from": "kiri"}
            else:
                views[v] = {"art": v + ".png", "panels": {}, "exclude": []}
        with open(os.path.join(out, "model.json"), "w", encoding="utf-8") as f:
            json.dump({"id": a.id, "views": views}, f, indent=1, ensure_ascii=False); f.write("\n")
        print("Ditulis: car-models/%s/ (5 file + model.json + _preview/_potongan.png)" % a.id)

    worst = "LULUS"
    print("\nPemeriksaan gambar:")
    for v, (st, msgs, met) in results.items():
        print("  %-9s %-10s %s" % (v, st, met))
        for m in msgs:
            print("            -", m)
        if st == "GAGAL": worst = "GAGAL"
        elif st == "PERINGATAN" and worst == "LULUS": worst = "PERINGATAN"
    print("\nHASIL: %s" % worst)
    if worst == "GAGAL":
        print("Perbaiki/generate ulang hanya tampilan yang GAGAL, lalu jalankan lagi dengan --check-only car-models/<id>.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Bangun library model mobil 2D.

Membaca  car-models/<id>/model.json  (+ gambar garis) dan menulis
         app/src/main/assets/models/pack.js

Pemakaian (dari root repo):
  python3 tools/build_models.py                 bangun semua model + cek registry
  python3 tools/build_models.py --check         cek saja, tidak menulis pack.js
  python3 tools/build_models.py --suggest avanza-2015 kiri
                                                gambar peta wilayah bernomor + daftar titik,
                                                untuk membantu menulis "panels" di model.json
  python3 tools/build_models.py --only avanza-2015
                                                bangun semua, preview hanya model itu

Butuh: pip install numpy scipy pillow
Panduan lengkap: docs/TAMBAH-MODEL.md
"""
import argparse, base64, io, json, os, re, shutil, subprocess, sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MODELS_DIR = os.path.join(ROOT, "car-models")
ASSETS = os.path.join(ROOT, "app", "src", "main", "assets")
PACK = os.path.join(ASSETS, "models", "pack.js")
REGISTRY = os.path.join(ASSETS, "models", "registry.js")
LEGACY = os.path.join(ASSETS, "models", "legacy.js")

VIEWS = ["kiri", "kanan", "depan", "belakang", "atas"]

# Nomor panel (HARUS sama dengan PANELS di index.html)
PANEL_NAMES = {1: "Bumper depan", 2: "Kap mesin", 3: "Fender depan kiri", 4: "Fender depan kanan",
               5: "Pintu depan kiri", 6: "Pintu depan kanan", 7: "Pintu belakang kiri",
               8: "Pintu belakang kanan", 9: "Quarter belakang kiri", 10: "Quarter belakang kanan",
               11: "Atap", 12: "Pintu bagasi", 13: "Bumper belakang", 14: "Spion kiri",
               15: "Spion kanan", 16: "Listplang kiri", 17: "Listplang kanan",
               18: "Tiang kaca kiri", 19: "Tiang kaca kanan", 20: "Pilar belakang kiri", 21: "Pilar belakang kanan",
               22: "Tiang tengah kiri", 23: "Tiang tengah kanan",
               24: "Grill", 25: "Body kit depan", 26: "Body kit belakang",
               27: "Body kit kiri", 28: "Body kit kanan"}
# pasangan kiri <-> kanan (dipakai untuk cermin)
PAIR = {3: 4, 4: 3, 5: 6, 6: 5, 7: 8, 8: 7, 9: 10, 10: 9, 14: 15, 15: 14, 16: 17, 17: 16, 18: 19, 19: 18, 20: 21, 21: 20, 22: 23, 23: 22, 27: 28, 28: 27}
# panel yang lazim terlihat di tiap tampilan (hanya untuk peringatan, bukan error)
TYPICAL = {"kiri": {1, 2, 3, 5, 7, 9, 11, 12, 13, 14, 16, 18, 20, 22}, "kanan": {1, 2, 4, 6, 8, 10, 11, 12, 13, 15, 17, 19, 21, 23},
           "depan": {1, 2, 3, 4, 11, 14, 15}, "belakang": {11, 12, 13, 20, 21},
           "atas": set(range(1, 16))}

MAX_PX = 1000     # sisi terpanjang gambar ID map (dikecilkan bila lebih besar)
DEFAULT_GAP = 2   # piksel celah pada garis yang masih dianggap tertutup


class BuildError(Exception):
    pass


# ---------------------------------------------------------------- util gambar
def data_uri(img, mode):
    buf = io.BytesIO()
    img.convert(mode).save(buf, format="WEBP", lossless=True, quality=100, method=4, exact=True)  # method=6: ~25x lebih lambat, ukuran nyaris sama (lossless, piksel identik)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def file_uri(path):
    with open(path, "rb") as f:
        return "data:image/webp;base64," + base64.b64encode(f.read()).decode("ascii")


def panel_rgb(n):
    """Warna unik & deterministik per nomor panel (hindari hitam murni)."""
    return ((n * 67 + 31) % 251 + 4, (n * 131 + 17) % 251 + 4, (n * 193 + 59) % 251 + 4)


def fit_rect(w, h):
    s = min(640.0 / w, 300.0 / h)
    rw, rh = int(round(w * s)), int(round(h * s))
    return [int(round((640 - rw) / 2)), int(round((300 - rh) / 2)), rw, rh]


def load_art(path, flip=False, ink_mode="auto"):
    im = Image.open(path)
    im.load()
    if flip:
        im = im.transpose(Image.FLIP_LEFT_RIGHT)
    w, h = im.size
    if max(w, h) > MAX_PX:
        k = MAX_PX / float(max(w, h))
        im = im.resize((max(1, int(round(w * k))), max(1, int(round(h * k)))), Image.LANCZOS)
    rgba = im.convert("RGBA")
    a = np.array(rgba)
    has_alpha = a[..., 3].min() < 250
    if ink_mode == "alpha" or (ink_mode == "auto" and has_alpha):
        ink = a[..., 3] >= 128
    else:  # garis gelap di latar terang
        gray = np.array(rgba.convert("L"))
        ink = (gray < 128) & (a[..., 3] >= 128)
    return ink


def draw_dividers(shape, dividers, width_default=2):
    """Gambar garis pemisah (persen koordinat) ke mask bool. Return (mask, mask_terlihat)."""
    h, w = shape
    seg = Image.new("L", (w, h), 0)
    vis = Image.new("L", (w, h), 0)
    ds, dv = ImageDraw.Draw(seg), ImageDraw.Draw(vis)
    for d in dividers or []:
        pts_pct, visible, wd = (d, False, width_default) if isinstance(d, list) else (
            d["pts"], bool(d.get("visible", False)), int(d.get("width", width_default)))
        if len(pts_pct) < 2:
            raise BuildError("pemisah harus punya minimal 2 titik: %s" % (d,))
        pts = [(p[0] / 100.0 * w, p[1] / 100.0 * h) for p in pts_pct]
        ds.line(pts, fill=255, width=max(1, wd), joint="curve")
        if visible:
            dv.line(pts, fill=255, width=max(1, wd), joint="curve")
    return np.array(seg) > 0, np.array(vis) > 0


# ---------------------------------------------------------------- inti: wilayah
def segment(ink, gap):
    """Bagi gambar jadi wilayah tertutup. Return (labels, bg_labels).
    labels 0 = garis. Celah <= gap piksel pada garis dianggap tertutup."""
    closed = ndi.binary_dilation(ink, iterations=gap) if gap > 0 else ink
    lab, n = ndi.label(~closed)
    border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    bg = set(int(b) for b in border if b != 0)
    # isi pita tipis di sebelah garis (hasil dilasi) dengan label wilayah terdekat
    if gap > 0:
        unl = (lab == 0) & ~ink
        if unl.any():
            dist, (iy, ix) = ndi.distance_transform_edt(lab == 0, return_indices=True)
            take = unl & (dist <= gap + 1.5)
            lab = lab.copy()
            lab[take] = lab[iy[take], ix[take]]
    return lab, bg


def pole(mask):
    """Titik di dalam mask yang paling jauh dari tepi (pole of inaccessibility)."""
    dt = ndi.distance_transform_edt(mask)
    y, x = np.unravel_index(int(dt.argmax()), dt.shape)
    return x, y, float(dt.max())


def seed_label(lab, x_pct, y_pct, what):
    h, w = lab.shape
    x = min(w - 1, max(0, int(x_pct / 100.0 * w)))
    y = min(h - 1, max(0, int(y_pct / 100.0 * h)))
    if lab[y, x] != 0:
        return int(lab[y, x])
    # jatuh tepat di garis: cari wilayah terdekat dalam 5 piksel
    r = 5
    sub = lab[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1]
    ys, xs = np.nonzero(sub)
    if len(ys) == 0:
        raise BuildError("%s: titik (%.1f%%, %.1f%%) jatuh di garis tebal, tidak ada wilayah di dekatnya. "
                         "Geser titik ke dalam panel." % (what, x_pct, y_pct))
    oy, ox = max(0, y - r), max(0, x - r)
    d = (ys + oy - y) ** 2 + (xs + ox - x) ** 2
    k = int(d.argmin())
    return int(lab[ys[k] + oy, xs[k] + ox])


def flip_divider(d):
    if isinstance(d, list):
        return [[100 - p[0], p[1]] for p in d]
    o = dict(d); o["pts"] = [[100 - p[0], p[1]] for p in d["pts"]]
    return o


def mirror_spec(src):
    """Turunkan spesifikasi tampilan kanan dari kiri (gambar dicermin, nomor ditukar)."""
    out = {k: v for k, v in src.items() if k not in ("mirror_from",)}
    out["_flip"] = True
    out["panels"] = {}
    for n, pts in (src.get("panels") or {}).items():
        out["panels"][str(PAIR.get(int(n), int(n)))] = [[100 - p[0], p[1]] for p in pts]
    out["exclude"] = [[100 - p[0], p[1]] for p in (src.get("exclude") or [])]
    out["dividers"] = [flip_divider(d) for d in (src.get("dividers") or [])]
    if src.get("trim"):
        out["trim"] = {str(PAIR.get(int(n), int(n))): v for n, v in src["trim"].items()}
    return out


def expand_symmetric(spec):
    """symmetric:true -> otomatis tambah titik cermin (kiri-kanan mobil) untuk tiap panel & exclude."""
    panels = {}
    for n, pts in (spec.get("panels") or {}).items():
        n = int(n)
        panels.setdefault(n, []).extend(pts)
        panels.setdefault(PAIR.get(n, n), []).extend([[100 - p[0], p[1]] for p in pts])
    out = dict(spec)
    out["panels"] = {str(k): v for k, v in panels.items()}
    ex = list(spec.get("exclude") or [])
    out["exclude"] = ex + [[100 - p[0], p[1]] for p in ex]
    dv = list(spec.get("dividers") or [])
    out["dividers"] = dv + [flip_divider(d) for d in dv]
    return out


def assign_b_pillar(lab, bg, owner, panel_labels, excl_labels, view, spec, notes, what):
    """Tiang tengah (pilar B) jadi panel sendiri 22/23.

    Di gambar garis, tiang tengah adalah strip sempit tegak di antara kaca pintu
    depan dan belakang, dari atap sampai garis kaca (beltline). Selama ini strip
    itu ikut exclude (kaca) atau ikut pintu, jadi tidak bisa dipilih/diarsir.
    Deteksi: wilayah sempit tegak di dekat tepi dalam pintu depan, di antara
    pintu depan dan belakang. Mobil satu kabin (tanpa pintu belakang) dilewati.
    Titik eksplisit panel 22/23 di model.json menang; matikan dengan
    "no_b_pillar": true pada tampilan bila deteksi salah untuk model itu."""
    if view not in ("kiri", "kanan") or spec.get("no_b_pillar"):
        return
    front, rear, bnum = (5, 7, 22) if view == "kiri" else (6, 8, 23)
    if front not in panel_labels or rear not in panel_labels or bnum in panel_labels:
        return
    h, w = lab.shape
    fm = np.isin(lab, list(panel_labels[front]))
    fys, fxs = np.nonzero(fm)
    if len(fxs) == 0:
        return
    edge = (fxs.max() if view == "kiri" else fxs.min()) / w * 100.0
    found = []
    for l in np.unique(lab):
        l = int(l)
        if l == 0 or l in bg:
            continue
        own = owner.get(l)
        if own not in (None, front, rear) and l not in excl_labels:
            continue
        m = lab == l
        area = int(m.sum())
        if area < 350:
            continue
        ys, xs = np.nonzero(m)
        x0, x1 = xs.min() / w * 100.0, xs.max() / w * 100.0
        y0, y1 = ys.min() / h * 100.0, ys.max() / h * 100.0
        wid, hei = x1 - x0, y1 - y0
        if wid > 4.6 or hei < 8.5 or hei < wid * 2.2:
            continue
        if y0 > 32 or not (28 <= y1 <= 46):
            continue
        if abs((x0 + x1) / 2.0 - edge) > 5.0:
            continue
        found.append(l)
    if not found:
        notes.append("PERINGATAN %s: tiang tengah (panel %d) tidak ketemu; "
                     "cek gambar garis / tambah titik panel %d manual" % (what, bnum, bnum))
        return
    for l in found:
        own = owner.get(l)
        if own in panel_labels:
            panel_labels[own].discard(l)
        excl_labels.discard(l)
        owner[l] = bnum
        panel_labels.setdefault(bnum, set()).add(l)
    notes.append("INFO %s: tiang tengah panel %d dari %d wilayah" % (what, bnum, len(found)))



def _region_list(lab, bg, owner):
    """Daftar wilayah segmentasi: label, owner (panel/'excl'/None),
    bbox px, area, fill, area_body (% kotak bodi)."""
    h, w = lab.shape
    counts = np.bincount(lab.ravel())
    is_bg = np.zeros(len(counts), bool)
    for l in bg:
        if l < len(counts):
            is_bg[l] = True
    interior = (lab > 0) & ~is_bg[lab]
    ys, xs = np.nonzero(interior)
    if len(xs) == 0:
        return [], (0, w - 1, 0, h - 1)
    bx0, bx1, by0, by1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    BW, BH = bx1 - bx0 + 1, by1 - by0 + 1
    out = []
    for l, sl in enumerate(ndi.find_objects(lab), 1):
        if sl is None or l in bg:
            continue
        area = int(counts[l])
        y0, y1 = sl[0].start, sl[0].stop - 1
        x0, x1 = sl[1].start, sl[1].stop - 1
        out.append(dict(label=l, owner=owner.get(l), area=area,
                        area_body=100.0 * area / (BW * BH),
                        bbox=[x0, y0, x1, y1],
                        fill=area / float((x1 - x0 + 1) * (y1 - y0 + 1))))
    return out, (bx0, bx1, by0, by1)


def _enrich_fb(regs, fb):
    fx0, fx1, fy0, fy1 = fb
    FW, FH = fx1 - fx0 + 1, fy1 - fy0 + 1
    for r in regs:
        x0, y0, x1, y1 = r["bbox"]
        r["fb"] = [100.0 * (x0 - fx0) / FW, 100.0 * (y0 - fy0) / FH,
                   100.0 * (x1 - fx0) / FW, 100.0 * (y1 - fy0) / FH]
        r["cx"] = (r["fb"][0] + r["fb"][2]) / 2.0
        r["cy"] = (r["fb"][1] + r["fb"][3]) / 2.0
        r["fw"] = r["fb"][2] - r["fb"][0]
        r["fh"] = r["fb"][3] - r["fb"][1]
    return regs


def _panel_bbox(regs, panel):
    rs = [r for r in regs if r["owner"] == panel]
    if not rs:
        return None
    return (min(r["bbox"][0] for r in rs), max(r["bbox"][2] for r in rs),
            min(r["bbox"][1] for r in rs), max(r["bbox"][3] for r in rs))


def _is_plate(r):
    return ((r["fill"] > 0.85 and 9 <= r["fw"] <= 26 and 5 <= r["fh"] <= 18 and 41 <= r["cx"] <= 59)
            or (r["fill"] > 0.90 and 24 <= r["fw"] <= 52 and 8 <= r["fh"] <= 18 and 44 <= r["cx"] <= 56))


def detect_grill_bodykit(lab, bg, owner, view):
    """Panel baru (user 2026-12-30): 24 Grill, 25 Body kit depan,
    26 Body kit belakang, 27/28 Body kit kiri/kanan, terpisah dari
    bumper. Deteksi geometris dari wilayah segmentasi yang sekarang
    exclude/tidak berlabel/bagian bawah bumper, diaudit satu-satu ke
    110 model (overlay per model): grill ketemu 105/110 (5 EV memang
    tanpa grill), body kit depan 71/110, belakang 58/110, skirt
    samping 16/110. Yang tidak
    ketemu memang tidak ada garis pemisahnya di lineart (lip menyatu
    bumper / skirt menyatu listplang), jadi tidak dipaksa.
    Return {panel: [label wilayah]}."""
    regs, _bb = _region_list(lab, bg, owner)
    if not regs:
        return {}
    found = {}

    def frame_fb(upper, bumper):
        ub, bb2 = _panel_bbox(regs, upper), _panel_bbox(regs, bumper)
        if not ub or not bb2:
            return None
        return (min(ub[0], bb2[0]), max(ub[1], bb2[1]), ub[2], bb2[3])

    def detect_bk(panel, upper):
        fb = frame_fb(upper, panel)
        if not fb:
            return []
        _enrich_fb(regs, fb)
        bum_area = sum(r["area"] for r in regs if r["owner"] == panel)
        cand = []
        for r in regs:
            if r["owner"] not in (panel, None, "excl"):
                continue
            if not (96.5 <= r["fb"][3] <= 102):
                continue
            if r["fb"][1] < 76 or r["fb"][1] > 98:
                continue
            if r["fh"] < 1.8 or r["fh"] > 22 or r["fw"] < 9:
                continue
            if not (18 <= r["cx"] <= 82):
                continue
            if r["owner"] == "excl" and r["fill"] > 0.7 and r["fw"] < 35:
                continue
            if r["owner"] == panel and r["area"] > 0.38 * bum_area:
                continue
            if r["area_body"] < 0.08 or r["area_body"] > (6.0 if r["owner"] == panel else 3.2):
                continue
            if r["fill"] > 0.93 and r["fw"] > 38 and r["owner"] in (None, "excl"):
                continue
            cand.append(r)
        wide = [r for r in cand if r["fw"] >= 14 and 30 <= r["cx"] <= 70]
        if not wide:
            return []
        top = min(r["fb"][1] for r in wide)
        chosen = [r for r in cand if abs(r["fb"][1] - top) <= 9]
        area = sum(r["area_body"] for r in chosen)
        span = max(r["fb"][2] for r in chosen) - min(r["fb"][0] for r in chosen)
        center = [r for r in chosen if r["fw"] >= 18 and 35 <= r["cx"] <= 65]
        if not (center and span >= 32 and area >= 0.2):
            return []
        return [r["label"] for r in chosen]

    if view == "depan":
        fb = frame_fb(2, 1)
        if fb:
            _enrich_fb(regs, fb)
            kap = _panel_bbox(regs, 2)
            kap_b = 100.0 * (kap[3] - fb[2]) / (fb[3] - fb[2] + 1)
            cand = []
            for r in regs:
                if r["owner"] not in ("excl", None):
                    continue
                if r["area_body"] < 0.02 or not (27 <= r["cx"] <= 73) or r["fw"] > 64:
                    continue
                if r["fb"][3] < kap_b - 6 or r["fb"][1] > 80 or r["fb"][3] > 90:
                    continue
                if _is_plate(r):
                    continue
                cand.append(r)
            chosen = [r for r in cand if r["fb"][1] <= min(kap_b + 17, 62)]
            changed = True
            while changed and chosen:
                changed = False
                cy1 = max(r["fb"][3] for r in chosen)
                cx0 = min(r["fb"][0] for r in chosen)
                cx1 = max(r["fb"][2] for r in chosen)
                for r in cand:
                    if r in chosen:
                        continue
                    overlap = max(0, min(r["fb"][2], cx1) - max(r["fb"][0], cx0))
                    gap_ok = (r["fb"][1] <= cy1 + (14 if (r["fw"] >= 26 and 36 <= r["cx"] <= 64) else 5)
                              and r["fh"] <= 26 and r["area_body"] <= 4.5)
                    if gap_ok and (overlap > 0.25 * min(r["fw"], cx1 - cx0) or cx0 <= r["cx"] <= cx1):
                        chosen.append(r); changed = True
            if chosen:
                ex0 = min(r["fb"][0] for r in chosen) - 2
                ex1 = max(r["fb"][2] for r in chosen) + 2
                ey0 = min(r["fb"][1] for r in chosen) - 2
                ey1 = max(r["fb"][3] for r in chosen) + 2
                for r in regs:
                    if r in chosen or r["owner"] not in ("excl", None):
                        continue
                    if r["area_body"] < 0.01 or _is_plate(r):
                        continue
                    if ex0 <= r["cx"] <= ex1 and ey0 <= r["cy"] <= ey1 and r["fw"] <= ex1 - ex0 + 6:
                        chosen.append(r)
                ex0 -= 1; ex1 += 1; ey0 -= 1; ey1 += 1
                for r in regs:
                    if (r["owner"] == 1 and r["area_body"] < 1.2 and r["fill"] < 0.6
                            and ex0 <= r["fb"][0] and r["fb"][2] <= ex1
                            and ey0 <= r["fb"][1] and r["fb"][3] <= ey1):
                        chosen.append(r)
                area = sum(r["area_body"] for r in chosen)
                span = max(r["fb"][2] for r in chosen) - min(r["fb"][0] for r in chosen)
                if span >= 18 and (area >= 0.25 or (area >= 0.16 and span >= 35)):
                    found[24] = [r["label"] for r in chosen]
        bk = detect_bk(1, 2)
        if bk:
            found[25] = bk
    elif view == "belakang":
        bk = detect_bk(13, 12)
        if bk:
            found[26] = bk
    elif view in ("kiri", "kanan"):
        panel = 16 if view == "kiri" else 17
        lp = _panel_bbox(regs, panel)
        if lp:
            _enrich_fb(regs, lp)
            lp_area = sum(r["area"] for r in regs if r["owner"] == panel)
            cand = []
            for r in regs:
                if r["owner"] not in (panel, None):
                    continue
                if r["fb"][3] < 92 or r["fb"][1] < 38:
                    continue
                if r["fh"] > 62 or r["fh"] < 12 or r["fw"] < 22:
                    continue
                if r["cx"] < 8 or r["cx"] > 92:
                    continue
                if r["owner"] == panel and r["area"] > 0.55 * lp_area:
                    continue
                if r["area_body"] < 0.05:
                    continue
                cand.append(r)
            if cand:
                span = max(r["fb"][2] for r in cand) - min(r["fb"][0] for r in cand)
                if span >= 45:
                    found[27 if view == "kiri" else 28] = [r["label"] for r in cand]
    return found


def assign_grill_bodykit(lab, bg, owner, panel_labels, excl_labels, view, spec, notes, what):
    """Terapkan detect_grill_bodykit: titik eksplisit panel 24-28 di
    model.json menang; matikan dengan "no_grill_bodykit": true."""
    if spec.get("no_grill_bodykit"):
        return
    own = dict(owner)
    for l in excl_labels:
        own.setdefault(l, "excl")
    for panel, labels in detect_grill_bodykit(lab, bg, own, view).items():
        if panel in panel_labels:
            continue
        for l in labels:
            o = owner.get(l)
            if o in panel_labels:
                panel_labels[o].discard(l)
            excl_labels.discard(l)
            owner[l] = panel
            panel_labels.setdefault(panel, set()).add(l)
        notes.append("INFO %s: panel %d %s dari %d wilayah" % (what, panel, PANEL_NAMES[panel], len(labels)))


def build_art_view(model_dir, mid, view, spec, notes):
    what = "%s/%s" % (mid, view)
    art_name = spec.get("art")
    if not art_name:
        raise BuildError("%s: 'art' (file gambar garis) belum diisi" % what)
    art_path = os.path.join(model_dir, art_name)
    if not os.path.exists(art_path):
        raise BuildError("%s: file %s tidak ada" % (what, art_name))
    ink = load_art(art_path, flip=bool(spec.get("_flip")), ink_mode=spec.get("ink", "auto"))
    h, w = ink.shape
    if spec.get("symmetric"):
        spec = expand_symmetric(spec)
    gap = int(spec.get("gap", DEFAULT_GAP))
    div_seg, div_vis = draw_dividers((h, w), spec.get("dividers"))
    if spec.get("_extra_ink") is not None:   # khusus tes
        div_seg = div_seg | spec["_extra_ink"]
    lab, bg = segment(ink | div_seg, gap)

    # --- tentukan wilayah tiap panel
    panel_labels = {}
    owner = {}
    seed_pos = {}
    for n_s, pts in sorted((spec.get("panels") or {}).items(), key=lambda kv: int(kv[0])):
        n = int(n_s)
        if n not in PANEL_NAMES:
            raise BuildError("%s: nomor panel %s tidak dikenal (harus 1-28)" % (what, n_s))
        if not pts:
            raise BuildError("%s: panel %d tidak punya titik" % (what, n))
        for p in pts:
            l = seed_label(lab, p[0], p[1], "%s panel %d" % (what, n))
            if l in bg:
                raise BuildError(
                    "%s: BOCOR. Titik panel %d (%.1f%%, %.1f%%) masuk ke area LUAR mobil. Ada garis siluet yang "
                    "putus di sekitar panel itu. Perbaiki gambar garisnya, atau naikkan \"gap\" (sekarang %d) "
                    "untuk menutup celah kecil." % (what, n, p[0], p[1], gap))
            if l in owner and owner[l] != n:
                other = seed_pos.get(l)
                raise BuildError(
                    "%s: panel %d dan panel %d jatuh di WILAYAH YANG SAMA (titik %s dan [%.1f, %.1f]). Di gambar garis "
                    "tidak ada garis pemisah di antara keduanya. Tambahkan \"dividers\" (garis pemisah tak kasatmata) "
                    "di model.json, mis. \"dividers\": [[[x1,y1],[x2,y2]]], atau naikkan \"gap\" bila garisnya hanya "
                    "putus kecil." % (what, owner[l], n, other, p[0], p[1]))
            owner[l] = n
            seed_pos.setdefault(l, [p[0], p[1]])
            panel_labels.setdefault(n, set()).add(l)

    excl_labels = set()
    for p in (spec.get("exclude") or []):
        l = seed_label(lab, p[0], p[1], "%s exclude" % what)
        if l in bg:
            raise BuildError("%s: titik exclude (%.1f%%, %.1f%%) ada di luar mobil / bocor." % (what, p[0], p[1]))
        if l in owner:
            raise BuildError("%s: titik exclude (%.1f%%, %.1f%%) jatuh di panel %d. Pindahkan titiknya ke "
                             "kaca/lampu/gril/roda." % (what, p[0], p[1], owner[l]))
        excl_labels.add(l)

    assign_b_pillar(lab, bg, owner, panel_labels, excl_labels, view, spec, notes, what)
    assign_grill_bodykit(lab, bg, owner, panel_labels, excl_labels, view, spec, notes, what)

    if view == "atas":
        # Tiang tengah (22/23) hanya panel tampak samping. Di tampak
        # atas stripnya adalah bagian pintu/atap, bukan panel sendiri
        # (March/Mazda2 sempat punya 22/23 di atas, satu-satunya).
        for n in (22, 23):
            if panel_labels.pop(n, None):
                notes.append("INFO %s: tiang tengah panel %d di tampak atas dibuang "
                             "(tiang tengah hanya tampak samping)" % (what, n))

    # --- gambar ID map & exclude
    idimg = np.zeros((h, w, 3), np.uint8)
    for n in sorted(panel_labels):
        idimg[np.isin(lab, list(panel_labels[n]))] = panel_rgb(n)
    exmask = np.isin(lab, list(excl_labels)) if excl_labels else np.zeros((h, w), bool)
    idimg, exmask = strip_wheel_arch(idimg, exmask, ink, view, notes, what)
    present = set(panel_labels)
    if not spec.get("no_rear_separation"):
        rgb_by_panel = {n: panel_rgb(n) for n in range(1, 29)}
        code, exmask, changes = separate_rear_panels(
            _idimg_to_code(idimg, rgb_by_panel), exmask, view)
        if changes:
            idimg = _code_to_idimg(code, rgb_by_panel)
            notes.append(_separation_note(what, changes))
        present = {int(n) for n in np.unique(code) if n}
    panels_meta = {}
    for n in sorted(present):
        rgb = panel_rgb(n)
        m = (idimg == np.array(rgb)).all(axis=2)
        x, y, r = pole(m)
        if n in (22, 23):
            # titik nomor tiang tengah di tengah strip, bukan di kaki strip
            ys, xs = np.nonzero(m)
            x = int(round(xs.mean())); y = int(round((ys.min() + ys.max()) / 2.0))
            if not m[y, x]:
                x, y, r = pole(m)
        area = int(m.sum())
        if area == 0:
            notes.append("PERINGATAN %s: panel %d habis setelah pemisahan bagasi/pilar/quarter." % (what, n))
            continue
        if area < 40:
            notes.append("PERINGATAN %s: panel %d sangat kecil (%d px), cek titiknya." % (what, n, area))
        elif r < 3:
            notes.append("PERINGATAN %s: panel %d sangat tipis (tebal ~%.0f px); nomornya akan menimpa garis." % (what, n, 2 * r))
        panels_meta[str(n)] = {"rgb": list(rgb), "c": [round(100.0 * (x + 0.5) / w, 1), round(100.0 * (y + 0.5) / h, 1)]}
    if len(set(tuple(v["rgb"]) for v in panels_meta.values())) != len(panels_meta):
        raise BuildError("%s: warna ID panel bentrok (bug alat)" % what)

    ex = np.zeros((h, w, 4), np.uint8)
    ex[exmask] = (255, 255, 255, 255)
    line = np.zeros((h, w, 4), np.uint8)
    line[ink | div_vis] = (0, 0, 0, 255)

    unlabeled = [n for n in sorted(TYPICAL.get(view, set())) if str(n) not in panels_meta]
    if unlabeled and not spec.get("allow_missing"):
        notes.append("INFO %s: panel lazim belum diberi titik: %s (abaikan bila memang tidak ada di mobil ini)"
                     % (what, ", ".join("%d %s" % (n, PANEL_NAMES[n]) for n in unlabeled)))

    rect = spec.get("rect") or fit_rect(w, h)
    entry = {"rect": rect, "idmap": {
        "line": data_uri(Image.fromarray(line, "RGBA"), "RGBA"),
        "id": data_uri(Image.fromarray(idimg, "RGB"), "RGB"),
        "exclude": data_uri(Image.fromarray(ex, "RGBA"), "RGBA"),
        "panels": panels_meta}}
    if spec.get("trim"):
        entry["idmap"]["trim"] = spec["trim"]
    return entry, {"ink": ink, "lab": lab, "idimg": idimg, "ex": exmask, "meta": panels_meta, "w": w, "h": h}


def normalize_idmap(idimg, ink, exmask, notes=None, what=""):
    """Rapikan ID map supaya arsiran PERSIS mengikuti garis gambar:
      1. warna panel di luar siluet mobil dibuang (dulu meluber keluar garis),
      2. serpihan kecil (<2% bagian terbesar panel itu) dibuang,
      3. celah tak berwarna di dalam sel garis diisi warna panel terdekat di sel yang sama
         (dulu ada celah putih di sisi dalam garis -> arsiran tidak penuh).
    Pembagian antarpanel yang tidak ada garisnya (hasil coretan manual) dipertahankan apa adanya."""
    h, w = ink.shape
    colors = {}
    flat = idimg.reshape(-1, 3)
    uniq = np.unique(flat, axis=0)
    code = np.zeros((h, w), np.int32)
    rgbs = [None]
    for u in uniq:
        if not u.any():
            continue
        rgbs.append(tuple(int(x) for x in u))
        code[(idimg == u).all(axis=2)] = len(rgbs) - 1
    total = int((code > 0).sum())
    if total == 0:
        return idimg
    lab, bg = segment(ink, DEFAULT_GAP)
    # Siluet = gambar garis dengan celah ditutup (closing). Warna di luar siluet = meluber keluar garis.
    R = 8
    closed = ndi.binary_dilation(ink, iterations=R)
    cl, _n = ndi.label(~closed)
    border = np.unique(np.concatenate([cl[0], cl[-1], cl[:, 0], cl[:, -1]]))
    O = np.isin(cl, border[border > 0])
    sil = ndi.binary_erosion(~O, iterations=R, border_value=1)
    outside = ~sil
    if int((outside & (code > 0)).sum()) > 0.25 * total:
        outside = np.zeros((h, w), bool)
        if notes is not None:
            notes.append("PERINGATAN %s: siluet gambar garis tidak tertutup; pembuangan warna di luar siluet dilewati" % what)
    # sel latar yang tidak bocor (tanpa warna panel berarti) ikut dianggap luar
    for l in bg:
        if int(((lab == l) & (code > 0)).sum()) <= 0.02 * total:
            outside |= (lab == l)
    spill = int(((code > 0) & outside).sum())
    code[outside] = 0
    # serpihan kecil per panel
    for k in range(1, len(rgbs)):
        m = code == k
        cl, n = ndi.label(m)
        if n > 1:
            sizes = ndi.sum(m, cl, range(1, n + 1))
            big = sizes.max()
            for i, sz in enumerate(sizes, 1):
                if sz < 0.02 * big:
                    code[cl == i] = 0
    # isi celah di dalam sel
    filled = 0
    cells = ndi.find_objects(lab)
    for l, sl in enumerate(cells, 1):
        if sl is None or l in bg:
            continue
        cell = lab[sl] == l
        sub = code[sl]
        have = cell & (sub > 0)
        miss = cell & (sub == 0) & ~exmask[sl] & ~ink[sl] & ~outside[sl]
        if not have.any() or not miss.any():
            continue
        if (cell & exmask[sl]).sum() > 0.5 * cell.sum():
            continue          # sel kaca/lampu: jangan diperluas
        dist, (iy, ix) = ndi.distance_transform_edt(~have, return_indices=True)
        take = miss & (dist <= 12)
        sub[take] = sub[iy[take], ix[take]]
        filled += int(take.sum())
    out = np.zeros((h, w, 3), np.uint8)
    for k in range(1, len(rgbs)):
        out[code == k] = rgbs[k]
    if notes is not None and (spill or filled):
        notes.append("INFO %s: ID map dirapikan (buang %d px di luar siluet, isi %d px celah)" % (what, spill, filled))
    return out


def strip_wheel_arch(idimg, exmask, ink, view, notes=None, what=""):
    """Buang warna panel di zona spakbor (antara ban dan garis lengkung roda) tampilan samping.

    Di banyak gambar, pita kosong di dalam lengkung roda ikut terwarnai panel
    fender/quarter sehingga ikut terarsir cat full/poles, padahal itu bukan
    panel cat. Deteksi roda dari komponen exclude besar di bawah, lalu scan
    radial: segmen panel di antara garis luar ban dan garis lengkung berikutnya
    dipindah ke exclude. Fender di luar garis lengkung tidak disentuh; bila
    lengkungnya sudah putih/exclude (atau tidak ada pita kosong), tidak berubah.
    Komponen panel kecil yang bocor ke dalam roda juga dibuang."""
    if view not in ("kiri", "kanan"):
        return idimg, exmask
    h, w = ink.shape
    panel = idimg.any(axis=2)
    if not panel.any() or not exmask.any():
        return idimg, exmask
    lab, n = ndi.label(exmask)
    wheels = []
    for i in range(1, n + 1):
        m = lab == i
        a = int(m.sum())
        if a < 0.003 * h * w:
            continue
        ys, xs = np.nonzero(m)
        bw, bh = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
        cx, cy = float(xs.mean()), float(ys.mean())
        if cy < 0.62 * h or ys.max() < 0.8 * h or bw < 0.05 * w or not (0.55 < bw / bh < 1.8):
            continue
        wheels.append((cx, cy, bw / 2.0, bh / 2.0, a))
    wheels.sort(key=lambda t: -t[4])
    keep = []
    for t in wheels:
        if all(abs(t[0] - k[0]) > 0.5 * t[2] for k in keep):
            keep.append(t)
    keep = keep[:4]
    if not keep:
        return idimg, exmask
    removed = np.zeros((h, w), bool)
    for cx, cy, rx, ry, _a in keep:
        R = (rx + ry) / 2.0
        for deg in np.arange(-175, -4, 0.5):
            th = np.radians(deg)
            dx, dy = np.cos(th), np.sin(th)
            rs = np.arange(0.35 * R, 1.9 * R, 0.5)
            xs = np.clip(np.round(cx + dx * rs).astype(int), 0, w - 1)
            ys = np.clip(np.round(cy + dy * rs).astype(int), 0, h - 1)
            cls = np.zeros(len(rs), int)          # 0 kosong, 1 garis, 2 exclude, 3 panel
            cls[exmask[ys, xs]] = 2
            cls[panel[ys, xs]] = 3
            cls[ink[ys, xs]] = 1
            segs, s = [], 0
            for j in range(1, len(rs) + 1):
                if j == len(rs) or cls[j] != cls[s]:
                    segs.append((int(cls[s]), s, j - 1)); s = j
            for idx, (c, s, e) in enumerate(segs):
                # garis luar ban: segmen garis di sekitar R, sebelumnya exclude/kosong
                if c == 1 and 0.8 * R < rs[s] < 1.25 * R and idx > 0 and segs[idx - 1][0] in (2, 0):
                    if idx + 2 < len(segs):
                        c2, s2, e2 = segs[idx + 1]
                        c3, s3, _e3 = segs[idx + 2]
                        if c2 == 3 and c3 == 1 and rs[e2] - rs[s2] <= 0.5 * R and rs[s3] < 1.75 * R:
                            removed[ys[s2:e2 + 1], xs[s2:e2 + 1]] = True
                    break
    removed &= panel & ~ink
    if removed.any():
        removed = ndi.binary_dilation(removed, iterations=2) & panel & ~ink
    # serpihan panel kecil di dalam roda / annulus lengkung yang menempel exclude
    lab3, _n3 = ndi.label(panel & ~ink)
    yy, xx = np.mgrid[0:h, 0:w]
    for cx, cy, rx, ry, _a in keep:
        R = (rx + ry) / 2.0
        ann = (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 < 2.1) & (yy < cy + 0.3 * R)
        for i in np.unique(lab3[ann & panel]):
            if i == 0:
                continue
            m = lab3 == i
            area = int(m.sum())
            if area < 600 and int((m & ann).sum()) > 0.7 * area and ndi.binary_dilation(m, iterations=2)[exmask].any():
                removed |= m
    removed &= panel & ~ink
    if not removed.any():
        return idimg, exmask
    out = idimg.copy()
    out[removed] = 0
    if notes is not None:
        notes.append("INFO %s: spakbor dibersihkan (%d px panel di antara ban dan lengkung roda -> exclude)"
                     % (what, int(removed.sum())))
    return out, exmask | removed


# ---------------------------------------------------------------- pisah bagasi/pilar/quarter
def _code_bbox(mask):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    return int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())


def _idimg_to_code(idimg, rgb_by_panel):
    # lewat warna unik saja (jauh lebih cepat daripada membandingkan 23 panel)
    by_rgb = {tuple(rgb): int(n) for n, rgb in rgb_by_panel.items()}
    flat = idimg.reshape(-1, 3)
    uniq, inv = np.unique(flat, axis=0, return_inverse=True)
    lut = np.array([by_rgb.get(tuple(int(v) for v in u), 0) for u in uniq], np.uint8)
    return lut[inv].reshape(idimg.shape[:2])


def _code_to_idimg(code, rgb_by_panel):
    lut = np.zeros((256, 3), np.uint8)
    for n, rgb in rgb_by_panel.items():
        lut[int(n)] = rgb
    return lut[code]


def separate_rear_panels(code0, ex0, view):
    """Pisahkan bagasi (12) / pilar belakang (20/21) / quarter (9/10) yang nyambung.

    Di banyak model wilayah hasil seed melebar ke panel tetangga: bagasi tampak
    belakang melebar sampai tepi bodi (wrap quarter), pilar membentuk lengkung
    di atas kaca belakang / turun ke bumper, quarter samping naik menutupi
    rangka kaca belakang, pilar/bagasi samping menjalar di atap, dan di tampak
    atas pilar melintang / quarter menjalar ke pintu. Aturan geometris ini
    (ambang relatif terhadap kotak bodi, tanpa garis buatan yang terlihat)
    memindahkan piksel yang jelas di luar daerah panelnya:

    - belakang: quarter/pintu tidak dibaca (-> putih/exclude); bagasi di
      samping kaca belakang -> pilar; strip tepi luar bagasi di bawah kaca
      -> putih (wrap quarter); pilar hanya strip samping, lengkung di atas
      kaca -> atap, yang menimpa kaca / turun di bawah dasar kaca -> putih;
      pilar yang tertukar sisi ditukar ke nomor sisi yang benar.
    - kiri/kanan: quarter di atas dasar kaca samping belakang / di belakang
      kaca itu -> pilar; pilar di bawah beltline -> quarter; pilar/bagasi
      yang menjalar di strip atap ke depan -> atap; bagasi samping hanya
      strip tepi belakang; pilar yang menjalar melewati tepi depan quarter
      -> atap/putih.
    - atas: pilar hanya strip samping daerah belakang (yang melintang ->
      putih, sisi tertukar ditukar); bagasi hanya daerah belakang; bumper
      belakang hanya strip paling belakang (permukaan miring di depannya
      adalah bagasi); quarter hanya 38% belakang, ke depan -> pintu belakang.

    Pickup (bak/tailgate memang selebar bodi, quarter = sisi bak yang panjang)
    dikecualikan per tampilan dengan "no_rear_separation": true di model.json.
    Return (code, exmask, changes) dengan changes {(dari, ke): piksel};
    ke=0 berarti dipindah ke exclude/putih."""
    code = code0.copy(); ex = ex0.copy(); changes = {}
    if view not in ("kiri", "kanan", "belakang", "atas"):
        return code, ex, changes
    # hanya bila panel belakang memang ada di tampilan ini (seed belum lengkap
    # biar ditangani peringatan panel lazim, bukan ditebak di sini)
    if view == "belakang" and not np.isin(code, [12, 20, 21]).any():
        return code, ex, changes
    if view in ("kiri", "kanan") and not np.isin(code, [12, 20, 21]).any():
        return code, ex, changes
    if view == "atas" and not np.isin(code, [9, 10, 12, 20, 21]).any():
        return code, ex, changes

    def move(mask, to):
        nonlocal ex
        mask = mask & (code != to)
        if not mask.any():
            return
        for f in np.unique(code[mask]):
            k = (int(f), int(to))
            changes[k] = changes.get(k, 0) + int((mask & (code == f)).sum())
        if to == 0:
            ex = ex | mask; code[mask] = 0
        else:
            code[mask] = to; ex = ex & ~mask

    bb = _code_bbox((code > 0) & (code != 14) & (code != 15))  # bodi tanpa spion
    if bb is None:
        return code, ex, changes
    x0, x1, y0, y1 = bb; W = x1 - x0 + 1; H = y1 - y0 + 1
    yy, xx = np.mgrid[0:code.shape[0], 0:code.shape[1]]

    if view == "belakang":
        move(np.isin(code, [7, 8, 9, 10]), 0)
        # kaca belakang: komponen exclude besar di tengah atas
        lab, n = ndi.label(ex); glass = []
        for i in range(1, n + 1):
            m = lab == i; a = int(m.sum())
            if a < 0.004 * W * H:
                continue
            ys, xs = np.nonzero(m)
            if not (x0 + 0.30 * W <= xs.mean() <= x0 + 0.70 * W):
                continue
            if ys.min() > y0 + 0.35 * H or ys.mean() > y0 + 0.55 * H:
                continue
            if xs.max() - xs.min() < 0.25 * W:
                continue
            glass.append((xs.min(), xs.max(), ys.min(), ys.max()))
        if glass:
            gx0 = min(g[0] for g in glass); gx1 = max(g[1] for g in glass)
            gy0 = min(g[2] for g in glass); gy1 = max(g[3] for g in glass)
        else:
            gx0, gx1 = x0 + 0.22 * W, x1 - 0.22 * W
            gy0, gy1 = y0 + 0.08 * H, y0 + 0.40 * H
        # pilar tertukar sisi (satu wilayah melingkungi kaca) -> nomor sisi benar
        move((code == 20) & (xx > x0 + 0.5 * W), 21)
        move((code == 21) & (xx < x0 + 0.5 * W), 20)
        # bagasi di samping kaca -> pilar (strip samping saja; rangka pintu
        # bagasi yang menempel kaca tetap bagasi)
        side = (code == 12) & (yy < gy1 - 0.02 * H)
        move(side & (xx < gx0 - 0.015 * W) & (xx < x0 + 0.18 * W), 20)
        move(side & (xx > gx1 + 0.015 * W) & (xx > x1 - 0.18 * W), 21)
        # strip tepi luar bagasi di bawah kaca = wrap quarter -> putih
        low = (code == 12) & (yy >= gy1 - 0.02 * H)
        move(low & ((xx < x0 + 0.085 * W) | (xx > x1 - 0.085 * W)), 0)
        # pilar: lengkung di atas kaca -> atap; menimpa kaca -> putih;
        # turun jauh di bawah dasar kaca (wrap quarter/bumper) -> putih
        for p, inner in ((20, xx >= x0 + 0.20 * W), (21, xx <= x1 - 0.20 * W)):
            move((code == p) & inner & (yy < gy0), 11)
            move((code == p) & inner & (yy >= gy0) & (yy <= gy1), 0)
            move((code == p) & (yy > gy1 + 0.06 * H), 0)

    elif view in ("kiri", "kanan"):
        q, pilar = (9, 20) if view == "kiri" else (10, 21)
        c1 = np.nonzero(code == 1)[1]
        front_left = len(c1) == 0 or c1.mean() < (x0 + x1) / 2.0
        s = (xx - x0) / W if front_left else (x1 - xx) / W  # 0 depan, 1 belakang
        # beltline = dasar kaca samping (komponen exclude besar di atas)
        lab, n = ndi.label(ex); bottoms = []; rear_glass = None
        for i in range(1, n + 1):
            m = lab == i; a = int(m.sum())
            if a < 0.006 * W * H:
                continue
            ys, xs = np.nonzero(m)
            if ys.min() > y0 + 0.45 * H or ys.max() > y0 + 0.62 * H:
                continue
            smin = (xs.min() - x0) / W if front_left else (x1 - xs.max()) / W
            smax = (xs.max() - x0) / W if front_left else (x1 - xs.min()) / W
            if (smin + smax) / 2.0 < 0.25:
                continue
            bottoms.append(ys.max())
            if smin > 0.58 and (rear_glass is None or a > rear_glass[0]):
                rear_glass = (a, ys.min(), ys.max(), smin, smax)
        belt = float(np.median(bottoms)) if bottoms else y0 + 0.48 * H
        belt = min(max(belt, y0 + 0.30 * H), y0 + 0.60 * H)
        if rear_glass:
            _a, _rgy0, rgy1, _rgs0, rgs1 = rear_glass
            move((code == q) & (yy < rgy1 - 0.02 * H), pilar)
            move((code == q) & (s > rgs1 + 0.01) & (yy < belt), pilar)
        else:
            move((code == q) & (yy < belt - 0.02 * H), pilar)
        move((code == pilar) & (yy > belt + 0.05 * H), q)
        # menjalar di strip atap ke depan -> atap
        top = yy < y0 + 0.055 * H
        move((code == pilar) & top & (s < 0.86), 11)
        move((code == 12) & top & (s < 0.88), 11)
        # bagasi samping hanya strip tepi belakang
        move((code == 12) & (s < 0.84) & (yy < belt), pilar)
        move((code == 12) & (s < 0.84), q)
        # pilar menjalar ke depan melewati tepi depan quarter -> atap/putih
        qs = s[(code == q) & (yy > belt)]
        if len(qs) > 200:
            qfront = float(np.percentile(qs, 2))
            move((code == pilar) & (s < qfront - 0.03) & (yy < y0 + 0.22 * H), 11)
            move((code == pilar) & (s < qfront - 0.03), 0)
        move((code == pilar) & (s < 0.55), 0)

    elif view == "atas":
        r1 = np.nonzero(code == 1)[0]
        front_top = len(r1) == 0 or r1.mean() < (y0 + y1) / 2.0
        s = (yy - y0) / H if front_top else (y1 - yy) / H  # 0 depan, 1 belakang
        # pilar tertukar sisi -> nomor benar; yang melintang di tengah -> putih
        move((code == 20) & (xx > x1 - 0.20 * W), 21)
        move((code == 21) & (xx < x0 + 0.20 * W), 20)
        move((code == 20) & (xx >= x0 + 0.20 * W), 0)
        move((code == 21) & (xx <= x1 - 0.20 * W), 0)
        move(np.isin(code, [20, 21]) & (s < 0.58), 11)
        move((code == 12) & (s < 0.80), 0)                    # bagasi daerah belakang saja
        move((code == 13) & (s < 0.90) & (s >= 0.72), 12)     # permukaan miring = bagasi
        move((code == 13) & (s < 0.72), 0)
        move((code == 9) & (s < 0.62), 7)                     # quarter 38% belakang saja
        move((code == 10) & (s < 0.62), 8)
    return code, ex, changes


def _separation_note(what, changes):
    tot = sum(changes.values())
    parts = ", ".join("%d->%s %dpx" % (a, b if b else "putih", v)
                      for (a, b), v in sorted(changes.items(), key=lambda kv: -kv[1])[:6])
    return "INFO %s: pisah bagasi/pilar/quarter %d px (%s)" % (what, tot, parts)

def build_prebuilt_view(model_dir, mid, view, spec, notes=None):
    what = "%s/%s" % (mid, view)
    f = spec.get("files") or {}
    out = {}
    for part in ("line", "id", "exclude"):
        p = os.path.join(model_dir, f.get(part, ""))
        if not f.get(part) or not os.path.exists(p):
            raise BuildError("%s: file %s untuk '%s' tidak ada" % (what, f.get(part), part))
        out[part] = file_uri(p)
    # titik nomor harus berada DI DALAM panelnya; bila tidak, hitung ulang dari ID map
    idimg = np.array(Image.open(os.path.join(model_dir, f["id"])).convert("RGB"))
    exa = np.array(Image.open(os.path.join(model_dir, f["exclude"])).convert("RGBA"))[..., 3] > 0
    h, w = idimg.shape[:2]
    panels = {}
    for n, m in spec["panels"].items():
        m = dict(m)
        region = (idimg == np.array(m["rgb"])).all(axis=2)
        cx = min(w - 1, max(0, int(m["c"][0] / 100.0 * w)))
        cy = min(h - 1, max(0, int(m["c"][1] / 100.0 * h)))
        if region.any() and (not region[cy, cx] or exa[cy, cx]):
            x, y, _ = pole(region & ~exa)
            m["c"] = [float(round(100.0 * (x + 0.5) / w, 1)), float(round(100.0 * (y + 0.5) / h, 1))]
            if notes is not None:
                notes.append("INFO %s: titik nomor panel %s di luar panelnya, dipindah otomatis ke %s" % (what, n, m["c"]))
        panels[n] = m
    if view == "atas":
        for n in ("22", "23"):
            m = panels.pop(n, None)
            if m:
                idimg[(idimg == np.array(m["rgb"])).all(axis=2)] = 0
                if notes is not None:
                    notes.append("INFO %s: tiang tengah panel %s di tampak atas dibuang "
                                 "(tiang tengah hanya tampak samping)" % (what, n))
    out["panels"] = panels
    # rapikan ID map terhadap garisnya (arsiran tidak keluar garis dan penuh sampai garis)
    inkarr = np.array(Image.open(os.path.join(model_dir, f["line"])).convert("RGBA"))[..., 3] >= 128
    if inkarr.shape == idimg.shape[:2] and not spec.get("raw_idmap"):
        fixed = normalize_idmap(idimg, inkarr, exa, notes, what)
        fixed, exa2 = strip_wheel_arch(fixed, exa, inkarr, view, notes, what)
        if not spec.get("no_rear_separation"):
            rgb_by_panel = {int(n): tuple(m["rgb"]) for n, m in panels.items()}
            code, exa3, changes = separate_rear_panels(
                _idimg_to_code(fixed, rgb_by_panel), exa2, view)
            if changes:
                used = {tuple(v) for v in rgb_by_panel.values()}
                for n in (int(v) for v in np.unique(code) if v):
                    if n not in rgb_by_panel:
                        rgb = panel_rgb(n)
                        while rgb in used:
                            rgb = ((rgb[0] + 37) % 251 + 4, rgb[1], rgb[2])
                        rgb_by_panel[n] = rgb; used.add(rgb)
                        panels[str(n)] = {"rgb": list(rgb), "c": [0, 0]}
                for n in list(panels):
                    if not (code == int(n)).any():
                        del panels[n]
                fixed = _code_to_idimg(code, rgb_by_panel)
                exa2 = exa3
                if notes is not None:
                    notes.append(_separation_note(what, changes))
        out["id"] = data_uri(Image.fromarray(fixed, "RGB"), "RGB")
        if exa2 is not exa:
            eximg = np.zeros((h, w, 4), np.uint8)
            eximg[exa2] = (255, 255, 255, 255)
            out["exclude"] = data_uri(Image.fromarray(eximg, "RGBA"), "RGBA")
            for n, m in panels.items():
                region = (fixed == np.array(m["rgb"])).all(axis=2)
                cx = min(w - 1, max(0, int(m["c"][0] / 100.0 * w)))
                cy = min(h - 1, max(0, int(m["c"][1] / 100.0 * h)))
                if region.any() and (not region[cy, cx] or exa2[cy, cx]):
                    x, y, _ = pole(region & ~exa2)
                    m["c"] = [float(round(100.0 * (x + 0.5) / w, 1)), float(round(100.0 * (y + 0.5) / h, 1))]
    if spec.get("trim"):
        out["trim"] = spec["trim"]
    return {"rect": spec["rect"], "idmap": out}


# ---------------------------------------------------------------- preview / saran
def _font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def render_preview(info, path):
    h, w = info["h"], info["w"]
    img = np.full((h, w, 3), 255, np.uint8)
    img[info["idimg"].any(axis=2)] = info["idimg"][info["idimg"].any(axis=2)]
    img[info["ex"]] = (205, 210, 216)
    img[info["ink"]] = (0, 0, 0)
    im = Image.fromarray(img, "RGB")
    d = ImageDraw.Draw(im)
    f = _font(max(14, w // 40))
    for n, m in info["meta"].items():
        cx, cy = m["c"][0] / 100.0 * w, m["c"][1] / 100.0 * h
        r = max(10, w // 55)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(17, 17, 17), outline=(255, 255, 255), width=2)
        d.text((cx, cy), n, fill=(255, 255, 255), font=f, anchor="mm")
    im.save(path)


def render_suggest(model_dir, mid, view, spec, outdir):
    ink = load_art(os.path.join(model_dir, spec["art"]), flip=bool(spec.get("_flip")), ink_mode=spec.get("ink", "auto"))
    h, w = ink.shape
    dseg, _ = draw_dividers((h, w), spec.get("dividers"))
    lab, bg = segment(ink | dseg, int(spec.get("gap", DEFAULT_GAP)))
    ids = [i for i in np.unique(lab) if i != 0 and int(i) not in bg]
    rng = np.random.default_rng(7)
    img = np.full((h, w, 3), 255, np.uint8)
    rows = []
    for i in ids:
        m = lab == i
        a = int(m.sum())
        if a < 30:
            continue
        img[m] = rng.integers(110, 240, 3)
        x, y, r = pole(m)
        rows.append((a, int(i), x, y))
    img[ink] = (0, 0, 0)
    img[dseg & ~ink] = (200, 0, 0)   # pemisah tak kasatmata tampil merah
    im = Image.fromarray(img, "RGB")
    dr = ImageDraw.Draw(im)
    f = _font(max(13, w // 55))
    rows.sort(reverse=True)
    print("Wilayah tertutup di %s/%s (urut dari terbesar). Salin titiknya ke model.json:" % (mid, view))
    print("  no | luas%%  | titik [x%%, y%%]")
    for k, (a, i, x, y) in enumerate(rows, 1):
        px, py = round(100.0 * x / w, 1), round(100.0 * y / h, 1)
        print("  %2d | %5.2f | [%s, %s]" % (k, 100.0 * a / (w * h), px, py))
        dr.text((x, y), str(k), fill=(160, 0, 0), font=f, anchor="mm")
    os.makedirs(outdir, exist_ok=True)
    p = os.path.join(outdir, "%s.wilayah.png" % view)
    im.save(p)
    print("Peta wilayah: %s" % os.path.relpath(p, ROOT))


# ---------------------------------------------------------------- model.json
def load_models(only=None):
    models = {}
    if not os.path.isdir(MODELS_DIR):
        return models
    for name in sorted(os.listdir(MODELS_DIR)):
        d = os.path.join(MODELS_DIR, name)
        mj = os.path.join(d, "model.json")
        if name.startswith("_") or not os.path.isfile(mj):
            continue
        with open(mj, encoding="utf-8") as f:
            spec = json.load(f)
        if spec.get("id") != name:
            raise BuildError("car-models/%s/model.json: \"id\" harus sama dengan nama folder (%s)" % (name, name))
        models[name] = (d, spec)
    return models


def build_model(d, spec, notes, preview):
    mid = spec["id"]
    result = {}
    views = spec.get("views") or {}
    for v in views:
        if v not in VIEWS:
            raise BuildError("%s: tampilan '%s' tidak dikenal (kiri/kanan/depan/belakang/atas)" % (mid, v))
    missing = [v for v in VIEWS if v not in views]
    if missing:
        raise BuildError("%s: tampilan belum lengkap: %s (app butuh kelima tampilan)" % (mid, ", ".join(missing)))
    resolved = {}
    for v in VIEWS:
        s = views[v]
        if s.get("mirror_from"):
            src = views[s["mirror_from"]]
            if src.get("mirror_from") or spec.get("prebuilt"):
                raise BuildError("%s/%s: mirror_from harus menunjuk tampilan yang bukan hasil cermin" % (mid, v))
            m = mirror_spec(src)
            for k, val in s.items():  # override lokal (rect, gap, dll.)
                if k != "mirror_from":
                    m[k] = val
            s = m
        resolved[v] = s
    pdir = os.path.join(d, "_preview")
    for v in VIEWS:
        s = resolved[v]
        if spec.get("prebuilt"):
            result[v] = build_prebuilt_view(d, mid, v, s, notes)
        else:
            entry, info = build_art_view(d, mid, v, s, notes)
            result[v] = entry
            if preview:
                os.makedirs(pdir, exist_ok=True)
                render_preview(info, os.path.join(pdir, "%s.png" % v))
    return result


def js_pack(pack):
    body = json.dumps(pack, separators=(",", ":"), ensure_ascii=False, sort_keys=True)
    return ("/* DIHASILKAN oleh tools/build_models.py dari car-models/. JANGAN diedit manual. */\n"
            "var MODEL_PACK=" + body + ";\n")


# ---------------------------------------------------------------- cek registry
def node_json(js_path, expr):
    if not shutil.which("node"):
        return None
    code = "var fs=require('fs');var vm=require('vm');var c={};vm.createContext(c);" \
           "vm.runInContext(fs.readFileSync(%s,'utf8'),c);process.stdout.write(JSON.stringify(vm.runInContext(%s,c)));" % (json.dumps(js_path), json.dumps(expr))
    return json.loads(subprocess.check_output(["node", "-e", code], cwd=ROOT).decode("utf-8"))


def check_registry(pack_ids, notes):
    errors = []
    if not os.path.exists(REGISTRY):
        return ["models/registry.js tidak ada"]
    reg = node_json(REGISTRY, "typeof MODEL_REGISTRY==='undefined'?null:MODEL_REGISTRY")
    if reg is None:
        notes.append("INFO: node tidak ditemukan / registry kosong, cek registry dilewati")
        return errors
    legacy_ids = set()
    if os.path.exists(LEGACY):
        with open(LEGACY, encoding="utf-8") as f:
            txt = f.read()
        legacy_ids = set(json.loads(txt[txt.index("var LEGACY_MODELS=") + len("var LEGACY_MODELS="):txt.rindex(";")]).keys())
    known = set(pack_ids) | legacy_ids
    fams = {e["family"] for e in reg if not e.get("alias")}
    used = set()
    for i, e in enumerate(reg):
        tag = "registry[%d] %s" % (i, e.get("alias") or e.get("family"))
        if not e.get("match"):
            errors.append("%s: 'match' kosong" % tag)
        if e.get("alias"):
            if e.get("family") not in fams:
                errors.append("%s: alias menunjuk family '%s' yang tidak ada" % (tag, e.get("family")))
            continue
        if e.get("single"):
            used.add(e["single"]["id"])
            if e["single"]["id"] not in known:
                errors.append("%s: gambar '%s' tidak ada di car-models/ maupun legacy.js" % (tag, e["single"]["id"]))
        elif e.get("gens"):
            prev = -1
            for g in e["gens"]:
                used.add(g["id"])
                if g["id"] not in known:
                    errors.append("%s: gambar '%s' tidak ada di car-models/ maupun legacy.js" % (tag, g["id"]))
                if g["until"] <= prev:
                    errors.append("%s: 'until' harus naik (lama -> baru)" % tag)
                prev = g["until"]
            if e["gens"][-1]["until"] < 9999:
                errors.append("%s: generasi terakhir harus until:9999" % tag)
            if e.get("fallbackGen") is not None and not (0 <= e["fallbackGen"] < len(e["gens"])):
                errors.append("%s: fallbackGen di luar jangkauan" % tag)
        else:
            errors.append("%s: harus punya 'gens' atau 'single' (atau 'alias')" % tag)
    for mid in pack_ids:
        if mid not in used:
            notes.append("PERINGATAN: model car-models/%s belum dipakai di models/registry.js (tidak akan pernah terdeteksi)" % mid)
    return errors


def check_pack_fresh(pack):
    """Bandingkan pack.js yang ada dengan hasil build (rect, panel, warna, titik nomor; bukan byte gambar,
    karena encoder WebP bisa beda antar versi Pillow)."""
    if not os.path.exists(PACK):
        return "pack.js belum ada"
    with open(PACK, encoding="utf-8") as f:
        txt = f.read()
    cur = json.loads(txt[txt.index("var MODEL_PACK=") + len("var MODEL_PACK="):txt.rindex(";")])
    def sig(p):
        return {m: {v: {"rect": e["rect"], "panels": e["idmap"]["panels"], "trim": e["idmap"].get("trim")}
                    for v, e in views.items()} for m, views in p.items()}
    a, b = sig(cur), sig(pack)
    if set(a) != set(b):
        return "daftar model beda: %s" % sorted(set(a) ^ set(b))
    for m in b:
        if set(a[m]) != set(b[m]):
            return "isi model %s beda dari car-models/%s/model.json" % (m, m)
        for v in b[m]:
            ea, eb = a[m][v], b[m][v]
            if ea["rect"] != eb["rect"] or ea["trim"] != eb["trim"] or \
                    set(ea["panels"]) != set(eb["panels"]):
                return "isi model %s beda dari car-models/%s/model.json" % (m, m)
            for n in eb["panels"]:
                # Titik nomor ("c", pole) tidak dibandingkan: EDT scipy
                # berubah antar versi dan titiknya bisa melompat ke lobus
                # lain panel yang sama (Camry atas 81,4 vs 81,2; Jazz GK5
                # atas panel 12 43,5 vs 66,2) sehingga --check di CI gagal
                # palsu. Identitas panel (set panel + warna + rect + trim)
                # tetap dibandingkan persis.
                if ea["panels"][n]["rgb"] != eb["panels"][n]["rgb"]:
                    return "isi model %s beda dari car-models/%s/model.json" % (m, m)
    return None


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="Bangun library model mobil 2D")
    ap.add_argument("--check", action="store_true", help="validasi saja, tanpa menulis pack.js")
    ap.add_argument("--only", help="id model: preview hanya model ini")
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--suggest", nargs=2, metavar=("ID", "TAMPILAN"), help="peta wilayah bernomor untuk membantu mengisi titik panel")
    a = ap.parse_args(argv)

    try:
        models = load_models()
        if a.suggest:
            mid, view = a.suggest
            if mid not in models:
                raise BuildError("car-models/%s/model.json tidak ada" % mid)
            d, spec = models[mid]
            s = (spec.get("views") or {}).get(view)
            if not s:
                raise BuildError("tampilan %s belum ada di model.json" % view)
            if s.get("mirror_from"):
                s = mirror_spec(spec["views"][s["mirror_from"]])
            render_suggest(d, mid, view, s, os.path.join(d, "_preview"))
            return 0

        notes, pack = [], {}
        for mid, (d, spec) in models.items():
            pack[mid] = build_model(d, spec, notes, preview=not a.no_preview and not a.check and (a.only in (None, mid)))
        errors = check_registry(list(pack), notes)
        for n in notes:
            print(n)
        if errors:
            for e in errors:
                print("ERROR:", e)
            return 1
        if a.check:
            stale = check_pack_fresh(pack)
            if stale:
                print("ERROR: pack.js kedaluwarsa (%s). Jalankan: python3 tools/build_models.py" % stale)
                return 1
            print("OK: %d model di car-models/ valid dan pack.js up to date." % len(pack))
            return 0
        os.makedirs(os.path.dirname(PACK), exist_ok=True)
        with open(PACK, "w", encoding="utf-8", newline="\n") as f:
            f.write(js_pack(pack))
        print("OK: %d model -> %s (%d KB)" % (len(pack), os.path.relpath(PACK, ROOT), os.path.getsize(PACK) // 1024))
        return 0
    except BuildError as e:
        print("ERROR:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())

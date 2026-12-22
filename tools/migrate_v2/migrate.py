#!/usr/bin/env python3
"""Migrasi satu kali: index.html monolit -> index.html (logika) + models/ + car-models/.

Dijalankan dari root repo:  python3 tools/migrate_v2/migrate.py

Yang dikerjakan (semua deterministik, aman dijalankan ulang):
  1. Data gambar model dipindah keluar dari index.html:
       - Agya (format ID map)  -> car-models/agya/  (file webp apa adanya)
       - 14 model lama         -> app/src/main/assets/models/legacy.js (isi sama persis)
  2. index.html diperbaiki lewat potongan kode di tools/migrate_v2/snippets/
       - deteksi model membaca models/registry.js
       - cache arsiran tidak lagi bentrok antar tampilan/model
       - tap di garis panel memilih panel terdekat (bukan "label terdekat")
       - huruf titik (A, B, C) stabil menurut urutan tap
       - penanda nomor/huruf satu fungsi untuk layar dan label cetak
  3. models/pack.js dibangun oleh tools/build_models.py (dipanggil di sini).
"""
import base64, json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ASSETS = os.path.join(ROOT, "app", "src", "main", "assets")
INDEX = os.path.join(ASSETS, "index.html")
SNIP = os.path.join(ROOT, "tools", "migrate_v2", "snippets")


def snippet(name):
    with open(os.path.join(SNIP, name), encoding="utf-8") as f:
        return f.read()


def once(s, old, new, label):
    n = s.count(old)
    if n != 1:
        sys.exit("GAGAL [%s]: anchor ditemukan %d kali (harus 1)" % (label, n))
    return s.replace(old, new)


def between(s, start, end, new, label, keep_end=True):
    """Ganti teks dari `start` sampai sebelum `end` (end tetap ada)."""
    if s.count(start) != 1:
        sys.exit("GAGAL [%s]: start ditemukan %d kali" % (label, s.count(start)))
    i = s.index(start)
    j = s.index(end, i + len(start))
    return s[:i] + new + (s[j:] if keep_end else s[j + len(end):])


def remove_point_loops(s, replacement_for_canvas):
    """Hapus 3 loop `sortedWork(car).forEach(... it.kind!=="point" ...)`.
    Dua di svgDiagram dihapus; satu di drawDiagramCanvas ikut terganti."""
    pat = re.compile(r'( *)sortedWork\(car\)\.forEach\(function\(it\)\{\n\1  if\(it\.kind!=="point"\|\|it\.point\.view!==view\)return;\n')
    count = 0
    pos = 0
    while True:
        m = pat.search(s, pos)
        if not m:
            break
        ind = m.group(1)
        end_marker = "\n" + ind + "});\n"
        j = s.index(end_marker, m.end()) + len(end_marker)
        s = s[:m.start()] + s[j:]
        pos = m.start()
        count += 1
    return s, count


def main():
    with open(INDEX, encoding="utf-8") as f:
        s = f.read()

    if 'var IMG_TEMPLATES={"agya"' not in s:
        print("index.html sudah dimigrasi (tidak ada data model tertanam). Tidak ada yang dilakukan.")
        return

    # ---- 1. pindahkan data gambar -------------------------------------
    a = s.index("var IMG_TEMPLATES=")
    b = s.index(";\nvar IMG_CACHE", a)
    data = json.loads(s[a + len("var IMG_TEMPLATES="):b])

    agya = data.pop("agya")
    out = os.path.join(ROOT, "car-models", "agya")
    os.makedirs(out, exist_ok=True)
    views = {}
    for view, V in agya.items():
        M = V["idmap"]
        files = {}
        for part in ("line", "id", "exclude"):
            raw = base64.b64decode(M[part].split(",", 1)[1])
            fn = "%s.%s.webp" % (view, part)
            with open(os.path.join(out, fn), "wb") as fh:
                fh.write(raw)
            files[part] = fn
        entry = {"rect": V["rect"], "files": files, "panels": M["panels"]}
        if view == "depan":
            # dulu di-hardcode di kode: fender tampak depan tidak boleh naik ke pilar A/kaca
            trim = {k: {"y0": 0.38} for k in ("3", "4") if k in M["panels"]}
            if trim:
                entry["trim"] = trim
        views[view] = entry
    with open(os.path.join(out, "model.json"), "w", encoding="utf-8") as fh:
        json.dump({"id": "agya", "prebuilt": True, "views": views}, fh, indent=1, ensure_ascii=False)
        fh.write("\n")

    legacy_js = os.path.join(ASSETS, "models", "legacy.js")
    os.makedirs(os.path.dirname(legacy_js), exist_ok=True)
    body = json.dumps(data, separators=(",", ":"), ensure_ascii=False)
    assert json.loads(body) == data
    with open(legacy_js, "w", encoding="utf-8") as fh:
        fh.write("/* Model gambar lama (format poligon + garis). Dipindah apa adanya dari index.html.\n"
                 "   Model BARU jangan ditaruh di sini: pakai car-models/ + tools/build_models.py. */\n")
        fh.write("var LEGACY_MODELS=" + body + ";\n")

    # ---- 2. perbaiki index.html ---------------------------------------
    s = s[:a] + (
        'var IMG_TEMPLATES={};\n'
        '[typeof LEGACY_MODELS!=="undefined"?LEGACY_MODELS:null,typeof MODEL_PACK!=="undefined"?MODEL_PACK:null].forEach(function(src){\n'
        '  if(src)Object.keys(src).forEach(function(k){IMG_TEMPLATES[k]=src[k];});});'
    ) + s[b:]

    s = once(s, '<script>\n"use strict";\n/*PURE_START*/',
             '<script src="models/registry.js"></script>\n<script src="models/legacy.js"></script>\n'
             '<script src="models/pack.js"></script>\n<script>\n"use strict";\n/*PURE_START*/', "script tags")

    s = between(s, "function detectModel(text){", "function letterFor(", snippet("01_detect.js"), "detectModel")
    s = between(s, "function sortedWork(car){", "function workedPanels(car){", snippet("02_work.js"), "sortedWork")
    s = once(s, "/* ===== Geometri diagram: PORT dari prototype awal =====",
             snippet("03_pick.js") + "\n/* ===== Geometri diagram: PORT dari prototype awal =====", "pick snippet")
    s = once(s, "detectCarTemplateProto:detectCarTemplateProto,templateShapes:templateShapes};",
             "detectCarTemplateProto:detectCarTemplateProto,templateShapes:templateShapes,\n"
             "    pickPanelFromIdData:pickPanelFromIdData,markerLayout:markerLayout,modelHelpText:modelHelpText,\n"
             "    setPointLetters:function(v){POINT_LETTERS=v;}};", "exports")

    # cache arsiran: kunci harus unik per model + tampilan
    s = once(s, 'return{w:640,h:300,mirror:false,rect:r,idmap:V.idmap,view:view,details:[],',
             'return{w:640,h:300,mirror:false,rect:r,idmap:V.idmap,view:view,key:tid+"/"+view,tid:tid,details:[],', "imgGeom key")
    s = once(s, 'var key=g.rect.join(",")+":"+panelId;', 'var key=g.key+":"+panelId;', "mask key")
    s = once(s, 'var key=g.rect.join(",")+":"+panelId+":"+type;', 'var key=g.key+":"+panelId+":"+type;', "hatch key")

    # pemotongan per panel: dari data model, bukan hardcode Agya
    s = between(s, '  /* Fender tampak depan tidak boleh naik ke pilar A/kaca. */',
                '  ox.putImageData(od,0,0);',
                '  /* Pemotongan per panel dari data model (idmap.trim = {"3":{"y0":0.38}}):\n'
                '     bagian atas setinggi y0 x tinggi gambar dibuang. */\n'
                '  var trim=g.idmap.trim&&g.idmap.trim[panelId];\n'
                '  if(trim&&trim.y0>0){\n'
                '    var cutY=Math.floor(cv.height*trim.y0);\n'
                '    for(var yy=0;yy<cutY;yy++)for(var xx=0;xx<cv.width;xx++)\n'
                '      od.data[(yy*cv.width+xx)*4+3]=0;\n'
                '  }\n', "trim")

    # penanda nomor/huruf: satu fungsi untuk layar dan cetak
    s = between(s, "function workedPanelMarkers(car,g,view){", "function svgDiagram(",
                "function workedPanelMarkers(car,g,view){return markerSvg(markerLayout(car,g,view));}\n", "markers svg")
    s, n_loops = remove_point_loops(s, None)
    if n_loops != 3:
        sys.exit("GAGAL: loop titik ditemukan %d (harus 3)" % n_loops)
    s = between(s, '  ctx.textAlign="center";ctx.textBaseline="middle";\n  /* angka otomatis semua panel di label dihilangkan',
                "  ctx.restore();\n  return h;",
                "  markerCanvas(ctx,markerLayout(car,g,view));\n", "markers canvas")

    # tap -> panel
    s = between(s, "function panelAt(car,view,x,y){", "  for(var i=g.panels.length-1;i>=0;i--){",
                snippet("04_runtime.js"), "panelAt")

    # UI: daftar model dari registry, legenda nomor panel, toast saat tap
    s = once(s, "Model yang pas: Livina, Avanza/Veloz, Rush/Terios, Innova, Xpander, Agya/Ayla.'",
             "Model yang ada: '+esc(modelHelpText())+'.'", "help text")
    s = once(s, "'<div class=\"hint\">Arsiran oranye = cat full panel, titik biru = poles panel, huruf merah = titik ngesol/las/ketok.</div></div>'+",
             "'<div class=\"hint\">Arsiran oranye = cat full panel, biru = poles panel. Angka hitam = nomor panel (tetap), huruf merah = titik ngesol/las/ketok (urut sesuai tap).</div>'+\n"
             "    '<details class=\"legend\"><summary>Lihat nomor panel</summary><div class=\"legendGrid\">'+\n"
             "    Object.keys(PANELS).map(function(k){return '<div><b>'+k+'</b> '+esc(PANELS[k])+'</div>';}).join(\"\")+'</div></details></div>'+", "legend")
    s = once(s, "</style>",
             ".legend{margin:8px 2px;font-size:13px;color:var(--mut)}.legend summary{cursor:pointer;font-weight:700;color:var(--ink)}\n"
             ".legendGrid{display:grid;grid-template-columns:1fr 1fr;gap:4px 12px;margin-top:6px}.legendGrid b{display:inline-block;min-width:22px;color:var(--ink)}\n</style>", "css")
    s = once(s, '    if(panel===null){toast("Tap di bodi mobil ya.");return;}\n',
             '    if(panel===null){toast("Bagian ini bukan panel (kaca/lampu/roda). Tap di bodi yang dicat.");return;}\n'
             '    var _before=JSON.stringify(c.panelJobs),_np=c.points.length;\n', "tap guard")
    s = once(s, '    save();renderDetail();\n  });\n  Array.prototype.forEach.call(document.querySelectorAll("[data-mesin]")',
             '    save();renderDetail();\n'
             '    (function(){ /* beri tahu apa yang baru ditandai, lengkap dengan nomor/hurufnya */\n'
             '      var lab=TYPE_LABEL[state.mode],nm=PANELS[panel];\n'
             '      if(c.points.length>_np){\n'
             '        var last=c.points[c.points.length-1],L="";\n'
             '        sortedWork(c).forEach(function(it){if(it.kind==="point"&&it.point===last)L=it.letter;});\n'
             '        toast(L+" \\u00B7 "+nm+" \\u2014 "+lab);\n'
             '      }else if(JSON.stringify(c.panelJobs)!==_before){\n'
             '        var on=c.panelJobs.some(function(j){return j.panel===panel&&j.type===state.mode;});\n'
             '        toast(panel+" \\u00B7 "+nm+" \\u2014 "+lab+(on?"":" dibatalkan"));\n'
             '      }\n'
             '    })();\n'
             '  });\n  Array.prototype.forEach.call(document.querySelectorAll("[data-mesin]")', "tap toast")

    with open(INDEX, "w", encoding="utf-8") as f:
        f.write(s)

    # ---- 3. bangun pack.js ---------------------------------------------
    subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "build_models.py")], cwd=ROOT)
    print("Migrasi selesai. index.html: %d KB" % (len(s.encode("utf-8")) // 1024))


if __name__ == "__main__":
    main()

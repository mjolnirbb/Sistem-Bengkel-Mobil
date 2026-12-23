# Menambah model mobil (panduan untuk Muse)

Aplikasi menggambar mobil dari **gambar garis + ID map**. ID map = gambar yang tiap
panelnya diwarnai satu warna unik; dari situlah aplikasi tahu panel mana yang kena tap
dan di mana arsirannya harus berhenti. Dulu ID map dibuat manual. Sekarang dibuat otomatis
oleh `tools/build_models.py` dari gambar garis + beberapa titik penunjuk.

**Tidak perlu menyentuh `index.html`.** Yang diubah hanya 3 hal:

| Apa | Di mana |
|---|---|
| gambar garis + titik panel | `car-models/<id-model>/` |
| nama model & tahun yang dikenali | `app/src/main/assets/models/registry.js` |
| hasil build (otomatis) | `app/src/main/assets/models/pack.js` |

> Jangan ubah `.github/workflows/build-apk.yml` dan secret `SIGNING_KEY` / `ALIAS` /
> `KEY_STORE_PASSWORD` / `KEY_PASSWORD`. Tanda tangan APK tetap sama supaya update
> terpasang di atas aplikasi lama.

## Langkah singkat

```bash
pip install numpy scipy pillow          # sekali saja
cp -r car-models/_template car-models/avanza-2015   # 1. salin template (nama folder = id model)
# 2. taruh 5 gambar garis (lihat bawah) dan isi model.json
python3 tools/build_models.py --suggest avanza-2015 kiri   # 3. bantu cari titik panel
python3 tools/build_models.py                              # 4. bangun + validasi
# 5. buka car-models/avanza-2015/_preview/*.png dan periksa
# 6. daftarkan di models/registry.js
node tools/tests/test_runtime.js && python3 tools/tests/test_build_models.py
git add car-models app/src/main/assets/models && git commit
```

## 1. Gambar garis

Lima tampilan wajib: `kiri`, `kanan`, `depan`, `belakang`, `atas`.
(`kanan` boleh dicermin dari `kiri`, lihat `mirror_from` di bawah.)

- Garis hitam di latar **transparan** (PNG) atau garis gelap di latar putih.
- Gambar **bodi saja, tampak lurus (orthographic)**, tanpa bayangan dan warna.
- Siluet luar harus **tertutup rapat**. Celah kecil (sampai 2 px) dimaafkan; lebih dari itu
  alat akan bilang `BOCOR`.
- Tiap panel yang bisa dicat harus berupa **area tertutup**. Kalau dua panel bersentuhan
  tanpa garis di antaranya (mis. atap dengan quarter), pakai `dividers` (bagian 3).
- Kaca, lampu, gril, roda **digambar sebagai area tertutup tersendiri** lalu dimasukkan
  ke `exclude`. Tap di sana tidak memilih panel, dan arsiran tidak masuk ke situ.
- Ukuran bebas; otomatis dikecilkan ke maks 1000 px dan diletakkan di tengah ruang 640x300.

**Kiri/kanan = kiri/kanan MOBIL, bukan layar:**
tampak depan: fender kiri ada di sisi *kanan* gambar; tampak belakang: quarter kiri di sisi
*kiri* gambar; tampak atas: depan mobil di atas, fender kiri di sisi kiri gambar.

## 2. Nomor panel (tetap, sama di semua mobil)

| No | Panel | No | Panel |
|---|---|---|---|
| 1 | Bumper depan | 10 | Quarter belakang kanan |
| 2 | Kap mesin | 11 | Atap |
| 3 | Fender depan kiri | 12 | Pintu bagasi |
| 4 | Fender depan kanan | 13 | Bumper belakang |
| 5 | Pintu depan kiri | 14 | Spion kiri |
| 6 | Pintu depan kanan | 15 | Spion kanan |
| 7 | Pintu belakang kiri | 16 | Listplang kiri |
| 8 | Pintu belakang kanan | 17 | Listplang kanan |
| 9 | Quarter belakang kiri | 18 | Tiang kaca kiri |
| | | 19 | Tiang kaca kanan |
| | | 20 | Pilar belakang kiri |
| | | 21 | Pilar belakang kanan |
| | | 22 | Tiang tengah kiri |
| | | 23 | Tiang tengah kanan |

Panel lazim per tampilan: kiri `1 2 3 5 7 9 11 12 13 14 16`, kanan `1 2 4 6 8 10 11 12 13 15 17`,
depan `1 2 3 4 11 14 15`, belakang `9 10 11 12 13 14 15`, atas `1-15`.
Mobil 2 pintu atau pickup: cukup beri titik pada panel yang memang ada.

## 3. model.json

Lihat `car-models/_template/model.json`. Isi per tampilan:

```json
"kiri": {
  "art": "kiri.png",
  "panels": { "5": [[43, 56]], "7": [[67, 54]], "11": [[77, 8], [60, 8]] },
  "exclude": [[50, 30], [62, 30], [20, 70], [80, 70]],
  "dividers": [[[85, 10], [95, 30]]]
}
```

- **`panels`**: `nomor panel -> daftar titik [x%, y%]` (persen terhadap gambar, 0-100).
  Satu titik per area tertutup. Bila satu panel terdiri dari beberapa area, beri beberapa titik.
- **`exclude`**: titik di kaca/lampu/gril/roda.
- **`dividers`**: garis pemisah tak kasatmata `[[x1,y1],[x2,y2],...]` untuk panel yang
  bersentuhan tanpa garis. Pakai `{"pts": [...], "visible": true}` bila garisnya juga ingin tampak.
- **`mirror_from`: `"kiri"`** (untuk `kanan`): gambar dicermin, nomor ditukar otomatis (3<->4, 5<->6, ...).
- **`symmetric`: `true`** (untuk `depan`/`belakang`/`atas`): cukup beri titik satu sisi, sisi
  lawan dibuat otomatis. Titik cermin tidak boleh jatuh di panel lain; kalau jatuh, tulis manual.
- `gap` (default 2): toleransi celah garis. Naikkan bila ada celah kecil. `ink`: `alpha` atau `dark`
  bila deteksi garis otomatis keliru. `rect`: `[x,y,w,h]` bila mau menempatkan manual.
  `trim`: `{"3": {"y0": 0.38}}` memotong bagian atas panel itu (mis. fender depan tak boleh naik ke kaca).
  `allow_missing`: `true` menyembunyikan info "panel lazim belum ada".

**Cara mencari titik:** `python3 tools/build_models.py --suggest <id> <tampilan>` menulis
`car-models/<id>/_preview/<tampilan>.wilayah.png` (tiap area tertutup diberi nomor, pemisah tak
kasatmata berwarna merah) dan mencetak koordinat tiap area. Salin koordinat area yang tepat.

## 4. Daftarkan di `models/registry.js`

Tiga bentuk entri (contoh lengkap dan penjelasan ada di file itu):

```js
// satu gambar untuk semua tahun
{family:"brio", match:["brio"], hint:"Brio", single:{id:"brio", label:"Brio"}},
// beberapa generasi (id = nama folder di car-models/)
{family:"ertiga", match:["ertiga"], hint:"Ertiga", fallbackGen:1, gens:[
  {id:"ertiga-2012", label:"Ertiga (2012-2017)", until:2017},
  {id:"ertiga-2018", label:"Ertiga baru (2018 ke atas)", until:9999}]},
// nama lain / kembaran bodi (taruh DI ATAS model induknya)
{alias:"xl7", match:["xl7"], family:"ertiga", hint:"XL7", note:"XL7 (bentuk Ertiga)"},
```

`python3 tools/build_models.py` memeriksa: id gambar ada, `until` naik, generasi terakhir
`until:9999`, alias menunjuk model yang ada.

## 5. Pesan error yang sering muncul

| Pesan | Artinya | Obat |
|---|---|---|
| `BOCOR ... area LUAR mobil` | garis siluet putus dekat titik itu | tutup celah di gambar, atau naikkan `gap` |
| `WILAYAH YANG SAMA` | dua panel tak dipisah garis | tambah `dividers` di antara kedua titik |
| `titik exclude ... jatuh di panel N` | titik exclude ada di panel | pindahkan ke kaca/lampu/roda |
| `titik ... jatuh di garis tebal` | titik tepat di garis | geser ke dalam area |
| `PERINGATAN panel N sangat tipis` | panel hanya garis sempit | nomornya akan menimpa garis; wajar untuk atap tampak samping |

## 6. Aturan penomoran di aplikasi

- **Gaya penanda "line point":** tiap angka/huruf punya titik kecil tepat di tempatnya (titik label
  panel, atau titik yang ditap), garis tipis, lalu badge bernomor di area kosong terdekat. Badge tidak
  menutupi tempat yang ditandai dan tidak saling bertumpuk (layar dan cetak label sama persis).
- **Angka** = nomor panel (tabel di atas), selalu sama; muncul di panel yang dicat/dipoles.
- **Huruf A, B, C...** = titik ngesol/las/ketok, **urut sesuai tap**. Titik pertama selalu A,
  tidak berganti walau ditambah titik lain. Setelah satu titik dihapus huruf dirapatkan lagi.
  Mau cara lama (huruf menurut posisi di mobil)? Ubah `POINT_LETTERS="tap"` menjadi
  `"position"` di `index.html`.
- Daftar pekerjaan di layar dan label: panel dulu (urut nomor), lalu titik (urut huruf).
- Tap di garis pemisah memilih panel **terdekat** (jangkauan `SNAP_UNITS`=8). Tap di
  kaca/lampu/roda/luar mobil tidak memilih apa pun.

## 7. Model lama (`models/legacy.js`)

Model lama (Livina, Avanza, Rush, Innova, Sigra, Brio, Gran Max, Carry) masih memakai format
poligon lama dan tetap jalan. Untuk menaikkannya ke format baru: ambil gambar garisnya,
buat `car-models/<id>/` dengan id yang **sama** dengan yang dipakai `registry.js`, bangun, lalu hapus
entri id itu dari `legacy.js` (kunci di `LEGACY_MODELS`).

## 8. Arsiran: dirapikan otomatis saat build

`build_models.py` merapikan ID map terhadap gambar garisnya: warna yang berada di luar siluet mobil dibuang
(arsiran tidak lagi keluar garis) dan celah tak berwarna di dalam area bertepi garis diisi (arsiran penuh
sampai garis). Pembagian antarpanel tanpa garis (hasil coretan manual) dipertahankan. Bila memang ingin
memakai ID map apa adanya, tambahkan `"raw_idmap": true` di `model.json` model `prebuilt`.
Pesan `PERINGATAN ... siluet tidak tertutup` berarti garis luar gambar masih putus: tutup celahnya di gambar.
Area sempit yang tertutup garis tetapi tidak punya titik panel sama sekali (mis. bibir lengkung roda) memang
tidak diarsir; beri titik panel padanya bila ingin ikut diarsir.

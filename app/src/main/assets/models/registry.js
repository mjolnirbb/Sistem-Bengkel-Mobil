/* ===================================================================
   DAFTAR MODEL MOBIL  (data, bukan kode)
   -------------------------------------------------------------------
   Aplikasi membaca daftar ini untuk menebak gambar dari tulisan
   "Jenis Mobil" (mis. "Avanza G 2015"). Menambah model = menambah
   satu entri di sini + satu folder di car-models/ (lihat
   docs/TAMBAH-MODEL.md). Tidak perlu menyentuh index.html.

   URUTAN = PRIORITAS. Alias (Veloz, Terios, Xpander, ...) HARUS
   berada di atas model induknya, supaya "Avanza Veloz" dicocokkan
   sebagai Veloz dulu.

   Ada 3 jenis entri:

   1) Model dengan beberapa generasi (gambar beda tiap tahun):
      {family:"avanza", match:["avanza"], hint:"Avanza", fallbackGen:2,
       gens:[{id:"avanza-awal", label:"Avanza lama (2004-2011)", until:2011},
             ...,
             {id:"avanza-2022", label:"Avanza baru (2022 ke atas)", until:9999}]}
      - gens diurut dari tahun lama ke baru; generasi dipilih yang
        pertama dengan  tahun <= until.  until:9999 = "sampai sekarang".
      - id = nama folder di car-models/ (atau kunci di models/legacy.js).
      - fallbackGen = nomor generasi (mulai 0) kalau tahun tidak ditulis.
      - pick (opsional) = kata di teks yang memaksa generasi tertentu:
        pick:[{has:"zenix", gen:2}, {has:"reborn", gen:1}]

   2) Model tunggal (satu gambar untuk semua tahun):
      {family:"brio", match:["brio"], hint:"Brio",
       single:{id:"brio", label:"Brio"}}

   3) Alias (nama lain / kembaran bodi):
      {alias:"veloz", match:["veloz"], family:"avanza",
       note:"Veloz (bentuk Avanza)"}
      - gen (opsional) memaksa nomor generasi model induknya.
      - family tunggal boleh jadi tujuan alias (Ayla -> Agya).

   match = daftar kata kunci huruf kecil. Kata kunci berbentuk array
   berarti SEMUA kata di dalamnya harus ada: ["gran","max"].
   =================================================================== */
var MODEL_REGISTRY=[
  /* --- alias: harus di atas model induk --- */
  {family:"xpander-cross",match:[["xpander","cross"]],hint:"Xpander Cross",single:{id:"xpander-cross",label:"Xpander Cross (2019 ke atas)"}},
  {alias:"xpander",match:["xpander"],family:"livina",gen:2,hint:"Xpander",note:"Xpander (bentuk Livina All New)"},
  {alias:"veloz",match:["veloz"],family:"avanza",hint:"Veloz",note:"Veloz (bentuk Avanza)"},
  {alias:"xenia",match:["xenia"],family:"avanza",hint:"Xenia",note:"Xenia (bentuk Avanza)"},
  {alias:"terios",match:["terios"],family:"rush",hint:"Terios",note:"Terios (bentuk Rush)"},

  /* --- model bergenerasi --- */
  {family:"livina",match:["livina"],hint:"Livina",fallbackGen:1,
    pick:[{has:"all new",gen:2}],
    gens:[
      {id:"livina-grand-awal",label:"Grand Livina lama (sebelum 2013)",until:2012},
      {id:"livina-grand-facelift",label:"Grand Livina facelift (2013-2018)",until:2018},
      {id:"livina-allnew",label:"Livina All New (2019 ke atas)",until:9999}]},
  {family:"avanza",match:["avanza"],hint:"Avanza",fallbackGen:2,
    gens:[
      {id:"avanza-awal",label:"Avanza lama (2004-2011)",until:2011},
      {id:"avanza-2012",label:"Avanza (2012-2014)",until:2014},
      {id:"avanza-2015",label:"Grand Avanza (2015-2018)",until:2018},
      {id:"avanza-2019",label:"Grand Avanza facelift (2019-2021)",until:2021},
      {id:"avanza-2022",label:"Avanza baru (2022 ke atas)",until:9999}]},
  {family:"rush",match:["rush"],hint:"Rush",fallbackGen:1,
    gens:[
      {id:"rush-awal",label:"Rush lama, ban serep belakang (sebelum 2018)",until:2017},
      {id:"rush-2018",label:"Rush baru (2018 ke atas)",until:9999}]},
  {family:"kijang-kapsul",match:["kapsul",["kijang","lgx"],["kijang","lsx"],["kijang","krista"],["kijang","sgx"]],hint:"Kijang Kapsul",single:{id:"kijang-kapsul",label:"Kijang Kapsul (1997-2004)"}},
  {family:"innova",match:["innova","kijang","zenix","reborn"],hint:"Innova",fallbackGen:1,protoKey:"innova",
    pick:[{has:"zenix",gen:2},{has:"reborn",gen:1}],
    gens:[
      {id:"innova-awal",label:"Kijang Innova (sebelum 2016)",until:2015},
      {id:"innova-reborn",label:"Innova Reborn (2016-2022)",until:2022},
      {id:"innova-zenix",label:"Innova Zenix (2023 ke atas)",until:9999}]},

  {family:"fortuner",match:["fortuner"],hint:"Fortuner",fallbackGen:1,
    gens:[
      {id:"fortuner-2005",label:"Fortuner lama (2005-2015)",until:2015},
      {id:"fortuner-2016",label:"Fortuner (2016 ke atas)",until:9999}]},
  {family:"pajero",match:[["pajero","sport"],"pajerosport"],hint:"Pajero Sport",fallbackGen:1,
    gens:[
      {id:"pajero-sport-2009",label:"Pajero Sport lama (2009-2015)",until:2015},
      {id:"pajero-sport-2016",label:"Pajero Sport (2016 ke atas)",until:9999}]},
  {family:"hilux",match:["hilux"],hint:"Hilux",fallbackGen:0,
    gens:[
      {id:"hilux-2015",label:"Hilux Double Cabin (2015 ke atas)",until:9999}]},
  {family:"triton",match:["triton"],hint:"Triton",fallbackGen:0,
    gens:[
      {id:"triton-2019",label:"Triton Double Cabin (2019 ke atas)",until:9999}]},
  {family:"dmax",match:["dmax",["d","max"]],hint:"D-Max",fallbackGen:0,
    gens:[
      {id:"dmax-2021",label:"D-Max Double Cabin (2021 ke atas)",until:9999}]},
  {family:"ranger",match:["ranger"],hint:"Ford Ranger",fallbackGen:0,
    gens:[
      {id:"ranger-2012",label:"Ford Ranger Double Cabin T6 (2012-2021)",until:2021},
      {id:"ranger-2022",label:"Ford Ranger Double Cabin baru (2022 ke atas)",until:9999}]},
  {family:"jazz",match:["jazz"],hint:"Jazz",fallbackGen:1,
    gens:[
      {id:"jazz-ge8",label:"Jazz GE8 (2008-2013)",until:2013},
      {id:"jazz-gk5",label:"Jazz GK5 (2014-2021)",until:9999}]},
  {family:"yaris-cross",match:[["yaris","cross"]],hint:"Yaris Cross",single:{id:"yaris-cross",label:"Yaris Cross (2023 ke atas)"}},
  {family:"yaris",match:["yaris"],hint:"Yaris",fallbackGen:2,
    gens:[
      {id:"yaris-2006",label:"Yaris bakpao (2006-2013)",until:2013},
      {id:"yaris-2014",label:"Yaris (2014-2020)",until:2020},
      {id:"yaris-2021",label:"Yaris (2021 ke atas)",until:9999}]},

  {family:"hrv",match:["hrv",["hr","v"]],hint:"HR-V",fallbackGen:1,
    gens:[
      {id:"hrv-2015",label:"HR-V (2015-2021)",until:2021},
      {id:"hrv-2022",label:"HR-V baru (2022 ke atas)",until:9999}]},
  {family:"brv",match:["brv",["br","v"]],hint:"BR-V",fallbackGen:1,
    gens:[
      {id:"brv-2016",label:"BR-V (2016-2021)",until:2021},
      {id:"brv-2022",label:"BR-V baru (2022 ke atas)",until:9999}]},
  {family:"crv",match:["crv",["cr","v"]],hint:"CR-V",fallbackGen:2,
    gens:[
      {id:"crv-2012",label:"CR-V (2012-2016)",until:2016},
      {id:"crv-2017",label:"CR-V (2017-2022)",until:2022},
      {id:"crv-2023",label:"CR-V baru (2023 ke atas)",until:9999}]},

  {family:"ertiga",match:["ertiga"],hint:"Ertiga",fallbackGen:1,
    gens:[
      {id:"ertiga-2012",label:"Ertiga (2012-2017)",until:2017},
      {id:"ertiga-2018",label:"Ertiga baru (2018 ke atas)",until:9999}]},
  {family:"vios",match:["vios"],hint:"Vios",fallbackGen:0,
    gens:[
      {id:"vios-2013",label:"Vios (2013-2022)",until:9999}]},
  {family:"city-hatchback",match:[["city","hatchback"]],hint:"City Hatchback",single:{id:"city-hatchback",label:"Honda City Hatchback (2021 ke atas)"}},
  {family:"city",match:["city"],hint:"City",fallbackGen:0,
    gens:[
      {id:"city-2014",label:"City (2014-2019)",until:9999}]},
  {family:"civic",match:["civic"],hint:"Civic",fallbackGen:1,
    gens:[
      {id:"civic-2012",label:"Civic (2012-2015)",until:2015},
      {id:"civic-2016",label:"Civic (2016-2021)",until:9999}]},
  {family:"corolla-cross",match:[["corolla","cross"]],hint:"Corolla Cross",single:{id:"corolla-cross",label:"Corolla Cross (2020 ke atas)"}},
  {family:"altis",match:["altis",["corolla","altis"]],hint:"Corolla Altis",fallbackGen:0,
    gens:[
      {id:"altis-2014",label:"Corolla Altis (2014-2018)",until:9999}]},

  /* --- model tunggal --- */
  {alias:"rocky",match:["rocky"],family:"raize",hint:"Rocky",note:"Rocky (gambar Raize, bentuk sama)"},
  {family:"raize",match:["raize"],hint:"Raize",single:{id:"raize",label:"Raize / Rocky (2021 ke atas)"}},
  {family:"xl7",match:["xl7",["xl","7"]],hint:"XL7",single:{id:"xl7",label:"XL7 (2020 ke atas)"}},
  {family:"stargazer",match:["stargazer"],hint:"Stargazer",single:{id:"stargazer",label:"Hyundai Stargazer (2022 ke atas)"}},
  {family:"creta",match:["creta"],hint:"Creta",single:{id:"creta",label:"Hyundai Creta (2022 ke atas)"}},
  {family:"xforce",match:["xforce",["x","force"]],hint:"Xforce",single:{id:"xforce",label:"Mitsubishi Xforce (2023 ke atas)"}},
  {family:"seltos",match:["seltos"],hint:"Seltos",single:{id:"seltos",label:"Kia Seltos (2020 ke atas)"}},
  {family:"sonet",match:["sonet"],hint:"Sonet",single:{id:"sonet",label:"Kia Sonet (2021 ke atas)"}},
  {family:"ignis",match:["ignis"],hint:"Ignis",single:{id:"ignis",label:"Ignis (2017 ke atas)"}},
  {family:"freed",match:["freed"],hint:"Freed",single:{id:"freed",label:"Honda Freed (2009-2019)"}},
  {family:"sienta",match:["sienta"],hint:"Sienta",single:{id:"sienta",label:"Toyota Sienta (2016-2022)"}},
  {family:"evalia",match:["evalia"],hint:"Evalia",single:{id:"evalia",label:"Nissan Evalia (2012-2019)"}},
  {family:"confero",match:["confero"],hint:"Confero",single:{id:"confero",label:"Confero (2017 ke atas)"}},
  {family:"almaz",match:["almaz"],hint:"Almaz",single:{id:"almaz",label:"Almaz (2019 ke atas)"}},
  {family:"cortez",match:["cortez"],hint:"Cortez",single:{id:"cortez",label:"Cortez (2018 ke atas)"}},
  {family:"mobilio",match:["mobilio"],hint:"Mobilio",single:{id:"mobilio",label:"Mobilio (2014-2021)"}},
  {family:"agya",match:["agya"],hint:"Agya",fallbackGen:1,
    gens:[
      {id:"agya-2013",label:"Agya lama (2013-2022)",until:2022},
      {id:"agya",label:"Agya 2023 ke atas",until:9999}]},
  {alias:"ayla",match:["ayla"],family:"agya",hint:"Ayla",note:"Ayla (gambar Agya, bentuk sama)"},
  {family:"sigra",match:["sigra"],hint:"Sigra",single:{id:"sigra",label:"Sigra / Calya"}},
  {alias:"calya",match:["calya"],family:"sigra",hint:"Calya",note:"Calya (gambar Sigra, bentuk sama)"},
  {family:"brio",match:["brio"],hint:"Brio",fallbackGen:1,
    gens:[
      {id:"brio-2012",label:"Brio lama (2012-2017)",until:2017},
      {id:"brio",label:"Brio (2018 ke atas)",until:9999}]},
  {family:"baleno",match:["baleno"],hint:"Baleno",single:{id:"baleno",label:"Baleno Hatchback (2017 ke atas)"}},
  {family:"sirion",match:["sirion"],hint:"Sirion",single:{id:"sirion",label:"Sirion (2018 ke atas)"}},
  {family:"granmax-minibus",match:[["gran","max","minibus"],["granmax","minibus"],["gran","max","blind"],["granmax","blind"]],hint:"Gran Max Minibus",single:{id:"granmax-minibus",label:"Gran Max Minibus"}},
  {family:"granmax",match:["granmax",["gran","max"]],hint:"Gran Max",single:{id:"granmax-pickup",label:"Gran Max Pickup"}},
  {family:"carry",match:["carry"],hint:"Carry",single:{id:"carry-pickup",label:"Carry Pickup"}},
  {family:"traga",match:["traga"],hint:"Traga",single:{id:"traga",label:"Isuzu Traga Pickup"}},
  {family:"l300",match:["l300",["l","300"]],hint:"L300",single:{id:"l300",label:"Mitsubishi L300 Pickup"}},
  {family:"panther",match:["panther"],hint:"Panther",single:{id:"panther",label:"Isuzu Panther (2000-2020)"}},
  {alias:"luxio",match:["luxio"],family:"apv",hint:"Luxio",note:"Luxio (bentuk APV)"},
  {family:"apv",match:["apv"],hint:"APV",single:{id:"apv",label:"Suzuki APV"}},
  {family:"karimun",match:["karimun","wagon"],hint:"Karimun Wagon R",single:{id:"karimun-wagonr",label:"Karimun Wagon R (2013-2021)"}},
  {family:"swift",match:["swift"],hint:"Swift",single:{id:"swift",label:"Suzuki Swift (2012-2017)"}},
  {family:"datsun",match:["datsun"],hint:"Datsun Go",single:{id:"datsun-go",label:"Datsun Go / Go+ (2014-2020)"}},
  {alias:"vellfire",match:["vellfire"],family:"alphard",hint:"Vellfire",note:"Vellfire (bentuk Alphard)"},
  {family:"alphard",match:["alphard"],hint:"Alphard",single:{id:"alphard",label:"Toyota Alphard (2015-2023)"}},
  {family:"voxy",match:["voxy"],hint:"Voxy",single:{id:"voxy",label:"Toyota Voxy (2017-2021)"}},
  {family:"serena",match:["serena"],hint:"Serena",single:{id:"serena",label:"Nissan Serena (2019 ke atas)"}},
  {family:"camry",match:["camry"],hint:"Camry",single:{id:"camry",label:"Toyota Camry (2018 ke atas)"}},
  {family:"accord",match:["accord"],hint:"Accord",single:{id:"accord",label:"Honda Accord (2013-2018)"}},
  {family:"cx5",match:["cx5",["cx","5"]],hint:"Mazda CX-5",single:{id:"mazda-cx5",label:"Mazda CX-5 (2017 ke atas)"}},
  {family:"cx3",match:["cx3",["cx","3"]],hint:"Mazda CX-3",single:{id:"mazda-cx3",label:"Mazda CX-3 (2017 ke atas)"}},
  {family:"xtrail",match:["xtrail",["x","trail"]],hint:"X-Trail",single:{id:"xtrail",label:"Nissan X-Trail (2014-2021)"}},
  {family:"outlander",match:["outlander"],hint:"Outlander",single:{id:"outlander",label:"Mitsubishi Outlander (2012-2021)"}},
  {family:"everest",match:["everest"],hint:"Everest",single:{id:"everest",label:"Ford Everest (2015-2022)"}},
  {family:"navara",match:["navara"],hint:"Navara",single:{id:"navara",label:"Nissan Navara Double Cabin (2015-2021)"}},
  {family:"airev",match:["airev",["air","ev"]],hint:"Wuling Air ev",single:{id:"wuling-airev",label:"Wuling Air ev (2022 ke atas)"}},
  {family:"binguo",match:["binguo"],hint:"Wuling Binguo",single:{id:"wuling-binguo",label:"Wuling BinguoEV (2023 ke atas)"}},
  {family:"atto",match:["atto"],hint:"BYD Atto 3",single:{id:"byd-atto3",label:"BYD Atto 3 (2024 ke atas)"}},
  {family:"dolphin",match:["dolphin"],hint:"BYD Dolphin",single:{id:"byd-dolphin",label:"BYD Dolphin (2024 ke atas)"}},
  {family:"cloud",match:["cloud"],hint:"Wuling Cloud EV",single:{id:"wuling-cloud",label:"Wuling Cloud EV (2024 ke atas)"}},
  {family:"byd-m6",match:[["byd","m6"],"m6"],hint:"BYD M6",single:{id:"byd-m6",label:"BYD M6 (2024 ke atas)"}},
  {family:"seal",match:["seal"],hint:"BYD Seal",single:{id:"byd-seal",label:"BYD Seal (2024 ke atas)"}},
  {family:"ioniq5",match:["ioniq5",["ioniq","5"]],hint:"Hyundai Ioniq 5",single:{id:"hyundai-ioniq5",label:"Hyundai Ioniq 5 (2022 ke atas)"}},
  {family:"kona",match:["kona"],hint:"Hyundai Kona Electric",single:{id:"hyundai-kona-electric",label:"Hyundai Kona Electric (2024 ke atas)"}},
  {family:"omoda",match:["omoda"],hint:"Chery Omoda E5",single:{id:"chery-omoda-e5",label:"Chery Omoda E5 (2024 ke atas)"}},
  {family:"alvez",match:["alvez"],hint:"Wuling Alvez",single:{id:"wuling-alvez",label:"Wuling Alvez (2023 ke atas)"}},
  {family:"tiggo8",match:[["tiggo","8"],"tiggo8"],hint:"Chery Tiggo 8",single:{id:"chery-tiggo8",label:"Chery Tiggo 8 Pro (2022 ke atas)"}},
  {family:"palisade",match:["palisade"],hint:"Hyundai Palisade",single:{id:"hyundai-palisade",label:"Hyundai Palisade (2021 ke atas)"}},
  {family:"carnival",match:["carnival"],hint:"Kia Carnival",single:{id:"kia-carnival",label:"Kia Carnival (2022 ke atas)"}},
  {family:"mg-zs",match:[["mg","zs"]],hint:"MG ZS",single:{id:"mg-zs",label:"MG ZS (2021 ke atas)"}},
  {family:"hiace",match:["hiace"],hint:"Hiace",single:{id:"hiace",label:"Toyota Hiace Premio (2019 ke atas)"}},
  {family:"jimny",match:["jimny"],hint:"Jimny",single:{id:"jimny",label:"Suzuki Jimny (2018 ke atas)"}},
  {family:"wrv",match:["wrv",["wr","v"]],hint:"WR-V",single:{id:"honda-wrv",label:"Honda WR-V (2022 ke atas)"}},
  {family:"mazda2",match:["mazda2",["mazda","2"]],hint:"Mazda2",single:{id:"mazda2",label:"Mazda2 (2014-2023)"}},
  {family:"march",match:["march"],hint:"Nissan March",single:{id:"march",label:"Nissan March (2010-2017)"}},
  {family:"grand-vitara",match:[["grand","vitara"],"grandvitara"],hint:"Grand Vitara",single:{id:"grand-vitara",label:"Suzuki Grand Vitara (2006-2017)"}},
  {family:"galant",match:["galant"],hint:"Galant Hiu",single:{id:"galant-hiu",label:"Mitsubishi Galant Hiu (1998-2005)"}}
];

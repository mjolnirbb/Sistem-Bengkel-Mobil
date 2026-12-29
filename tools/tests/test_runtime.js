// Tes logika murni index.html. Jalankan:  node tools/tests/test_runtime.js
const fs=require('fs'),vm=require('vm'),path=require('path');
const A=path.join(__dirname,'..','..','app','src','main','assets');
const ctx={module:{exports:{}},console};vm.createContext(ctx);
['models/registry.js','models/legacy.js','models/pack.js'].forEach(f=>vm.runInContext(fs.readFileSync(path.join(A,f),'utf8'),ctx,{filename:f}));
const html=fs.readFileSync(path.join(A,'index.html'),'utf8');
const pure=html.slice(html.indexOf('/*PURE_START*/'),html.indexOf('/*PURE_END*/'));
vm.runInContext('"use strict";'+pure,ctx,{filename:'PURE'});
const M=ctx.module.exports;
let fail=0,ok=0;
function t(name,cond,extra){if(cond){ok++;}else{fail++;console.log('GAGAL:',name,extra||'');}}

// 1. deteksi model == perilaku lama (implementasi acuan di legacy_detect.js)
const legacy=(()=>{const m={exports:{}};new Function('module',fs.readFileSync(path.join(__dirname,'legacy_detect.js'),'utf8'))(m);return m.exports;})();
// Nama yang deteksinya memang berubah dari legacy (generasi baru dikenal /
// tahun eksplisit menang atas alias) tidak dibandingkan ke legacy di sini;
// dicek eksplisit per generasi di 1a di bawah.
const names=['livina','grand livina','livina xv','veloz','avanza','avanza g','grand avanza','grand new avanza','avanza veloz','terios','daihatsu terios','rush','toyota rush trd','innova','kijang innova','kijang','sigra','calya','toyota calya','granmax','gran max','daihatsu gran max pu','carry','suzuki carry pickup','mobilio','','   ','avanzaa','rushh','AVANZA 2015','Avanza2015','innova 2.4 G'];
const years=['','2003','2004','2008','2011','2012','2013','2014','2015','2017','2018','2019','2021','2022','2023','2024',"th 15","'16",'tahun 2020','1999'];
let nCase=0;
names.forEach(n=>years.forEach(y=>{
  const text=(n+' '+y).trim();nCase++;
  const a=legacy(text),r=M.detectModel(text);
  const pick=o=>({family:o.family,genIdx:o.genIdx,genLabel:o.genLabel,known:o.known,needYear:o.needYear,year:o.year,display:o.display,imgId:o.imgId===undefined?null:o.imgId});
  const exp=pick(a); if(exp.family==='agya')exp.imgId='agya'; // dulu null + special-case di geomFor
  t('detect "'+text+'"',JSON.stringify(pick(r))===JSON.stringify(exp),JSON.stringify(pick(r))+' != '+JSON.stringify(exp));
}));
console.log(nCase+' kasus deteksi dibandingkan dengan implementasi lama');

// 1a. deteksi yang berubah dari legacy: generasi baru + tahun eksplisit menang
[['Agya 2015','agya-2013'],['Agya 2023','agya'],['Toyota Agya GR Sport 2024','agya'],
 ['Ayla 2016','agya-2013'],['Daihatsu Ayla X 2023','agya'],
 ['Fortuner 2010','fortuner-2005'],['Fortuner VRZ 2019','fortuner-2016'],
 ['Pajero Sport 2012','pajero-sport-2009'],['Pajero Sport Dakar 2020','pajero-sport-2016'],
 ['Mitsubishi Xpander Cross 2021','xpander-cross'],['Nissan X-Trail 2016','xtrail'],
 ['Xpander 2015','livina-grand-facelift'],['Xpander Ultimate 2020','livina-allnew'],
 ['Nissan Livina All New 2015','livina-grand-facelift'],['Nissan Livina All New 2021','livina-allnew'],
 ['Innova Reborn 2014','innova-awal'],['Innova Reborn 2019','innova-reborn'],
 ['Innova Zenix 2019','innova-reborn'],['Innova Zenix 2023','innova-zenix'],['Zenix 2023','innova-zenix'],
 ['Brio 2015','brio-2012'],['Honda Brio RS 2020','brio'],['Brio','brio'],
 ['Yaris 2010','yaris-2006'],['Yaris 2016','yaris-2014'],['Yaris 2022','yaris-2021'],
 ['CR-V 2020','crv-2017'],['Honda CR-V 2024','crv-2023'],
 ['Mazda2 2018','mazda2'],['Nissan March 2013','march'],['Grand Vitara 2010','grand-vitara']].forEach(([text,id])=>{
  const r=M.detectModel(text);
  t('detect "'+text+'" -> '+id,r.known&&r.imgId===id,JSON.stringify(r));
});

// 1e. model baru kini dikenal (Civic, Vios, City, Altis, Stargazer, Creta, Xforce, Seltos, Sonet)
[['Civic Turbo 2018','civic-2016'],['civic','civic-2016'],['Honda Civic 2020','civic-2016'],
 ['Vios G 2019','vios-2013'],['City RS 2017','city-2014'],['Corolla Altis 2016','altis-2014'],
 ['Stargazer 2023','stargazer'],['Hyundai Creta 2022','creta'],['Xforce 2024','xforce'],
 ['Kia Seltos 2021','seltos'],['Sonet 2022','sonet'],['Kia Sonet','sonet']].forEach(([text,id])=>{
  const r=M.detectModel(text);
  t('detect "'+text+'" -> '+id,r.known&&r.imgId===id,JSON.stringify(r));
});

// 2. huruf titik stabil menurut urutan tap
function pts(){return {mobil:'Agya 2023',panelJobs:[],points:[]};}
let car=pts();
car.points.push({panel:5,type:'ngesol',view:'kiri',x:300,y:150});
car.points.push({panel:1,type:'ngesol',view:'kiri',x:60,y:190});
car.points.push({panel:3,type:'las',view:'kiri',x:150,y:140});
let w=M.sortedWork(car).filter(i=>i.kind==='point');
t('huruf tap: titik pertama tetap A',w.find(i=>i.point===car.points[0]).letter==='A');
t('huruf tap: kedua B, ketiga C',w.find(i=>i.point===car.points[1]).letter==='B'&&w.find(i=>i.point===car.points[2]).letter==='C');
t('daftar: urut A,B,C',w.map(i=>i.letter).join('')==='ABC');
car.panelJobs.push({panel:11,type:'cat'},{panel:3,type:'cat'});
let all=M.sortedWork(car);
t('daftar: panel dulu urut nomor (3 lalu 11)',all[0].panel===3&&all[1].panel===11&&all[2].kind==='point');
car.points.shift(); // hapus A -> sisanya rapat
w=M.sortedWork(car).filter(i=>i.kind==='point').map(i=>i.letter).join('');
t('hapus A: huruf dirapatkan A,B',w==='AB',w);
M.setPointLetters('position');
car=pts();
car.points.push({panel:5,type:'ngesol',view:'kiri',x:300,y:150});
car.points.push({panel:1,type:'ngesol',view:'kiri',x:60,y:190});
w=M.sortedWork(car).filter(i=>i.kind==='point');
t('mode position = cara lama (titik bumper jadi A)',w[0].panel===1&&w[0].letter==='A');
M.setPointLetters('tap');

car=pts();
[21,5,18,11,2,20,1,23,7,22].forEach(n=>car.panelJobs.push({panel:n,type:'cat'}));
const order=M.sortedWork(car).map(i=>i.panel).join(',');
t('urutan panel termasuk 18-23 depan->belakang',order==='1,2,18,5,22,23,11,7,20,21',order);
t('nama tiang tengah 22/23',M.PANELS[22]==='Tiang tengah kiri'&&M.PANELS[23]==='Tiang tengah kanan',M.PANELS[22]+'/'+M.PANELS[23]);

// 3. pemilih panel terhadap ID map Agya asli

// 4. sintetis: garis tebal 3px antara panel 1 (kiri) dan 2 (kanan), exclude di bawah
(function(){
  const w=40,h=20,idd=new Uint8ClampedArray(w*h*4),exd=new Uint8ClampedArray(w*h*4);
  const colors={'10,0,0':1,'0,10,0':2};
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){const o=(y*w+x)*4;
    if(x<18){idd[o]=10;} else if(x>=21){idd[o+1]=10;} // 18..20 = garis (hitam)
    if(y>=16)exd[o+3]=255;}
  const P=(x,y,s)=>M.pickPanelFromIdData(idd,exd,w,h,x,y,colors,s===undefined?4:s);
  t('pick: di dalam panel',P(5,5)===1&&P(30,5)===2);
  t('pick: di tengah garis tetap salah satu panel tetangga',[1,2].includes(P(19,5)));
  t('pick: garis dekat kiri -> panel 1',P(18,5)===1);
  t('pick: garis dekat kanan -> panel 2',P(20,5)===2);
  t('pick: exclude -> -1',P(5,17)===-1);
  t('pick: snap 0 di garis -> 0 (tidak menebak)',P(19,5,0)===0);
})();

// 5. penanda "line point": padat tapi tidak bertumpuk, titik tepat di tempatnya
function layoutStats(L){
  let minBadge=1e9,onDot=1e9,cross=0;
  for(let i=0;i<L.length;i++){
    for(let j=i+1;j<L.length;j++)minBadge=Math.min(minBadge,Math.hypot(L[i].x-L[j].x,L[i].y-L[j].y));
    for(let j=0;j<L.length;j++)if(i!==j)onDot=Math.min(onDot,Math.hypot(L[i].x-L[j].ax,L[i].y-L[j].ay));
    for(let j=i+1;j<L.length;j++){
      const o=(p,q,r)=>(q.x-p.x)*(r.y-p.y)-(q.y-p.y)*(r.x-p.x);
      const a={x:L[i].ax,y:L[i].ay},b={x:L[i].x,y:L[i].y},c={x:L[j].ax,y:L[j].ay},d={x:L[j].x,y:L[j].y};
      if(o(c,d,a)*o(c,d,b)<0&&o(a,b,c)*o(a,b,d)<0)cross++;
    }
  }
  return {minBadge,onDot,cross};
}
(function(){
  const V=ctx.MODEL_PACK.agya.kiri,R=V.rect;
  const panels=Object.keys(V.idmap.panels).map(k=>({id:+k,lx:R[0]+V.idmap.panels[k].c[0]/100*R[2],ly:R[1]+V.idmap.panels[k].c[1]/100*R[3]}));
  const g={idmap:V.idmap,mirror:false,panels};
  const c={mobil:'Agya 2023',panelJobs:panels.map(p=>({panel:p.id,type:'cat'})),
    points:[{panel:5,type:'ngesol',view:'kiri',x:330,y:150},{panel:5,type:'las',view:'kiri',x:345,y:160},{panel:1,type:'ketok',view:'kiri',x:60,y:190},{panel:9,type:'las',view:'kiri',x:560,y:140}]};
  const L=M.markerLayout(c,g,'kiri');
  const st=layoutStats(L);
  t('penanda padat: '+L.length+' penanda, jarak antar badge >= 26',st.minBadge>=26,'min='+st.minBadge.toFixed(1));
  t('penanda padat: badge tidak menutup titik lain',st.onDot>=17,'min='+st.onDot.toFixed(1));
  t('penanda padat: garis tidak saling silang',st.cross===0,'silang='+st.cross);
  t('penanda: semua di dalam kanvas',L.every(m=>m.x>=13&&m.x<=627&&m.y>=13&&m.y<=287));
  const pt=L.filter(m=>m.kind==='point');
  t('titik tap: titik penanda persis di lokasi tap',pt.some(m=>m.ax===330&&m.ay===150)&&pt.some(m=>m.ax===60&&m.ay===190));
  t('panel: titik penanda = titik label panel',L.filter(m=>m.kind==='panel').every(m=>{const p=panels.find(q=>q.id===m.id);return m.ax===p.lx&&m.ay===p.ly;}));
  t('badge menjauh dari titiknya (ada garis)',L.every(m=>Math.hypot(m.x-m.ax,m.y-m.ay)>=21));
  const L2=M.markerLayout(c,g,'kiri');
  t('tata letak deterministik',JSON.stringify(L)===JSON.stringify(L2));
  const svg=M.markerLayout?true:false;
})();


// 6. matriks panel-per-tampak (user 2026-12-29): pilih hanya dari
// tampak boleh, arsiran sinkron semua tampak boleh, badge hanya
// tampak tap, tampak kosong tidak dicetak
(function(){
  const Mtx={1:['kiri','depan'],2:['depan','atas'],3:['kiri'],4:['kanan'],
   5:['kiri'],6:['kanan'],7:['kiri'],8:['kanan'],9:['kiri'],10:['kanan'],
   11:['atas'],12:['belakang'],13:['kiri','kanan','belakang'],
   14:['kiri','depan','atas'],15:['kanan','depan','atas'],16:['kiri'],17:['kanan'],
   18:['kiri'],19:['kanan'],20:['kiri'],21:['kanan'],22:['kiri'],23:['kanan'],
   24:['depan'],25:['depan'],26:['belakang'],27:['kiri'],28:['kanan']};
  t('matriks persis tabel user',JSON.stringify(M.PANEL_VIEWS)===JSON.stringify(Mtx));
  t('matriks: bumper depan kanan/atas tidak boleh',!M.panelAllowed(1,'kanan')&&!M.panelAllowed(1,'atas')&&M.panelAllowed(1,'kiri')&&M.panelAllowed(1,'depan'));
  let c={panelJobs:[{panel:2,type:'cat',view:'depan'}],points:[]};
  t('sinkron: kap ditap depan, arsiran tampil depan+atas',!!M.panelState(c,'depan')[2]&&!!M.panelState(c,'atas')[2]);
  t('sinkron: kap tidak tampil kiri/kanan/belakang',!M.panelState(c,'kiri')[2]&&!M.panelState(c,'kanan')[2]&&!M.panelState(c,'belakang')[2]);
  t('daftar tetap satu pekerjaan',M.sortedWork(c).length===1);
  const g={mirror:false,panels:[{id:2,lx:320,ly:80},{id:12,lx:500,ly:150},{id:14,lx:200,ly:90}]};
  t('badge hanya tampak tap (depan)',M.markerLayout(c,g,'depan').map(m=>m.id).join()=='2');
  t('badge tidak double di atas, arsiran saja',M.markerLayout(c,g,'atas').length===0);
  c={panelJobs:[{panel:12,type:'ganti'}],points:[]}; // data lama tanpa view
  t('data lama: arsiran hanya tampak boleh (belakang)',!!M.panelState(c,'belakang')[12]&&!M.panelState(c,'kiri')[12]&&!M.panelState(c,'atas')[12]);
  t('data lama: badge satu di tampak boleh pertama',M.markerLayout(c,g,'belakang').map(m=>m.id).join()=='12'&&M.markerLayout(c,g,'kiri').length===0);
  c={panelJobs:[{panel:14,type:'cat',view:'kiri'},{panel:14,type:'ganti',view:'depan'}],points:[]};
  t('badge panel tidak double antar tampak',M.markerLayout(c,g,'kiri').length===1&&M.markerLayout(c,g,'depan').length===0&&M.markerLayout(c,g,'atas').length===0);
  t('label: hanya tampak pemilihan (spion tap kiri+depan, atas sinkron saja tidak ikut)',M.labelViews(c).join()=='kiri,depan');
  c={panelJobs:[{panel:2,type:'cat',view:'depan'}],points:[]};
  t('label: kap tap depan, atas sinkron tidak ikut print',M.labelViews(c).join()=='depan');
  c={panelJobs:[{panel:2,type:'cat'}],points:[]}; // data lama tanpa view
  t('label: data lama kap = tampak boleh pertama (depan)',M.labelViews(c).join()=='depan');
  c={panelJobs:[{panel:11,type:'cat',view:'atas'}],points:[{panel:5,type:'las',view:'kiri',x:1,y:1}]};
  t('label: atap+titik kiri = kiri,atas saja',M.labelViews(c).join()=='kiri,atas');
  t('label: kosong = tidak ada tampak dicetak',M.labelViews({panelJobs:[],points:[]}).length===0);
  t('panel baru: grill depan saja, body kit ikut posisi bumper',
    M.panelAllowed(24,'depan')&&!M.panelAllowed(24,'kiri')&&
    M.panelAllowed(25,'depan')&&!M.panelAllowed(25,'kiri')&&
    M.panelAllowed(26,'belakang')&&!M.panelAllowed(26,'kanan')&&
    M.panelAllowed(27,'kiri')&&!M.panelAllowed(27,'kanan')&&M.panelAllowed(28,'kanan'));
  c={panelJobs:[{panel:24,type:'cat',view:'depan'},{panel:25,type:'ganti',view:'depan'},{panel:26,type:'cat',view:'belakang'}],points:[]};
  t('panel baru: nama + label hanya tampak pemilihan',
    M.sortedWork(c).map(i=>i.panel).join()=='25,24,26'&&M.labelViews(c).join()=='depan,belakang',
    M.sortedWork(c).map(i=>i.panel).join()+' '+M.labelViews(c).join());
})();


// 7. audit UX 110: normalisasi data lama, saran varian, hitungan, urutan ganti<cat
(function(){
  const cars=M.normalizeCarsData([
    {id:'a',plat:123,mobil:'Avanza 2015',status:'ngawur',masuk:'rusak',
     panelJobs:[{panel:5,type:'cat',view:'kiri'},{panel:5,type:'cat',view:'kiri'},
       {panel:99,type:'cat'},{panel:5,type:'ganti',view:'kiri'},{panel:'7',type:'poles',view:'salah'}],
     points:[{panel:7,type:'ngesol',view:'kiri',x:9999,y:-5},{panel:7,type:'cat',view:'kiri',x:1,y:1}],
     mesin:[' Ganti oli ','ganti oli',''],lainnya:['GANTI OLI','Cuci','cuci']},
    null,'rusak',
    {id:'a',plat:'B 1',mobil:'Brio'}]);
  t('normalisasi: data rusak dibuang, id dobel diganti',cars.length===2&&cars[0].id!==cars[1].id);
  t('normalisasi: field jadi string, status asing antre, tahun pindah box',
    cars[0].plat==='123'&&cars[0].status==='antre'&&cars[0].mobil==='Avanza'&&cars[0].tahun==='2015');
  t('normalisasi: panelJobs valid+dedupe',cars[0].panelJobs.length===3,JSON.stringify(cars[0].panelJobs));
  t('normalisasi: titik valid+dijepit',cars[0].points.length===1&&cars[0].points[0].x===640&&cars[0].points[0].y===0);
  t('normalisasi: mesin/lainnya dedupe lintas daftar',
    cars[0].mesin.join()+'|'+cars[0].lainnya.join()==='Ganti oli|Cuci',
    cars[0].mesin.join()+'|'+cars[0].lainnya.join());
  t('mobil kosong hantu terdeteksi',M.carIsEmpty({plat:'',mobil:'',panelJobs:[],points:[],mesin:[],lainnya:[]})&&
    !M.carIsEmpty({plat:'B 1',panelJobs:[],points:[],mesin:[],lainnya:[]}));
  const c={panelJobs:[{panel:5,type:'cat',view:'kiri'},{panel:5,type:'ganti',view:'kiri'}],
    points:[{panel:7,type:'ngesol',view:'kiri',x:1,y:1}],mesin:['Oli'],lainnya:['Cuci','Kaca film']};
  t('hitungan kartu termasuk lainnya',M.workCount(c)===6,String(M.workCount(c)));
  const order=M.sortedWork(c).filter(i=>i.kind==='panel').map(i=>i.type).join(',');
  t('daftar: ganti sebelum cat full panel sama',order==='ganti,cat',order);
  t('saran: varian dipertahankan',M.suggestionApply('TOYOTA AVANZA VELOZ 1.5 Q 2019','Avanza')==='AVANZA VELOZ 1.5 Q',
    M.suggestionApply('TOYOTA AVANZA VELOZ 1.5 Q 2019','Avanza'));
  t('saran: ketikan sebagian tidak dobel',M.suggestionApply('AVAN','Avanza')==='AVANZA');
  t('saran: trim dipertahankan',M.suggestionApply('HONDA BRIO RS','Brio')==='BRIO RS');
  t('saran: merek di hint tidak dobel',M.suggestionApply('FORD RANGER WILDTRAK','Ford Ranger')==='FORD RANGER WILDTRAK',
    M.suggestionApply('FORD RANGER WILDTRAK','Ford Ranger'));
})();

console.log(`${ok} lulus, ${fail} gagal`);
process.exit(fail?1:0);

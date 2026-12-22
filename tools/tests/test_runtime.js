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
const names=['livina','grand livina','livina xv','nissan livina all new','xpander','xpander ultimate','mitsubishi xpander cross','veloz','avanza','avanza g','grand avanza','grand new avanza','avanza veloz','terios','daihatsu terios','rush','toyota rush trd','innova','kijang innova','innova reborn','innova zenix','zenix','kijang','agya','toyota agya gr sport','ayla','daihatsu ayla x','sigra','calya','toyota calya','brio','honda brio rs','granmax','gran max','daihatsu gran max pu','carry','suzuki carry pickup','mobilio','pajero sport','fortuner','civic','','   ','avanzaa','rushh','x-trail','AVANZA 2015','Avanza2015','innova 2.4 G'];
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
[21,5,18,11,2,20,1].forEach(n=>car.panelJobs.push({panel:n,type:'cat'}));
const order=M.sortedWork(car).map(i=>i.panel).join(',');
t('urutan panel termasuk 18-21 depan->belakang',order==='1,2,18,5,11,20,21',order);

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

// 5. penanda: tidak saling menimpa, huruf tetap di titik tap
(function(){
  const g={idmap:{},mirror:false,panels:[{id:3,lx:100,ly:100},{id:5,lx:104,ly:102},{id:6,lx:300,ly:100}]};
  const c={mobil:'x',panelJobs:[{panel:3,type:'cat'},{panel:5,type:'cat'},{panel:6,type:'cat'}],points:[{panel:3,type:'las',view:'kiri',x:300,y:100}]};
  const L=M.markerLayout(c,g,'kiri');
  let minD=1e9;for(let i=0;i<L.length;i++)for(let j=i+1;j<L.length;j++)minD=Math.min(minD,Math.hypot(L[i].x-L[j].x,L[i].y-L[j].y));
  t('penanda: jarak antar penanda >= 28',minD>=28,'minD='+minD);
  const pt=L.find(m=>m.kind==='point');t('penanda: huruf persis di titik tap',pt.x===300&&pt.y===100);
})();

console.log(`${ok} lulus, ${fail} gagal`);
process.exit(fail?1:0);

// Implementasi ACUAN deteksi model versi lama (sebelum registry.js), disalin apa adanya dari index.html
// lama. Dipakai test_runtime.js untuk memastikan registry.js menghasilkan keputusan yang sama.
// Jangan dipakai di aplikasi. Stub di bawah menggantikan fungsi template gambar parametrik.
function detectCarTemplateProto(){return {template:null};}
var GENERIC_TEMPLATE=null;
function legacyDetectModel(text){
  var t=" "+String(text||"").toLowerCase().replace(/[^a-z0-9]+/g," ")+" ";
  var ym=t.match(/\b(19|20)(\d\d)\b/);
  var year=ym?parseInt(ym[0],10):null;
  function has(s){return t.indexOf(" "+s+" ")>=0||t.indexOf(" "+s)>=0&&t.indexOf(s+" ")>=0;}
  var fam=null,forcedGen=null,aliasNote="";
  if(has("xpander")){fam="livina";forcedGen=2;aliasNote="Xpander (bentuk Livina All New)";}
  else if(has("veloz")){fam="avanza";aliasNote="Veloz (bentuk Avanza)";}
  else if(has("xenia")){fam="avanza";aliasNote="Xenia (bentuk Avanza)";}
  else if(has("terios")){fam="rush";aliasNote="Terios (bentuk Rush)";}
  else if(has("livina"))fam="livina";
  else if(has("avanza"))fam="avanza";
  else if(has("rush"))fam="rush";
  else if(has("innova")||has("kijang")||has("zenix")||has("reborn"))fam="innova";
  else if(has("agya"))fam="agya";
  else if(has("ayla")){fam="agya";aliasNote="Ayla (gambar Agya, bentuk sama)";}
  else if(has("sigra"))fam="sigra";
  else if(has("calya")){fam="sigra";aliasNote="Calya (gambar Sigra, bentuk sama)";}
  else if(has("mobilio"))fam="mobilio";
  else if(has("fortuner"))fam="fortuner";
  else if(has("pajero")&&has("sport")||has("pajerosport"))fam="pajero";
  else if(has("brio"))fam="brio";
  else if(has("granmax")||has("gran")&&has("max"))fam="granmax";
  else if(has("carry"))fam="carry";
  var SIMPLE={agya:[null,"Agya 2023 ke atas"],sigra:["sigra","Sigra / Calya"],brio:["brio","Brio"],
    granmax:["granmax-pickup","Gran Max Pickup"],carry:["carry-pickup","Carry Pickup"],mobilio:["mobilio","Mobilio (2014-2021)"]};
  if(SIMPLE[fam])return{family:fam,genIdx:0,genLabel:SIMPLE[fam][1],known:true,needYear:false,year:year,
    display:(aliasNote?aliasNote+" \u00B7 ":"")+SIMPLE[fam][1]+((fam==="agya"||fam==="sigra"||fam==="brio"||fam==="granmax"||fam==="carry"||fam==="mobilio")?"":" (gambar garis)"),template:null,imgId:SIMPLE[fam][0]};
  if(!fam)return{family:"generic",genIdx:1,genLabel:"Mobil umum",known:false,needYear:false,year:year,display:"Mobil umum",template:GENERIC_TEMPLATE};
  var gens={
    livina:[["Grand Livina lama (sebelum 2013)",2012],["Grand Livina facelift (2013-2018)",2018],["Livina All New (2019 ke atas)",9999]],
    avanza:[["Avanza lama (2004-2011)",2011],["Avanza (2012-2014)",2014],["Grand Avanza (2015-2018)",2018],["Grand Avanza facelift (2019-2021)",2021],["Avanza baru (2022 ke atas)",9999]],
    rush:[["Rush lama, ban serep belakang (sebelum 2018)",2017],["Rush baru (2018 ke atas)",9999]],
    innova:[["Kijang Innova (sebelum 2016)",2015],["Innova Reborn (2016-2022)",2022],["Innova Zenix (2023 ke atas)",9999]],
    fortuner:[["Fortuner (2016 ke atas)",9999]],
    pajero:[["Pajero Sport (2016 ke atas)",9999]]
  }[fam];
  var genIdx=null;
  if(fam==="innova"&&has("zenix"))genIdx=2;
  else if(fam==="innova"&&has("reborn"))genIdx=1;
  else if(fam==="livina"&&(has("all new")||t.indexOf(" all new ")>=0))genIdx=2;
  else if(forcedGen!==null)genIdx=forcedGen;
  else if(year!==null){genIdx=gens.length-1;for(var i=0;i<gens.length;i++){if(year<=gens[i][1]){genIdx=i;break;}}}
  var needYear=genIdx===null;
  if(needYear)genIdx=fam==="avanza"?2:Math.min(1,gens.length-1); /* generasi umum/tengah */
  var label=gens[genIdx][0];
  var protoText=String(text||"");
  if(fam==="innova"&&!/innova/i.test(protoText))protoText+=" innova";
  var IMGID={livina:["livina-grand-awal","livina-grand-facelift","livina-allnew"],
    avanza:["avanza-awal","avanza-2012","avanza-2015","avanza-2019","avanza-2022"],
    rush:["rush-awal","rush-2018"],
    innova:["innova-awal","innova-reborn","innova-zenix"],
    fortuner:["fortuner-2016"],pajero:["pajero-sport-2016"]}[fam];
  return{family:fam,genIdx:genIdx,genLabel:label,known:true,needYear:needYear,year:year,
    display:(aliasNote?aliasNote+" \u00B7 ":"")+label+(((fam==="avanza"&&(genIdx===0||genIdx===1||genIdx===2||genIdx===3||genIdx===4))||(fam==="innova"&&(genIdx===0||genIdx===1||genIdx===2))||(fam==="rush"&&(genIdx===0||genIdx===1))||(fam==="livina"&&(genIdx===0||genIdx===1||genIdx===2))||fam==="fortuner"||fam==="pajero")?"":" (gambar garis)"),
    template:detectCarTemplateProto(protoText).template,imgId:IMGID?IMGID[genIdx]:null};
}


module.exports=legacyDetectModel;

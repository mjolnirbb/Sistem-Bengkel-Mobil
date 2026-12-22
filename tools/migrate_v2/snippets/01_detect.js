/* Deteksi model dari teks "Jenis Mobil". Semua aturan ada di
   models/registry.js (MODEL_REGISTRY): fungsi ini tidak perlu diubah
   saat menambah model. */
function modelIsIdmap(id){
  return typeof IMG_TEMPLATES!=="undefined"&&!!IMG_TEMPLATES[id]&&!!IMG_TEMPLATES[id].kiri&&!!IMG_TEMPLATES[id].kiri.idmap;
}
function modelHelpText(){
  var seen={},out=[];
  (typeof MODEL_REGISTRY!=="undefined"?MODEL_REGISTRY:[]).forEach(function(e){
    if(e.hint&&!seen[e.hint]){seen[e.hint]=1;out.push(e.hint);}});
  return out.join(", ");
}
function detectModel(text){
  var t=" "+String(text||"").toLowerCase().replace(/[^a-z0-9]+/g," ")+" ";
  var ym=t.match(/\b(19|20)(\d\d)\b/);
  var year=ym?parseInt(ym[0],10):null;
  function has(s){return t.indexOf(" "+s+" ")>=0||t.indexOf(" "+s)>=0&&t.indexOf(s+" ")>=0;}
  function hit(e){return e.match.some(function(k){return Array.isArray(k)?k.every(has):has(k);});}
  var reg=typeof MODEL_REGISTRY!=="undefined"?MODEL_REGISTRY:[];
  var entry=null,i;
  for(i=0;i<reg.length;i++){if(hit(reg[i])){entry=reg[i];break;}}
  if(!entry)return{family:"generic",genIdx:1,genLabel:"Mobil umum",known:false,needYear:false,year:year,display:"Mobil umum",template:GENERIC_TEMPLATE};
  var fam=entry,aliasNote="",forcedGen=null;
  if(entry.alias){
    aliasNote=entry.note||"";
    if(entry.gen!=null)forcedGen=entry.gen;
    fam=null;
    for(i=0;i<reg.length;i++){if(!reg[i].alias&&reg[i].family===entry.family){fam=reg[i];break;}}
    if(!fam)return{family:"generic",genIdx:1,genLabel:"Mobil umum",known:false,needYear:false,year:year,display:"Mobil umum",template:GENERIC_TEMPLATE};
  }
  if(fam.single){
    return{family:fam.family,genIdx:0,genLabel:fam.single.label,known:true,needYear:false,year:year,
      display:(aliasNote?aliasNote+" \u00B7 ":"")+fam.single.label+(modelIsIdmap(fam.single.id)?"":" (gambar garis)"),
      template:null,imgId:fam.single.id};
  }
  var gens=fam.gens,genIdx=null;
  (fam.pick||[]).forEach(function(p){if(genIdx===null&&has(p.has))genIdx=p.gen;});
  if(genIdx===null&&forcedGen!==null)genIdx=forcedGen;
  if(genIdx===null&&year!==null){genIdx=gens.length-1;for(i=0;i<gens.length;i++){if(year<=gens[i].until){genIdx=i;break;}}}
  var needYear=genIdx===null;
  if(needYear)genIdx=fam.fallbackGen!=null?fam.fallbackGen:1;
  var g=gens[genIdx],protoText=String(text||"");
  if(fam.protoKey&&!new RegExp(fam.protoKey,"i").test(protoText))protoText+=" "+fam.protoKey;
  return{family:fam.family,genIdx:genIdx,genLabel:g.label,known:true,needYear:needYear,year:year,
    display:(aliasNote?aliasNote+" \u00B7 ":"")+g.label+(modelIsIdmap(g.id)?"":" (gambar garis)"),
    template:detectCarTemplateProto(protoText).template,imgId:g.id};
}


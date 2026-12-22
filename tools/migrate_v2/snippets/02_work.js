/* Penomoran pekerjaan.
   - Nomor 1-17 = NOMOR PANEL (tetap, sama di semua mobil, lihat PANELS).
   - Huruf A, B, C... = TITIK ngesol/las/ketok.
   POINT_LETTERS="tap"      : huruf menurut urutan tap. Titik pertama yang
                              ditap tetap "A" walau titik baru ditambah.
   POINT_LETTERS="position" : huruf menurut posisi di mobil (cara lama; huruf
                              lama bisa berganti tiap ada titik baru). */
var POINT_LETTERS="tap";
function sortedWork(car){
  var items=[];
  (car.panelJobs||[]).forEach(function(j){items.push({kind:"panel",panel:j.panel,type:j.type});});
  (car.points||[]).forEach(function(p,ti){items.push({kind:"point",panel:p.panel,type:p.type,point:p,u:uOf(p),_tap:ti});});
  /* urutan kerja depan -> belakang; nomor panel yang tidak ada di daftar ini ditaruh di akhir menurut nomornya */
  var ORDER=[1,2,3,4,14,15,18,19,5,6,16,17,11,7,8,20,21,9,10,12,13],RANK={};
  ORDER.forEach(function(n,i){RANK[n]=i;});
  function rk(n){return RANK[n]!==undefined?RANK[n]:100+n;}
  var VIEW_ORDER={kiri:0,kanan:1,depan:2,belakang:3,atas:4};
  items.forEach(function(it,idx){it._idx=idx;});
  if(POINT_LETTERS==="position"){
    items.sort(function(a,b){
      if(rk(a.panel)!==rk(b.panel))return rk(a.panel)-rk(b.panel);
      var bySpot=(a.kind==="point"?1:0)-(b.kind==="point"?1:0);
      if(bySpot)return bySpot;
      var va=a.point?VIEW_ORDER[a.point.view]:5,vb=b.point?VIEW_ORDER[b.point.view]:5;
      if(va!==vb)return va-vb;
      if(a.point&&b.point){
        var top=a.point.view==="atas";
        var byPos=top?(a.point.y-b.point.y)||(a.point.x-b.point.x)
                     :(a.point.x-b.point.x)||(a.point.y-b.point.y);
        if(byPos)return byPos;
      }
      if(TYPE_ORDER[a.type]!==TYPE_ORDER[b.type])return TYPE_ORDER[a.type]-TYPE_ORDER[b.type];
      return a._idx-b._idx;
    });
  }else{
    /* panel dulu (urut nomor 1-17), lalu titik urut huruf A, B, C... */
    items.sort(function(a,b){
      var ka=a.kind==="point"?1:0,kb=b.kind==="point"?1:0;
      if(ka!==kb)return ka-kb;
      if(ka)return a._tap-b._tap;
      if(rk(a.panel)!==rk(b.panel))return rk(a.panel)-rk(b.panel);
      if(TYPE_ORDER[a.type]!==TYPE_ORDER[b.type])return TYPE_ORDER[a.type]-TYPE_ORDER[b.type];
      return a._idx-b._idx;
    });
  }
  var li=0,seq={},nSeq=0;
  items.forEach(function(it){
    if(it.kind==="point")it.letter=letterFor(POINT_LETTERS==="position"?li++:it._tap);
    else{if(!seq[it.panel])seq[it.panel]=++nSeq;it.disp=seq[it.panel];}
  });
  return items;
}

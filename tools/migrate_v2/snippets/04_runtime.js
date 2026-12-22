/* Data piksel ID map + exclude, di-cache per model/tampilan (g.key).
   Dulu didekode ulang di setiap tap. */
var IDMAP_DATA={};
function idmapData(g){
  if(IDMAP_DATA[g.key])return IDMAP_DATA[g.key];
  var im=idmapImg(g.idmap.id);
  if(!im||!im.complete||!im.naturalWidth)return null;
  function grab(img){
    var cv=document.createElement("canvas");cv.width=img.naturalWidth;cv.height=img.naturalHeight;
    var cx=cv.getContext("2d");cx.drawImage(img,0,0);
    try{return cx.getImageData(0,0,cv.width,cv.height);}catch(e){return null;}
  }
  var idd=grab(im);if(!idd)return null;
  var exd=null;
  if(g.idmap.exclude){
    var exi=idmapImg(g.idmap.exclude);
    if(exi&&exi.complete&&exi.naturalWidth){
      exd=grab(exi);
      if(exd&&(exd.width!==idd.width||exd.height!==idd.height))exd=null;
    }else return null; /* exclude belum selesai dimuat: jangan cache hasil setengah jadi */
  }
  var colors={};
  Object.keys(g.idmap.panels).forEach(function(k){var c=g.idmap.panels[k].rgb;colors[c[0]+","+c[1]+","+c[2]]=parseInt(k,10);});
  IDMAP_DATA[g.key]={id:idd,ex:exd,colors:colors};
  return IDMAP_DATA[g.key];
}
function panelAt(car,view,x,y){
  var det=detectModel(car.mobil),g=geomFor(view,det.template,det.family,det.imgId);
  var tx=g.mirror?640-x:x;
  if(g.idmap){
    /* Model ID map: panel = warna di ID map. Tidak ada tebakan "label
       terdekat": tap di garis dipindah ke piksel panel terdekat, tap di
       kaca/lampu/gril/roda tidak memilih panel apa pun. */
    if(tx<g.rect[0]||tx>=g.rect[0]+g.rect[2]||y<g.rect[1]||y>=g.rect[1]+g.rect[3])return null;
    var d=idmapData(g);
    if(!d)return null;
    var w=d.id.width,h=d.id.height;
    var px=Math.floor((tx-g.rect[0])/g.rect[2]*w),py=Math.floor((y-g.rect[1])/g.rect[3]*h);
    var snap=Math.max(1,Math.round(SNAP_UNITS*w/g.rect[2]));
    var n=pickPanelFromIdData(d.id.data,d.ex?d.ex.data:null,w,h,px,py,d.colors,snap);
    return n>0?n:null;
  }

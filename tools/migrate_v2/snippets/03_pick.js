/* Cari nomor panel di titik (px,py) pada gambar ID map (koordinat piksel).
   idd/exd = data RGBA (ID map / exclude, boleh null), w x h = ukuran gambar,
   colors = {"r,g,b": nomorPanel}, snap = jangkauan snap dalam piksel.
   Hasil:  n>0  nomor panel
           -1   titik ada di area yang dikecualikan (kaca, lampu, gril, roda)
            0   bukan panel dan tidak ada panel dalam jangkauan snap
   Tap persis di garis pemisah tidak jatuh ke "label terdekat" lagi, tetapi
   ke piksel panel TERDEKAT di sekitar titik itu. */
function pickPanelFromIdData(idd,exd,w,h,px,py,colors,snap){
  px=Math.max(0,Math.min(w-1,px));py=Math.max(0,Math.min(h-1,py));
  function pid(x,y){var o=(y*w+x)*4;return colors[idd[o]+","+idd[o+1]+","+idd[o+2]]||0;}
  function exc(x,y){return !!exd&&exd[(y*w+x)*4+3]>0;}
  if(exc(px,py))return -1;
  var n=pid(px,py);
  if(n)return n;
  var best=0,bd=1e18,r,dx,dy,x,y;
  for(r=1;r<=snap;r++){
    for(dy=-r;dy<=r;dy++)for(dx=-r;dx<=r;dx++){
      if(Math.max(Math.abs(dx),Math.abs(dy))!==r)continue;
      x=px+dx;y=py+dy;
      if(x<0||y<0||x>=w||y>=h||exc(x,y))continue;
      n=pid(x,y);
      if(n&&dx*dx+dy*dy<bd){bd=dx*dx+dy*dy;best=n;}
    }
    if(best&&(r+1)*(r+1)>bd)break;
  }
  return best;
}
var SNAP_UNITS=8; /* jangkauan snap di ruang gambar 640x300 */

/* Penanda "line point": titik kecil TEPAT di tempatnya (titik label panel / titik tap),
   garis tipis, lalu badge nomor/huruf yang ditempatkan di area kosong terdekat.
   Dengan begitu badge tidak menutupi tempat yang ditandai dan tidak saling bertumpuk.
   Layar dan cetak label memakai fungsi yang sama, jadi posisinya selalu identik.
   Hasil: [{kind,text,fs,x,y (badge),ax,ay (titik)}], urutan gambar: nomor panel dulu, huruf di atasnya. */
function markerLayout(car,g,view,items){
  var R=13,GAP=31,CLEAR=19;
  function cx(v){return Math.max(15,Math.min(625,v));}
  function cy(v){return Math.max(15,Math.min(285,v));}
  var ms=[],seen={};
  (items||sortedWork(car)).forEach(function(it){
    if(it.kind!=="point"||it.point.view!==view)return;
    ms.push({kind:"point",ax:Math.max(0,Math.min(640,it.point.x)),ay:Math.max(0,Math.min(300,it.point.y)),text:it.letter,fs:it.letter.length>1?12:15});
  });
  (car.panelJobs||[]).forEach(function(j){
    if(seen[j.panel])return;seen[j.panel]=1;
    var p=null;g.panels.forEach(function(q){if(q.id===j.panel)p=q;});
    if(!p)return;
    ms.push({kind:"panel",id:j.panel,ax:g.mirror?640-p.lx:p.lx,ay:p.ly,text:String(j.panel),fs:j.panel>9?12:15});
  });
  function segCross(a,b,c,d){
    function o(p,q,r){return (q.x-p.x)*(r.y-p.y)-(q.y-p.y)*(r.x-p.x);}
    var d1=o(c,d,a),d2=o(c,d,b),d3=o(a,b,c),d4=o(a,b,d);
    return d1*d2<0&&d3*d4<0;
  }
  function segDist(p,a,b){
    var vx=b.x-a.x,vy=b.y-a.y,l=vx*vx+vy*vy,t=l?((p.x-a.x)*vx+(p.y-a.y)*vy)/l:0;
    t=Math.max(0,Math.min(1,t));
    return Math.hypot(p.x-(a.x+t*vx),p.y-(a.y+t*vy));
  }
  var order=ms.slice().sort(function(a,b){return a.ax-b.ax||a.ay-b.ay;});
  var DIST=[28,40,54,70],NANG=16,placed=[];
  order.forEach(function(m){
    var ox=m.ax-320,oy=m.ay-150,ol=Math.hypot(ox,oy)||1;ox/=ol;oy/=ol;
    var cands=[];
    DIST.forEach(function(d){for(var k=0;k<NANG;k++){
      var an=k*2*Math.PI/NANG,dx=Math.cos(an),dy=Math.sin(an);
      cands.push({x:cx(m.ax+dx*d),y:cy(m.ay+dy*d),cost:d+16*(1-(dx*ox+dy*oy))});
    }});
    cands.sort(function(a,b){return a.cost-b.cost;});
    function ok(c,level){
      var i,q;
      if(Math.hypot(c.x-m.ax,c.y-m.ay)<R+8)return false;
      for(i=0;i<placed.length;i++){q=placed[i];
        if(Math.hypot(c.x-q.x,c.y-q.y)<(level>=2?2*R+1:GAP))return false;
        if(Math.hypot(c.x-q.ax,c.y-q.ay)<CLEAR)return false;
        if(level<1){
          if(segCross({x:m.ax,y:m.ay},c,{x:q.ax,y:q.ay},{x:q.x,y:q.y}))return false;
          if(segDist({x:q.x,y:q.y},{x:m.ax,y:m.ay},c)<R+2)return false;
          if(segDist(c,{x:q.ax,y:q.ay},{x:q.x,y:q.y})<R+2)return false;
        }
      }
      /* badge ini juga tidak boleh menutupi titik penanda lain yang belum ditempatkan */
      for(i=0;i<ms.length;i++){if(ms[i]!==m&&placed.indexOf(ms[i])<0&&Math.hypot(c.x-ms[i].ax,c.y-ms[i].ay)<CLEAR)return false;}
      return true;
    }
    var pick=null,lv;
    for(lv=0;lv<=2&&!pick;lv++){for(var i=0;i<cands.length;i++){if(ok(cands[i],lv)){pick=cands[i];break;}}}
    if(!pick)pick=cands[0];
    m.x=pick.x;m.y=pick.y;placed.push(m);
  });
  var nums=ms.filter(function(m){return m.kind==="panel";}).sort(function(a,b){return a.id-b.id;});
  return nums.concat(ms.filter(function(m){return m.kind==="point";}));
}
function markerLead(m){ /* ujung garis di tepi badge, bukan di tengahnya */
  var dx=m.x-m.ax,dy=m.y-m.ay,l=Math.hypot(dx,dy)||1;
  return{x:m.x-dx/l*13,y:m.y-dy/l*13};
}
function markerSvg(list){
  var s="";
  list.forEach(function(m){
    var col=m.kind==="point"?"#dc2626":"#111",e=markerLead(m);
    s+='<line x1="'+m.ax+'" y1="'+m.ay+'" x2="'+e.x.toFixed(1)+'" y2="'+e.y.toFixed(1)+'" stroke="#fff" stroke-width="4" stroke-linecap="round" pointer-events="none"/>'+
      '<line x1="'+m.ax+'" y1="'+m.ay+'" x2="'+e.x.toFixed(1)+'" y2="'+e.y.toFixed(1)+'" stroke="'+col+'" stroke-width="1.8" stroke-linecap="round" pointer-events="none"/>'+
      '<circle cx="'+m.ax+'" cy="'+m.ay+'" r="4" fill="'+col+'" stroke="#fff" stroke-width="1.6" pointer-events="none"/>'+
      '<circle cx="'+m.x+'" cy="'+m.y+'" r="13" fill="'+col+'" stroke="#fff" stroke-width="2.5" pointer-events="none"/>'+
      '<text x="'+m.x+'" y="'+(m.y+5)+'" text-anchor="middle" font-size="'+m.fs+'" font-weight="800" font-family="ui-monospace,monospace" fill="#fff" pointer-events="none">'+m.text+'</text>';
  });
  return s;
}
function markerCanvas(ctx,list){
  ctx.lineCap="round";
  list.forEach(function(m){
    var e=markerLead(m);
    ctx.beginPath();ctx.moveTo(m.ax,m.ay);ctx.lineTo(e.x,e.y);
    ctx.strokeStyle="#fff";ctx.lineWidth=4;ctx.stroke();
    ctx.strokeStyle="#111";ctx.lineWidth=1.8;ctx.stroke();
    ctx.beginPath();ctx.arc(m.ax,m.ay,4,0,7);ctx.fillStyle="#111";ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=1.6;ctx.stroke();
  });
  ctx.textAlign="center";ctx.textBaseline="middle";
  list.forEach(function(m){
    ctx.beginPath();ctx.arc(m.x,m.y,13,0,7);
    ctx.fillStyle="#111";ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=2.5;ctx.stroke();
    ctx.fillStyle="#fff";ctx.font="800 "+m.fs+"px ui-monospace,monospace";
    ctx.fillText(m.text,m.x,m.y+1);
  });
}

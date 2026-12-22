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

/* Penanda nomor/huruf di diagram. Layar dan cetak label memakai fungsi
   yang sama, jadi posisinya selalu identik.
   - huruf titik: persis di titik tap
   - nomor panel: di titik label panel; bila menabrak penanda lain
     digeser ke tempat kosong terdekat. */
function markerLayout(car,g,view,items){
  var R=14,MIN=2*R+4,side=(view==="kiri"||view==="kanan");
  function cx(v){return Math.max(16,Math.min(624,v));}
  function cy(v){return Math.max(16,Math.min(284,v));}
  var fixed=[],nums=[],seen={};
  (items||sortedWork(car)).forEach(function(it){
    if(it.kind!=="point"||it.point.view!==view)return;
    fixed.push({kind:"point",x:cx(it.point.x),y:cy(it.point.y),text:it.letter,fs:it.letter.length>1?12:15});
  });
  (car.panelJobs||[]).forEach(function(j){
    if(seen[j.panel])return;seen[j.panel]=1;
    var p=null;g.panels.forEach(function(q){if(q.id===j.panel)p=q;});
    if(!p)return;
    var mx=g.mirror?640-p.lx:p.lx,my=p.ly+((!g.idmap&&j.panel===11&&side)?10:0);
    nums.push({kind:"panel",id:j.panel,x:cx(mx),y:cy(my),text:String(j.panel),fs:j.panel>9?12:15});
  });
  nums.sort(function(a,b){return a.id-b.id;});
  var placed=fixed.slice(),OFF=[[0,0],[0,-30],[30,0],[0,30],[-30,0],[22,-22],[22,22],[-22,22],[-22,-22],[0,-46],[46,0],[0,46],[-46,0]];
  nums.forEach(function(m){
    var bx=m.x,by=m.y,k,ok;
    for(k=0;k<OFF.length;k++){
      var x=cx(bx+OFF[k][0]),y=cy(by+OFF[k][1]);ok=true;
      for(var q=0;q<placed.length;q++){
        var dx=placed[q].x-x,dy=placed[q].y-y;
        if(dx*dx+dy*dy<MIN*MIN){ok=false;break;}
      }
      if(ok){m.x=x;m.y=y;break;}
    }
    placed.push(m);
  });
  return nums.concat(fixed); /* nomor digambar dulu, huruf di atasnya */
}
function markerSvg(list){
  var s="";
  list.forEach(function(m){
    s+='<circle cx="'+m.x+'" cy="'+m.y+'" r="14" fill="'+(m.kind==="point"?"#dc2626":"#111")+'" stroke="#fff" stroke-width="2.5" pointer-events="none"/>'+
      '<text x="'+m.x+'" y="'+(m.y+5)+'" text-anchor="middle" font-size="'+m.fs+'" font-weight="800" font-family="ui-monospace,monospace" fill="#fff" pointer-events="none">'+m.text+'</text>';
  });
  return s;
}
function markerCanvas(ctx,list){
  ctx.textAlign="center";ctx.textBaseline="middle";
  list.forEach(function(m){
    ctx.beginPath();ctx.arc(m.x,m.y,14,0,7);
    ctx.fillStyle="#111";ctx.fill();ctx.strokeStyle="#fff";ctx.lineWidth=2.5;ctx.stroke();
    ctx.fillStyle="#fff";ctx.font="800 "+m.fs+"px ui-monospace,monospace";
    ctx.fillText(m.text,m.x,m.y+1);
  });
}

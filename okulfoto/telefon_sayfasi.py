"""Telefonda açılan sayfa. Dış kaynak yüklemez; uygulama kurulmaz."""
import base64
from pathlib import Path

SAYFA = r"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="format-detection" content="telephone=no">
<title>Okul Foto</title>
<link rel="icon" href="@SIMGE@">
<link rel="apple-touch-icon" href="@SIMGE@">
<meta name="theme-color" content="#1D5C8A">
<style>
*{box-sizing:border-box}
html,body{height:100%;margin:0}
body{font:17px/1.4 system-ui,sans-serif;color:#1F2933;background:#F3F5F7;display:flex;
 flex-direction:column;padding:16px 16px calc(16px + env(safe-area-inset-bottom))}
#ust{color:#5F6C7B;font-size:15px}
h1{font-size:27px;line-height:1.2;margin:2px 0 0;overflow-wrap:anywhere}
main{flex:1;min-height:0;display:flex;flex-direction:column;align-items:center;
 justify-content:center;gap:14px;text-align:center;padding:14px 0}
#onizleme{max-width:100%;max-height:100%;min-height:0;border:1px solid #9AA5B1;background:#fff}
#kilavuz{width:min(52vw,220px);color:#5F6C7B}
#ileti{font-weight:600;text-wrap:balance;white-space:pre-line}
.dikkat{color:#A85400}.tamam{color:#1E7A46}
.sira{display:flex;gap:10px}
button,label.d{flex:1;display:block;text-align:center;font:600 17px/1.3 system-ui,sans-serif;
 padding:17px 6px;border-radius:6px;border:1px solid #C3CCD5;background:#fff;color:#1F2933;
 -webkit-tap-highlight-color:transparent}
.ana{background:#1D5C8A!important;border-color:#1D5C8A!important;color:#fff!important;flex:2!important}
button:disabled,label.kapali{opacity:.45;pointer-events:none}
[hidden]{display:none!important}
input[type=file]{position:absolute;width:1px;height:1px;opacity:0}
label.d:focus-within,button:focus-visible{outline:3px solid #8DB9DA;outline-offset:2px}
</style></head><body>
<div id="ust">Bağlanıyor…</div>
<h1 id="ad"></h1>
<main>
 <svg id="kilavuz" viewBox="0 0 133 171" fill="none" stroke="currentColor" stroke-width="2"
  aria-hidden="true"><rect x="1" y="1" width="131" height="169"/>
  <g stroke-dasharray="5 4"><ellipse cx="66.5" cy="69" rx="35" ry="50"/>
  <path d="M8 169c3-28 40-24 43-44M125 169c-3-28-40-24-43-44"/></g></svg>
 <img id="onizleme" alt="Beyaz arka planlı önizleme" hidden>
 <div id="ileti" role="status"></div>
</main>
<div class="sira" id="cekS" hidden>
 <button id="atla">Atla</button>
 <label class="d ana" id="cekL">Fotoğraf çek
  <input type="file" id="dosya" accept="image/*" capture="environment"></label>
</div>
<div class="sira" id="onayS" hidden>
 <button id="yeniden">Yeniden çek</button>
 <button id="onayla" class="ana">Onayla, sıradaki</button>
</div>
<script>
const $=i=>document.getElementById(i);
let d=null, mesgul=false, gosterilen=0, hata="", kopuk=0;
const IPUCU="Telefonu dik tutun. Baş ve omuzlar görünsün, üstte biraz boşluk kalsın.";

function ciz(){
  if(!d) return;
  const o=d.ogrenci, onay=d.cekim>0;
  $("ust").textContent=o?`${o.sube}  ·  ${o.no}  ·  ${d.sayac}`:"Okul Foto";
  $("ad").textContent=o?o.ad:"Bilgisayarda öğrenci seçin";
  $("cekS").hidden=onay||!o; $("onayS").hidden=!onay;
  $("kilavuz").style.display=onay?"none":""; $("onizleme").hidden=!onay;
  if(onay&&gosterilen!==d.cekim){gosterilen=d.cekim;$("onizleme").src="onizleme?"+d.cekim;}
  if(!onay) gosterilen=0;
  let m="",s="";
  if(kopuk>1){m="Bilgisayarla bağlantı koptu.\nAynı ağda olduğunuzu denetleyin.";s="dikkat";}
  else if(mesgul) m="İşleniyor…";
  else if(hata){m=hata;s="dikkat";}
  else if(onay){m=d.uyarilar.join("\n")||"Kadraj ve görüntü uygun.";s=d.uyarilar.length?"dikkat":"tamam";}
  else if(o) m=o.cekildi?"Fotoğrafı var; yeniden çekerseniz eskisinin yerine geçer.":IPUCU;
  $("ileti").textContent=m; $("ileti").className=s;
  for(const b of ["atla","yeniden","onayla"]) $(b).disabled=mesgul||kopuk>1;
  $("cekL").classList.toggle("kapali",mesgul||kopuk>1);
}
async function yolla(is,govde,o){
  mesgul=true; hata=""; ciz();
  try{
    const r=await fetch(is,{method:"POST",body:govde||"",
      headers:{"X-Ogrenci":o?o.no:"","X-Cekim":String(d.cekim)}});
    const j=await r.json();
    if(j.hata) hata=j.hata; else d=j;
    kopuk=0;
  }catch(e){hata="Gönderilemedi. Bağlantıyı denetleyip yeniden deneyin.";}
  mesgul=false; ciz();
}
async function yokla(){
  if(!mesgul){
    try{
      const r=await fetch("durum"); if(!r.ok) throw 0;
      const j=await r.json();
      if(!mesgul){
        if(d&&(j.cekim!==d.cekim||(j.ogrenci||{}).no!==(d.ogrenci||{}).no)) hata="";
        d=j; kopuk=0;
      }
    }catch(e){kopuk++;}
    ciz();
  }
  setTimeout(yokla,1500);
}
// Telefonda küçültülür: gönderim hızlanır, yön düzelir, HEIC tarayıcı açabiliyorsa JPEG olur.
function kucult(f){
  return new Promise(t=>{
    const u=URL.createObjectURL(f), i=new Image();
    const son=b=>{URL.revokeObjectURL(u);t(b||f);};
    i.onerror=()=>son(null);
    i.onload=()=>{
      const k=Math.min(1,2600/Math.max(i.naturalWidth,i.naturalHeight)), c=document.createElement("canvas");
      c.width=Math.round(i.naturalWidth*k); c.height=Math.round(i.naturalHeight*k);
      const x=c.getContext("2d"); x.imageSmoothingQuality="high"; x.drawImage(i,0,0,c.width,c.height);
      c.toBlob(son,"image/jpeg",0.95);
    };
    i.src=u;
  });
}
let hedef=null;
$("dosya").addEventListener("click",()=>{hedef=d.ogrenci;});   // çekim, düğmeye basılan andaki öğrencinindir
$("dosya").addEventListener("change",async e=>{
  const f=e.target.files[0]; e.target.value="";
  if(!f) return;
  mesgul=true; hata=""; ciz();
  await yolla("foto",await kucult(f),hedef);
});
$("onayla").onclick=()=>yolla("onayla",null,d.ogrenci);
$("yeniden").onclick=()=>yolla("yeniden",null,d.ogrenci);
$("atla").onclick=()=>yolla("atla",null,d.ogrenci);
yokla();
</script></body></html>
"""

# Simge sayfanın içinde gelir; ayrı istek ve anahtarsız adres gerekmez.
_SIMGE = base64.b64encode((Path(__file__).parent / "simge" / "telefon.png").read_bytes())
SAYFA = SAYFA.replace("@SIMGE@", "data:image/png;base64," + _SIMGE.decode("ascii"))

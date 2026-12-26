// varias pantallas a la vez: ?r=hoy,estrategias&y=0&h=844&w=390&f=saira,encode-sans (letra de prueba)
const q=new URLSearchParams(location.search),h=q.get("h")||844,w=q.get("w")||390,ys=(q.get("y")||"0").split(","),fs=(q.get("f")||"").split(",");
setTimeout(()=>(q.get("r")||"hoy").split(",").forEach((r,i)=>{const f=document.createElement("iframe");f.src=`/?m=${i}#${r}`;f.width=w;f.height=h;f.style.cssText="border:0;flex:none;background:#fff";document.body.append(f);
f.onload=()=>{if(fs[i]){const s=f.contentDocument.createElement("style");s.textContent=`@font-face{font-family:Prueba;src:url(/medir/${fs[i]}.woff2);font-weight:400 700;font-stretch:75% 112%}body{font-family:Prueba!important}`;f.contentDocument.head.append(s)}
const baja=()=>f.contentWindow.scrollTo(0,+(ys[i]??ys[0]));setTimeout(baja,900);setTimeout(baja,1500)}}),9000);

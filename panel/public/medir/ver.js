// varias pantallas de 390 px a la vez: ?r=hoy,estrategias,carteras&y=0&h=844
const q=new URLSearchParams(location.search),h=q.get("h")||844,w=q.get("w")||390,ys=(q.get("y")||"0").split(",");
setTimeout(()=>(q.get("r")||"hoy").split(",").forEach((r,i)=>{const f=document.createElement("iframe");f.src=`/?m=${i}#${r}`;f.width=w;f.height=h;f.style.cssText="border:0;flex:none;background:#fff";document.body.append(f);
f.onload=()=>setTimeout(()=>f.contentWindow.scrollTo(0,+(ys[i]??ys[0])),900)}),11000);

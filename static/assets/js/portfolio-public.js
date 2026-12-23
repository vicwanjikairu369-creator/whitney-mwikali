(async()=>{
const $=id=>document.getElementById(id);
try{
 const r=await fetch("/api/v1/portfolio/mr-kairu/public");if(!r.ok)throw Error();
 const p=(await r.json()).published;if(!p){$("status").textContent="This portfolio has not been published yet.";return;}
 for(const k of ["name","role","bio"])$(k).textContent=p[k]||"";
 if(p.portrait){$("portrait").src=p.portrait;$("portrait").hidden=false;}
 for(const k of ["projects","gallery"]){for(const item of p[k]||[]){
 const card=document.createElement("article");
 if(item.image){const img=document.createElement("img");img.src=item.image;img.alt=item.title||"Portfolio image";card.append(img);}
 const h=document.createElement("h3");h.textContent=item.title;const d=document.createElement("p");d.textContent=item.description;card.append(h,d);$(k).append(card);
 }$(k+"-section").hidden=!$(k).children.length;}
 $("status").hidden=true;$("content").hidden=false;
}catch(e){$("status").textContent="Portfolio could not be loaded. Please try again later.";}
})();
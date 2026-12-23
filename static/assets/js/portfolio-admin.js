(() => {
const token=sessionStorage.getItem("zaptruv_session_token"), $=id=>document.getElementById(id);
const base="/api/v1/portfolio/mr-kairu";
let draft, dirty=false, busy=false;
const status=m=>$("status").textContent=m;
async function api(path,opts={}) {
 const r=await fetch(base+path,{...opts,headers:{Authorization:"Bearer "+token,...opts.headers}});
 if(r.status===401){sessionStorage.removeItem("zaptruv_session_token");location.href="/login";throw Error("Session expired");}
 const data=await r.json().catch(()=>({}));if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:"Request failed");return data;
}
function mark(){dirty=true;status("Unsaved changes");}
function preview(img,url){img.hidden=!url;if(url)img.src=url;else img.removeAttribute("src");}
async function upload(file){if(!file)return null;return (await api("/upload",{method:"POST",headers:{"Content-Type":file.type},body:file})).url;}
function fileHandler(input,fn){input.onchange=async()=>{if(!input.files[0])return;busy=true;$("editor").disabled=true;try{const url=await upload(input.files[0]);fn(url);mark();}catch(e){status(e.message);}finally{input.value="";busy=false;$("editor").disabled=false;}};}
function renderList(key){
 const host=$(key);host.replaceChildren();
 draft[key].forEach((item,i)=>{
 const card=document.createElement("article");
 const title=document.createElement("input");title.placeholder="Title";title.value=item.title;title.maxLength=200;title.oninput=()=>{item.title=title.value;mark();};card.append(title);
 const desc=document.createElement("textarea");desc.placeholder="Description";desc.value=item.description;desc.maxLength=5000;desc.oninput=()=>{item.description=desc.value;mark();};card.append(desc);
 const img=document.createElement("img");img.alt="Image preview";preview(img,item.image);
 const file=document.createElement("input");file.type="file";file.accept="image/jpeg,image/png,image/webp";fileHandler(file,url=>{item.image=url;preview(img,url);});
 const remove=document.createElement("button");remove.textContent="Remove item";remove.onclick=()=>{draft[key].splice(i,1);renderList(key);mark();};
 const clear=document.createElement("button");clear.textContent="Remove image";clear.onclick=()=>{item.image="";preview(img,"");mark();};
 card.append(file,img,clear,remove);host.append(card);
 });
}
async function save(){draft.name=$("name").value;draft.role=$("role").value;draft.bio=$("bio").value;await api("/draft",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify(draft)});dirty=false;}
async function action(fn){$("editor").disabled=true;try{await fn();}catch(e){status(e.message);}finally{$("editor").disabled=false;}}
async function init(){if(!token){location.href="/login";return;}try{draft=(await api("/admin")).draft;
 for(const k of ["name","role","bio"]){$(k).value=draft[k]||"";$(k).oninput=mark;}
 preview($("portrait-preview"),draft.portrait);fileHandler($("portrait"),url=>{draft.portrait=url;preview($("portrait-preview"),url);});
 $("clear-portrait").onclick=()=>{draft.portrait="";preview($("portrait-preview"),"");mark();};
 for(const k of ["projects","gallery"]){draft[k]||=[];renderList(k);$("add-"+(k==="projects"?"project":"gallery")).onclick=()=>{if(draft[k].length>=100)return;draft[k].push({title:"",description:"",image:""});renderList(k);mark();};}
 $("save").onclick=()=>action(async()=>{await save();status("Draft saved.");});
 $("publish").onclick=()=>action(async()=>{if(!confirm("Save current changes and publish them publicly?"))return;await save();await api("/publish",{method:"POST"});status("Published.");});
 $("editor").disabled=false;status("Portfolio loaded.");
 }catch(e){status(e.message);}}
 window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue="";}});init();
})();
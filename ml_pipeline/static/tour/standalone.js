import mount, { HOUSES } from "./tour.bundle.js";
const nav=document.querySelector(".tour-standalone-nav");
const app=document.getElementById("tour-app");
const requested=new URL(location.href).searchParams.get("house");
const available = await Promise.all(Object.keys(HOUSES).map(async id => {
  try{
    const [meta,model]=await Promise.all([fetch("./"+id+"/tour.json",{method:"HEAD"}),fetch("./"+id+"/house.glb",{method:"HEAD"})]);
    return meta.ok&&model.ok?id:null;
  } catch {return null;}
})).then(ids=>ids.filter(Boolean));
const house=available.includes(requested)?requested:available[0]||"courtyard";
if(available.length>1){
  nav.hidden=false;
  for(const id of available){
    const a=document.createElement("a");a.href="?house="+id;a.append(document.createTextNode(HOUSES[id].title));
    if(id===house)a.setAttribute("aria-current","page");
    nav.append(a);
  }
}
try{
  const html = await fetch("./tour.html");
  if(!html.ok)throw Error("Khung xem không khả dụng");
  app.innerHTML=await html.text();
  mount({parentElement:app,data:{house,standalone:true}});
} catch {
  app.textContent="Thiếu tệp giao diện tour. Hãy mở bằng trình phục vụ HTTP đi cùng gói.";
}

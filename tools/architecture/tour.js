import {
  ACESFilmicToneMapping, AmbientLight, Box3, Color, DirectionalLight, HemisphereLight, MathUtils,
  Mesh, MeshStandardMaterial, PlaneGeometry,
  PCFShadowMap, PerspectiveCamera, Scene, SRGBColorSpace, Vector3, WebGLRenderer,
} from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

export const HOUSES = {
  courtyard: {title:'Nhà sân trong', subtitle:'Sân giữa lấy sáng nối lối vào với phòng khách, bếp và phòng ngủ.', edition:'01'},
  terrace: {title:'Nhà phố Victorian', subtitle:'Nhà mặt tiền hẹp với hiên phố và một chuỗi phòng mở dần ra vườn sau.', edition:'02'},
};

const slug = s => typeof s === "string" && /^[a-z][a-z0-9_-]{0,63}$/i.test(s);
const coords = (a,n) => Array.isArray(a) && a.length===n && a.every(Number.isFinite);
const box = b => coords(b,4) && b[0]<b[2] && b[1]<b[3];
const label = (x,fallback="") => typeof x==="string" && x.trim() ? x.trim().slice(0,250) : fallback;
const areaKind = o => o.kind==="outside" || /^(exterior|outdoor|front|court|courtyard|garden|yard|rear|porch|street|veranda)/.test(o.id);
const preferredEntry = data => data.stations.find(s=>s.id===data.entry) || data.stations.find(s=>!s.hidden);
const range = (a,b) => Math.hypot(a[0]-b[0],a[1]-b[1],a[2]-b[2]);

export function validateTour(raw) {
  if (!raw || !box(raw.bounds) || !Array.isArray(raw.stations)||!Array.isArray(raw.rooms)||!Array.isArray(raw.links)) throw Error("Không tìm thấy sơ đồ đúng định dạng");
  const ids = new Set(), roomIds = new Set(), adj = new Map(); let order=0;
  const stations = raw.stations.map(s=>{
    if (!s || !slug(s.id)||ids.has(s.id)||!coords(s.position,3)||!coords(s.lookAt,3)||range(s.position,s.lookAt)<.02) throw Error("Điểm tham quan không hợp lệ");
    ids.add(s.id); adj.set(s.id,new Set());
    const hidden=s.hidden===true||s.show===false;
    return {id:s.id,label:label(s.label,s.id),room:slug(s.room)?s.room:null,position:[...s.position],lookAt:[...s.lookAt],
      description:label(s.description),hidden,number:hidden?0:++order,
      image: s.image===true ? "views/"+s.id+".webp" : null,
      floor:label(s.floor,"Tầng trệt"),pointLabel:label(s.pointLabel)};
  });
  if (!order) throw Error("Chưa có điểm tham quan chính");
  const rooms = raw.rooms.map(r=>{
    if(!r||!slug(r.id)||roomIds.has(r.id)||!box(r.bounds)) throw Error("Vùng phòng không hợp lệ");
    roomIds.add(r.id);
    return {id:r.id,label:label(r.label,r.id),shortLabel:label(r.shortLabel),
      bounds:[...r.bounds], outside:areaKind(r),floor:label(r.floor,"Tầng trệt")};
  });
  const links = [];
  for (const e of raw.links) {
    if(!Array.isArray(e)||e.length!==2||!ids.has(e[0])||!ids.has(e[1])||e[0]===e[1]) throw Error("Lối đi không hợp lệ");
    if(adj.get(e[0]).has(e[1])) continue;
    adj.get(e[0]).add(e[1]); adj.get(e[1]).add(e[0]); links.push([...e]);
  }
  const byId = new Map(stations.map(s=>[s.id,s]));
  const entry = stations.find(s=>s.id===raw.entry&&!s.hidden)?.id || stations.find(s=>!s.hidden).id;
  const reached=new Set([entry]),todo=[entry];
  for(let i=0;i<todo.length;i++) for(const id of adj.get(todo[i])) if(!reached.has(id)){reached.add(id);todo.push(id);}
  if(stations.some(s=>!s.hidden&&!reached.has(s.id))) throw Error("Một điểm tham quan không nối với lối vào");
  return {bounds:[...raw.bounds],title:label(raw.title),subtitle:label(raw.subtitle),entry,stations,rooms,links,byId,adj,
    hasViews:raw.hasViews===true,
    // Optional fixed light direction, useful when a model's north differs from world -Z.
    sunDirection:coords(raw.sunDirection,3)?[...raw.sunDirection]:null,
  };
}

export function findRoute(tour, start, finish) {
  if(!tour.byId.has(start)||!tour.byId.has(finish)) return null;
  const queue=new Set(tour.byId.keys()), dist=new Map([[start,0]]), prev=new Map();
  while(queue.size){
    let node=null, best=Infinity;
    for(const id of queue){ const d=dist.get(id); if(d<best){node=id;best=d;} }
    if(node===null) return null;
    if(node===finish){const out=[];for(let p=node;p!==undefined;p=prev.get(p)) out.unshift(tour.byId.get(p));return out;}
    queue.delete(node);
    for(const next of tour.adj.get(node)){
      if(!queue.has(next)) continue;
      const cand=best+range(tour.byId.get(node).position,tour.byId.get(next).position);
      if(cand<(dist.get(next)??Infinity)){dist.set(next,cand);prev.set(next,node);}
    }
  }
  return null;
}

export function nearStations(tour,start) {
  const seen=new Set([start]), queue=[{id:start,first:null}], out=[];
  for(let i=0;i<queue.length;i++) for(const id of tour.adj.get(queue[i].id)||[]) {
    if(seen.has(id)) continue;seen.add(id);
    const s=tour.byId.get(id), first=queue[i].first||s;
    if(s.hidden) queue.push({id,first}); else out.push({station:s,first});
  }
  return out;
}

const html = (tag,name,text)=>{const x=document.createElement(tag); if(name)x.className=name; if(text)x.textContent=text;return x;};
const SVG_NS="http://www.w3.org/2000/svg";
const svg=(tag,attrs={})=>{const x=document.createElementNS(SVG_NS,tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,String(v));return x;};
const num = i=>String(i).padStart(2,"0");
const turnShortest=(from,to)=>from+Math.atan2(Math.sin(to-from),Math.cos(to-from));
const fmt = x => x.toLocaleString("vi-VN",{maximumFractionDigits:1});
function angle(pos,at){
  const x=at[0]-pos[0],y=at[1]-pos[1],z=at[2]-pos[2];
  return {yaw:Math.atan2(x,-z),pitch:Math.atan2(y,Math.hypot(x,z))};
}

export default function mountTour({parentElement,data}) {
  const root=parentElement.querySelector(".tour-shell");
  if(!root) return;
  const scopes = new AbortController(), warm = new AbortController();
  const {signal}=scopes;
  const el=s=>root.querySelector(s);
  const stage=el(".tour-stage"), canvas=el("canvas"), poster=el(".tour-poster"), start=el("[data-start]");
  const startWrap=el(".tour-start"), startNote=el("[data-start-note]"), exit=el("[data-exit]");
  const map=el(".tour-map"), list=el(".tour-stations"), currentPanel=el(".tour-current");
  const neighbors=el(".tour-neighbors"), pinLayer=el(".tour-pin-layer"), looks=el(".tour-look-controls"), status=el(".tour-status"), badge=el("[data-mode-badge]");
  const house=Object.hasOwn(HOUSES,data?.house)?data.house:"courtyard", config=HOUSES[house];
  const base=new URL(data?.standalone?"./":"./app/static/tour/",document.baseURI);
  const assets = new URL(house+"/",base);
  const preview = new URL("poster.webp",assets).href;
  const mql=matchMedia("(prefers-reduced-motion: reduce)");
  let renderer, scene, camera, model, skyGround, sun, hemi;
  let tour, current, selected=null, openRequest, width=1,height=1;
  let dead=false, raf=0, yaw=0, pitch=0, pointer=null, tourStatus="", moving=false, wasOpen=false, ready=false;
  let mapButtons=[], stationButtons=[], pins=[], roomGraphics=new Map(), mapFloor="", mapFocus;
  const direction=new Vector3(), anchor=new Vector3(), forward=new Vector3();
  let pendingPoster="";
  const prefix = label(data?.title,config.title);
  const themed=document.querySelector('[data-testid="stApp"]') || document.body;
  el("[data-title]").textContent=prefix;
  el("[data-subtitle]").textContent=config.subtitle;
  el("[data-edition] b").textContent=config.edition;
  start.disabled=true;

  function theme(){
    const color=getComputedStyle(themed).backgroundColor;
    const rgb=color.match(/[\d.]+/g)?.map(Number);
    const contrast=rgb?.slice(0,3).reduce((a,c,i)=>a+c*[.2126,.7152,.0722][i],0)??225;
    root.classList.toggle("tour-dark",!data?.standalone && rgb?.[3]!==0 && contrast < 106);
  }
  const themes=new MutationObserver(theme);
  if(!data?.standalone) {
    themes.observe(document.body,{attributes:true,attributeFilter:["class","style","data-theme"]});
    if(themed!==document.body)themes.observe(themed,{attributes:true,attributeFilter:["class","style","data-theme"]});
    themes.observe(document.documentElement,{attributes:true,attributeFilter:["class","style","data-theme"]});
  }
  theme();

  function showPoster(station=null) {
    const img=station?.image || (tour?.hasViews && station ? "views/"+station.id+".webp" : null);
    pendingPoster=img?new URL(img,assets).href:preview;
    poster.alt=img ? "Phối cảnh: "+station.label : "Phối cảnh "+prefix;
    if(poster.src!==pendingPoster){poster.hidden=false;poster.src=pendingPoster;}
  }
  poster.addEventListener("error",()=>{
    if(pendingPoster && pendingPoster!==preview){pendingPoster=preview;poster.src=preview;poster.alt="Phối cảnh "+prefix;}
    else if(pendingPoster===preview){poster.hidden=true;}
  },{signal});
  poster.addEventListener("load",()=>{if(!ready&&!moving)poster.hidden=false;},{signal});
  showPoster();

  function setStatus(message){if(tourStatus!==message){tourStatus=message;status.textContent=message;}}
  function phase(value){
    root.dataset.phase=value;stage.dataset.state=value;root.dataset.mode=value==="ready"||value==="moving"?"look":"plan";
    const live=value==="ready"||value==="moving";
    canvas.hidden=!live;
    poster.hidden=live;
    pinLayer.hidden=!live||value==="moving";
    startWrap.hidden=live;
    looks.hidden=!live;
    const failed=value==="fallback"||value==="unavailable";
    start.hidden=failed;start.disabled=value==="loading"||!tour;
    exit.hidden=!live;
    badge.textContent=live?"3D TRỰC TIẾP":failed?"MẶT BẰNG + ẢNH":"PHỐI CẢNH";
    start.childNodes[0].textContent=value==="loading"?"Đang tải mô hình ":"Vào tham quan 3D ";
    startNote.textContent=failed ? "Chọn một điểm trên mặt bằng để đọc thông tin." : value==="loading"?"Đang mở căn nhà. Bạn vẫn có thể xem mặt bằng.":"Kéo để nhìn quanh · Chọn điểm để di chuyển";
  }

  function bindPress(button, perform) {
    // Some touch browsers suppress the first synthesized click after a canvas drag.
    // Accept a small pointer-up gesture on these explicit controls; skip its duplicate click.
    let touch=null, skipTouchClick=0;
    button.addEventListener("pointerdown",event=>{
      if(event.pointerType==="touch" && !button.disabled){
        touch={id:event.pointerId,x:event.clientX,y:event.clientY};
      }
    },{signal});
    button.addEventListener("pointercancel",()=>touch=null,{signal});
    button.addEventListener("pointerup",event=>{
      if(event.pointerType!=="touch" || touch?.id!==event.pointerId)return;
      const moved=Math.hypot(event.clientX-touch.x,event.clientY-touch.y);
      touch=null;
      if(moved>8 || button.disabled)return;
      skipTouchClick=event.timeStamp+650;
      perform(event);
    },{signal});
    button.addEventListener("click",event=>{
      if(event.detail!==0 && event.timeStamp<skipTouchClick)return;
      if(!button.disabled)perform(event);
    },{signal});
  }

  function gotoButton(s, className, mapPoint=false) {
    const button=html("button",className);button.type="button";button.dataset.station=s.id;
    button.setAttribute("aria-label",(mapPoint?"Mặt bằng: ":"")+s.label);
    button.append(html("span","",num(s.number)));
    if(!mapPoint)button.append(document.createTextNode(" "+s.label));
    bindPress(button,()=>activate(s,false));
    return button;
  }

  function buildMap(floor) {
    mapFloor=floor;mapButtons=[];roomGraphics=new Map();
    map.replaceChildren();
    const outer=html("div","tour-map-inner");
    const [a,b,c,d]=tour.bounds;
    const pad=Math.max(c-a,d-b)*.095;
    const totalW=c-a+2*pad,totalH=d-b+2*pad;
    const view=svg("svg",{viewBox:[a-pad,b-pad,totalW,totalH].join(" "),preserveAspectRatio:"none","aria-hidden":"true"});
    // The inner box matches the same aspect ratio as SVG; CSS buttons align with SVG positions.
    const setBox=()=>{
      const w=map.clientWidth,h=map.clientHeight;
      if(!w||!h)return;
      const unit=Math.min(w/totalW,h/totalH);
      outer.style.width=totalW*unit+"px";outer.style.height=totalH*unit+"px";
    };
    mapFocus=setBox;
    outer.append(view);map.append(outer,html("span","tour-north","↑ BẮC"));
    view.append(svg("rect",{x:a,y:b,width:c-a,height:d-b,rx:.09,class:"tour-map-outline"}));
    for(const r of tour.rooms.filter(r=>r.floor===floor)){
      const [x,z,x2,z2]=r.bounds,sw=x2-x,sh=z2-z;
      const area=svg("rect",{x,y:z,width:sw,height:sh,rx:.045,class:"tour-map-room "+(r.outside?"tour-map-garden":"")});
      const title=svg("title");title.textContent=r.label+" · "+fmt(sw)+" × "+fmt(sh)+" m";area.append(title);
      view.append(area);roomGraphics.set(r.id,area);
      const text=r.shortLabel||r.label;
      const font=Math.max(.29,Math.min(.55, sw/(text.length*.58), sh*.40));
      const labelY=sh>1.7?z+.24+font*.52: (z+z2)/2;
      const coordsLabel={x:(x+x2)/2,y:labelY,"font-size":font,class:"tour-map-roomlabel"};
      const roomLabel=svg("text",coordsLabel);roomLabel.textContent=text;view.append(roomLabel);
    }
    for (const [p,q] of tour.links){
      const s=tour.byId.get(p),t=tour.byId.get(q);
      if(s.floor!==floor||t.floor!==floor)continue;
      view.append(svg("line",{x1:s.position[0],y1:s.position[2],x2:t.position[0],y2:t.position[2],class:"tour-map-path"}));
    }
    const scale=Math.min(2,Math.max(.5,Math.floor((c-a)/5)));
    view.append(svg("path",{d:`M ${a} ${d+pad*.42} h ${scale} m -${scale} -.13 v .26 m ${scale} -.26 v .26`,stroke:"currentColor","stroke-width":".06",fill:"none"}));
    const legend=svg("text",{x:a+scale+.2,y:d+pad*.47,"font-size":".45",fill:"currentColor"});legend.textContent=scale+" m";view.append(legend);
    for(const s of tour.stations.filter(s=>!s.hidden&&s.floor===floor)){
      const m=gotoButton(s,"tour-map-point",true);
      m.style.left=(s.position[0]-a+pad)/totalW*100+"%";m.style.top=(s.position[2]-b+pad)/totalH*100+"%";
      m.title=s.label;outer.append(m);mapButtons.push(m);
    }
    el("[data-floor]").textContent=floor;setBox();
  }

  function outlineSelection(s) {
    selected=s;
    root.dataset.station=s.id;
    if(s.floor!==mapFloor)buildMap(s.floor);
    for(const button of [...mapButtons,...stationButtons]){
      if(button.dataset.station===s.id)button.setAttribute("aria-current","location");else button.removeAttribute("aria-current");
    }
    for(const [id,g] of roomGraphics)g.classList.toggle("tour-map-active",id===s.room||id===s.id);
    currentPanel.hidden=false;
    el("[data-current-number]").textContent="ĐIỂM "+num(s.number)+" / "+num(stationButtons.length);
    el("[data-current-label]").textContent=s.label;
    el("[data-description]").textContent=s.description || "Điểm nhìn nằm trên lối đi nối các không gian.";
    const room=tour.rooms.find(r=>r.id===s.room||r.id===s.id);
    if(room&&!room.outside) {
      const [x,z,x2,z2]=room.bounds;
      el("[data-description]").textContent += " · "+fmt(x2-x)+" × "+fmt(z2-z)+" m trên sơ đồ.";
    }
    refreshLinks(s);
  }

  function refreshLinks(s) {
    neighbors.replaceChildren();pinLayer.replaceChildren();pins=[];
    for(const {station,first} of nearStations(tour,s.id)){
      const n=gotoButton(station,"tour-connector");
      n.replaceChildren(html("b","","→"),document.createTextNode(" "+station.label));
      neighbors.append(n);
      const p=gotoButton(station,"tour-pin");
      p.hidden=true;pinLayer.append(p);pins.push({button:p,first});
    }
  }

  function updatePins(){
    if(!ready||moving||!camera)return;
    camera.getWorldDirection(forward);
    for(const {button,first} of pins){
      anchor.fromArray(first.position);anchor.y-=.30;
      direction.subVectors(anchor,camera.position);
      const depth=direction.dot(forward);
      anchor.project(camera);
      const visible=depth>.2&&Math.abs(anchor.x)<.70&&anchor.y>-.68&&anchor.y<.6;
      button.hidden=!visible;
      if(visible){
        button.style.left=(anchor.x*.5+.5)*100+"%";button.style.top=(.5-.5*anchor.y)*100+"%";
      }
    }
  }

  function draw(){
    if(!camera||!renderer||!scene||dead)return;
    const cp=Math.cos(pitch);
    direction.set(Math.sin(yaw)*cp,Math.sin(pitch),-Math.cos(yaw)*cp);
    anchor.copy(camera.position).add(direction);camera.lookAt(anchor);
    renderer.render(scene,camera);updatePins();
  }

  function applyPose(s){
    camera.position.fromArray(s.position);
    ({yaw,pitch}=angle(s.position,s.lookAt));draw();
  }

  function resize(){
    mapFocus?.();
    if(!renderer||!camera)return;
    const w=Math.max(2,stage.clientWidth), h=Math.max(2,stage.clientHeight);
    if(w===width&&h===height)return;
    width=w;height=h;camera.aspect=w/h;camera.fov=(width<520?62:55);camera.updateProjectionMatrix();
    renderer.setSize(w,h,false);draw();
  }
  const observer=new ResizeObserver(resize); observer.observe(stage);observer.observe(map);

  function commitStation(s){
    moving=false;current=s;outlineSelection(s);phase("ready");applyPose(s);
    setStatus("Đã đến "+s.label+". Kéo để nhìn quanh hoặc chọn điểm tiếp theo.");
  }

  function move(target){
    if(!ready||moving||!current||target.hidden||target.id===current.id) return;
    const route=findRoute(tour,current.id,target.id);
    if(!route?.length)return;
    if(mql.matches||route.length<2){commitStation(target);return;}
    const pieces=[];let duration=0;
    for(let i=1;i<route.length;i++){
      const a=route[i-1].position,b=route[i].position;
      const len=range(a,b), milliseconds=MathUtils.clamp(len*285,235,980);
      pieces.push({a:new Vector3(...a),b:new Vector3(...b),start:duration,ms:milliseconds,yaw:angle(a,b).yaw});
      duration+=milliseconds;
    }
    // Move between the supplied eye-height waypoints only. Each corner is explicit.
    const maxDuration=3950,scale=Math.min(1,maxDuration/duration);
    const firstYaw=yaw;let phaseYaw=yaw,idx=0,previous=timeNow(),t0=previous;
    const goal=angle(target.position,target.lookAt);
    moving=true;phase("moving");pointer=null;
    setStatus("Đang đi đến "+target.label+"…");
    function step(ts){
      if(!ready||dead||!moving)return;
      const u=Math.min(duration,(ts-t0)/scale);
      let p=pieces[idx];
      while(u>=p.start+p.ms&&idx<pieces.length-1)p=pieces[++idx];
      const v=MathUtils.clamp((u-p.start)/p.ms,0,1);
      const ease=v*v*(3-2*v);
      camera.position.lerpVectors(p.a,p.b,ease);
      let intendedYaw=p.yaw, intendedPitch=MathUtils.lerp(pitch,-.04,.12);
      // Turn toward the furnished destination as the last leg finishes.
      if(idx===pieces.length-1&&v>.47){
        const t=MathUtils.smoothstep(v,.47,1);
        intendedYaw=MathUtils.lerp(p.yaw,turnShortest(p.yaw,goal.yaw),t);
        intendedPitch=MathUtils.lerp(-.04,goal.pitch,t);
      }
      if(idx===0 && v<.22)intendedYaw=MathUtils.lerp(firstYaw,turnShortest(firstYaw,intendedYaw),v/.22);
      const blend=1-Math.exp(-Math.min(75,ts-previous)/75); previous=ts;
      phaseYaw=MathUtils.lerp(phaseYaw,turnShortest(phaseYaw,intendedYaw),blend);
      yaw=phaseYaw;pitch=MathUtils.lerp(pitch,intendedPitch,blend);draw();
      if(u>=duration){raf=0;commitStation(target);return;}
      raf=requestAnimationFrame(step);
    }
    raf=requestAnimationFrame(step);
  }
  function timeNow(){return performance.now();}

  function activate(s, keyboard){
    if(root.dataset.phase==="loading") { selected=s; outlineSelection(s); return; }
    if(ready){move(s);return;}
    outlineSelection(s);showPoster(s);
    setStatus("Đang xem mặt bằng: "+s.label+".");
    if(keyboard)start.focus();
  }

  function freeTree(tree) {
    if(!tree)return;
    const geoms=new Set(), mats=new Set(), textures=new Set(), bitmaps=new Set();
    tree.traverse(o=>{
      if(o.geometry)geoms.add(o.geometry);
      for(const m of [].concat(o.material||[])){
        mats.add(m);for(const v of Object.values(m))if(v?.isTexture){textures.add(v);if(v.source?.data?.close)bitmaps.add(v.source.data);}
      }
    });
    textures.forEach(v=>v.dispose());mats.forEach(v=>v.dispose());geoms.forEach(v=>v.dispose());bitmaps.forEach(v=>v.close());
  }

  function fallback(msg) {
    cancelAnimationFrame(raf);raf=0;openRequest?.abort();openRequest=undefined; moving=false;ready=false;pointer=null;
    // Let the context-loss event complete before disposing the renderer.
    disposeScene();
    phase("fallback");showPoster(selected);setStatus(msg);
  }

  function disposeScene(){
    freeTree(model);model=undefined;
    freeTree(skyGround);skyGround=undefined;
    renderer?.dispose();sun?.shadow?.dispose();
    renderer=scene=camera=hemi=sun=undefined;width=1;height=1;
  }

  async function open(){
    if(!tour||openRequest||ready||dead)return;
    const controller=new AbortController();openRequest=controller;
    const file=new URL("house.glb",assets);
    let modelResult;
    phase("loading");setStatus("Đang tải mô hình 3D…");
    try {
      renderer=new WebGLRenderer({canvas,antialias:true,alpha:false, powerPreference:"high-performance"});
      // Respect touch hardware and thermal budget; the scene is redrawn only on interaction.
      const mobile=matchMedia("(pointer:coarse)").matches;
      renderer.setPixelRatio(Math.min(devicePixelRatio||1,mobile?1.45:1.7));
      renderer.shadowMap.enabled=true;renderer.shadowMap.type=PCFShadowMap;renderer.shadowMap.autoUpdate=false;
      renderer.toneMapping=ACESFilmicToneMapping;renderer.toneMappingExposure=1.06;renderer.outputColorSpace=SRGBColorSpace;
      const result=await fetch(file,{signal:controller.signal});
      if(!result.ok)throw Error("Tệp mô hình không khả dụng");
      const bytes=await result.arrayBuffer();
      modelResult=await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(bytes,assets.href);
      if(dead||controller.signal.aborted){freeTree(modelResult.scene);return;}
      model=modelResult.scene;
      const world=new Scene();scene=world;scene.background=new Color(0xdce3dd);scene.add(model);
      const [a,b,c,d]=tour.bounds, rad=Math.max(c-a,d-b)*.67;
      const modelBounds=new Box3().setFromObject(model);
      skyGround=new Mesh(new PlaneGeometry(rad*14,rad*14),
        new MeshStandardMaterial({color:0x9d9d87,roughness:1}));
      skyGround.rotateX(-Math.PI/2);
      skyGround.position.set((a+c)*.5,modelBounds.min.y-.012,(b+d)*.5);
      skyGround.receiveShadow=true;
      scene.add(skyGround);
      const dir=tour.sunDirection||[-.70,1.28,-.90], focus=new Vector3((c+a)*.5,0,(d+b)*.5);
      hemi=new HemisphereLight(0xf5fbff,0xb8a58d,1.56);scene.add(hemi);
      scene.add(new AmbientLight(0xfff7e4,.40));
      sun=new DirectionalLight(0xffe8d0,2.35);
      sun.position.fromArray(dir).multiplyScalar(rad).add(focus);sun.target.position.copy(focus);
      sun.castShadow=true;sun.shadow.mapSize.set(mobile?1024:2048,mobile?1024:2048);
      Object.assign(sun.shadow.camera,{left:-rad,right:rad,top:rad,bottom:-rad,near:.1,far:rad*4});
      sun.shadow.bias=-.00018;sun.shadow.normalBias=.03;
      scene.add(sun,sun.target);
      const fill=new DirectionalLight(0xfef0df,.21);fill.position.set(8,7,11);scene.add(fill);
      model.traverse(o=>{
        if(o.isLight) {o.castShadow=false; if(!Number.isFinite(o.intensity))o.intensity=0;return;}
        if(!o.isMesh)return;
        const mats=[].concat(o.material||[]);
        const pane=mats.length>0&&mats.every(m=>m.transparent || m.transmission>.12 || m.opacity<.75);
        o.castShadow=!pane;o.receiveShadow=!pane;
      });
      camera=new PerspectiveCamera(56,1,.035,Math.max(75,rad*8));
      renderer.shadowMap.needsUpdate=true;ready=true;wasOpen=true;
      openRequest=undefined;
      commitStation(selected || preferredEntry(tour));
      resize();
      canvas.focus({preventScroll:true});
    } catch(error) {
      if(!dead&&!controller.signal.aborted){console.warn("Tour 3D:",String(error));fallback("Thiết bị hoặc tệp không mở được 3D. Bạn vẫn xem được mặt bằng và ảnh.");}
    } finally {
      if(openRequest===controller)openRequest=undefined;
    }
  }

  bindPress(start,open);
  bindPress(exit,()=>{
    if(!ready)return;
    cancelAnimationFrame(raf);raf=0;moving=false;ready=false;pointer=null;
    phase("closed");showPoster(selected);
    setStatus("Đã thoát chế độ 3D. Bạn vẫn có thể xem mặt bằng.");
    start.focus({preventScroll:true});
    // Keep the model cached locally by the browser but free GPU resources.
    disposeScene();
  });
  canvas.addEventListener("webglcontextlost",event=>{
    event.preventDefault();if(!dead&&(ready||openRequest))fallback("WebGL bị gián đoạn. Đã chuyển về mặt bằng và ảnh.");
  },{signal});
  canvas.addEventListener("pointerdown",e=>{
    if(!ready||moving||pointer||(e.pointerType==="mouse"&&e.button!==0))return;
    pointer={id:e.pointerId,x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId);
  },{signal});
  canvas.addEventListener("pointermove",e=>{
    if(pointer?.id!==e.pointerId||moving||!ready)return;
    yaw-=(e.clientX-pointer.x)*.0055;
    pitch=MathUtils.clamp(pitch+(e.clientY-pointer.y)*.005,-1.10,1.10);
    pointer.x=e.clientX;pointer.y=e.clientY;draw();
  },{signal});
  for(const name of ["pointerup","pointercancel","lostpointercapture"])canvas.addEventListener(name,e=>{if(pointer?.id===e.pointerId)pointer=null;},{signal});
  function steer(delta){if(ready&&!moving){yaw+=delta;draw();}}
  for(const b of root.querySelectorAll("[data-turn]"))bindPress(b,()=>steer(.30*Number(b.dataset.turn)));
  bindPress(el("[data-reset]"),()=>{if(ready&&!moving)applyPose(current);});
  canvas.addEventListener("keydown",e=>{
    if(!ready||moving)return;
    const k=e.key;
    if(!["ArrowLeft","ArrowRight","ArrowUp","ArrowDown","Home","Escape"].includes(k))return;
    e.preventDefault();
    if(k==="Escape"){exit.click();return;}
    if(k==="Home"){applyPose(current);return;}
    if(k==="ArrowLeft")yaw-=.23;if(k==="ArrowRight")yaw+=.23;
    if(k==="ArrowUp")pitch=Math.min(1.10,pitch+.17);if(k==="ArrowDown")pitch=Math.max(-1.10,pitch-.17);draw();
  },{signal});

  (async()=>{
    try {
      const resp=await fetch(new URL("tour.json",assets),{signal:warm.signal});
      if(!resp.ok)throw Error("Thiếu mặt bằng");
      const raw=await resp.json();if(dead)return;
      tour=validateTour(raw);
      if(!data?.title&&tour.title) el("[data-title]").textContent=tour.title;
      if(tour.subtitle) el("[data-subtitle]").textContent=tour.subtitle;
      stationButtons=tour.stations.filter(s=>!s.hidden).map(s=>gotoButton(s,"tour-station"));
      list.replaceChildren(...stationButtons);
      const initial=preferredEntry(tour);
      outlineSelection(initial);phase("closed");start.disabled=false;
      setStatus("");
    } catch(err) {
      if(dead)return;
      console.warn("Mặt bằng 3D:",String(err));phase("unavailable");
      el(".tour-sidebar").hidden=true;setStatus("Mẫu này chưa có dữ liệu tour ở bản chạy hiện tại.");
    }
  })();

  return ()=>{
    dead=true;scopes.abort();warm.abort();openRequest?.abort();cancelAnimationFrame(raf);
    observer.disconnect();themes.disconnect();
    const retired=renderer;disposeScene();if(wasOpen)retired?.forceContextLoss();
  };
}

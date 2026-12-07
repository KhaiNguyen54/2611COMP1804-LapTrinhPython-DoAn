import {ACESFilmicToneMapping, Box3, Color, DirectionalLight, HemisphereLight,
        Mesh, MeshStandardMaterial, OrthographicCamera, PCFShadowMap,
        PlaneGeometry, Scene, SRGBColorSpace, Vector3, WebGLRenderer} from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/addons/libs/meshopt_decoder.module.js';

const SETS = {
    courtyard: [0xa0aab0,0xf0f5ff,0xffead8,2.55,1.65,[-1.14,1.33,.7]],
    victorian: [0x93a397,0xe2ebe3,0xffdfb3,2.92,1.49,[-.85,1.25,1.14]],
    weatherboard: [0xd9bf8e,0xefead9,0xffebc7,2.75,1.66,[-.75,1.79,.93]],
    midcentury: [0xc7a18d,0xf1e4e0,0xffd1a3,3.25,1.40,[-1.50,1.05,1.04]],
    duplex: [0xa3acc1,0xebecfb,0xffe6cd,2.47,1.82,[-1.10,1.52,-.59]],
    walkup: [0xbdccba,0xe8eee2,0xffefc9,2.62,1.73,[-.86,1.47,1.17]],
    loft: [0x6f7177,0xd6dcea,0xffd4a7,3.20,1.33,[-1.15,1.29,1.14]],
    tower: [0x788da1,0xd7e6ef,0xffdfb9,2.83,1.52,[-.97,1.53,.92]],
    "mixed-use": [0xa6bac4,0xe8eef3,0xffe8cd,2.66,1.70,[-.98,1.55,1.03]],
};
export default function({parentElement, data}) {
    const scopes = new AbortController();
    const {signal} = scopes;
    const stage = parentElement.querySelector(".architecture-stage");
    const image = stage.querySelector("img"), canvas = stage.querySelector("canvas");
    const start = parentElement.querySelector("[data-open]");
    const status = parentElement.querySelector(".architecture-status");
    const controls = [...parentElement.querySelectorAll("[data-action]")];
    if (!data || !/^[a-z-]+$/.test(data.model)) return;
    stage.dataset.model=data.model;
    const sampleStyle=SETS[data.model] || SETS.courtyard;
    stage.style.backgroundColor="#"+sampleStyle[0].toString(16).padStart(6,"0");
    const address = new URL("./app/static/architecture/", document.baseURI);
    image.src = new URL(data.model + ".webp", address).href;
    image.alt = "Ảnh render: " + data.name;
    canvas.setAttribute("aria-label", "Mô hình " + data.name + ". Dùng mũi tên để xoay.");
    let renderer, scene, camera, center, radius, frame, loaded;
    let sizeWatcher, disposed = false, pointer = null;
    let frameRequest = 0, renderWidth = 0, renderHeight = 0;
    const initial = {azimuth: -.64, elevation: data.model === "courtyard" ? .30 : .56, zoom: 1};
    let azimuth, elevation, zoom;
    const reset = () => ({azimuth, elevation, zoom} = initial);
    reset();

    function redraw() {
        if (!renderer || !center || disposed) return;
        camera.position.set(
            center.x + 4*radius*Math.sin(azimuth)*Math.cos(elevation),
            center.y + 4*radius*Math.sin(elevation),
            center.z + 4*radius*Math.cos(azimuth)*Math.cos(elevation)
        );
        camera.lookAt(center);
        camera.zoom = zoom; camera.updateProjectionMatrix();
        renderer.render(scene, camera);
    }
    function requestRedraw() {
        if (frameRequest) return;
        frameRequest = requestAnimationFrame(() => {
            frameRequest = 0;
            redraw();
        });
    }
    function resized() {
        if (!renderer || !center) return;
        const width = stage.clientWidth, height = stage.clientHeight;
        if (!width || !height || (width === renderWidth && height === renderHeight)) return;
        renderWidth = width;
        renderHeight = height;
        renderer.setSize(width, height, false);
        const ar = width/height, h = 1.21*Math.max(frame.halfY,frame.halfX/ar);
        Object.assign(camera, {left:-h*ar, right:h*ar, top:h, bottom:-h});
        requestRedraw();
    }
    function act(name) {
        if (!loaded) return;
        if (name === "left") azimuth -= .22;
        if (name === "right") azimuth += .22;
        if (name === "up") elevation = Math.min(1.23,elevation+.13);
        if (name === "down") elevation = Math.max(.08,elevation-.13);
        if (name === "in") zoom = Math.min(2.35,zoom*1.13);
        if (name === "out") zoom = Math.max(.67,zoom/1.13);
        if (name === "home") reset();
        requestRedraw();
    }
    function freeTree(root) {
        if (!root) return;
        const geoms=new Set(), mats=new Set(), textures=new Set();
        root.traverse(o => {
            if (o.geometry) geoms.add(o.geometry);
            for (const m of [].concat(o.material || [])) {
                mats.add(m);
                for (const v of Object.values(m)) if (v?.isTexture) textures.add(v);
            }
        });
        textures.forEach(v=>v.dispose());mats.forEach(v=>v.dispose());geoms.forEach(v=>v.dispose());
    }
    function fallback(message) {
        cancelAnimationFrame(frameRequest);
        frameRequest = 0;
        sizeWatcher?.disconnect();
        canvas.hidden=true; image.hidden=false; start.hidden=true;
        for (const b of controls) b.hidden=true;
        status.textContent=message; stage.dataset.state="fallback";
    }
    start.addEventListener("click",async() => {
        start.disabled=true;status.textContent="Đang tải mô hình…";
        stage.dataset.state="loading";
        try {
            const wanted = new URL(data.model + ".glb", address);
            // The server may serve GLB as an unrecognized static MIME; parse its bytes directly.
            // Keep the last frame available while the idle canvas is scrolled or composited.
            renderer=new WebGLRenderer({canvas,antialias:true,alpha:false,preserveDrawingBuffer:true});
            renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1,1.6));
            renderer.shadowMap.enabled=true;renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;renderer.shadowMap.type=PCFShadowMap;
            renderer.outputColorSpace=SRGBColorSpace;renderer.toneMapping=ACESFilmicToneMapping;
            renderer.toneMappingExposure=1.08;
            const response=await fetch(wanted,{signal});
            if (!response.ok) throw Error("Missing model");
            const bytes=await response.arrayBuffer();
            const result=await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(bytes,address.href);
            if (disposed) { freeTree(result.scene);return; }
            loaded=result;scene=new Scene();scene.background=new Color(sampleStyle[0]);
            scene.add(result.scene);
            const bounds=new Box3().setFromObject(result.scene);
            const dims=bounds.getSize(new Vector3());
            center=bounds.getCenter(new Vector3());
            radius=Math.max(1,dims.length()*.55);
            // Fit the corners of each mesh once. A single tall box overfits the
            // empty corners above tower podiums and leaves small houses too small.
            const view=new Vector3(Math.sin(initial.azimuth)*Math.cos(initial.elevation),
                Math.sin(initial.elevation),Math.cos(initial.azimuth)*Math.cos(initial.elevation));
            const right=new Vector3().crossVectors(new Vector3(0,1,0),view).normalize();
            const up=new Vector3().crossVectors(view,right).normalize();
            let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
            const point=new Vector3();
            result.scene.traverse(o=>{
                if(!o.isMesh)return;
                if(!o.geometry.boundingBox)o.geometry.computeBoundingBox();
                const bb=o.geometry.boundingBox;
                for (const x of [bb.min.x,bb.max.x]) for (const y of [bb.min.y,bb.max.y]) for (const z of [bb.min.z,bb.max.z]) {
                    point.set(x,y,z).applyMatrix4(o.matrixWorld).sub(center);
                    const px=point.dot(right),py=point.dot(up);
                    minX=Math.min(minX,px);maxX=Math.max(maxX,px);
                    minY=Math.min(minY,py);maxY=Math.max(maxY,py);
                }
            });
            frame={halfX:(maxX-minX)/2, halfY:(maxY-minY)/2};
            center.addScaledVector(right,(maxX+minX)/2).addScaledVector(up,(maxY+minY)/2);
            const [,sky,key,power,fill,direction]=sampleStyle;
            scene.add(new HemisphereLight(sky,0xb4a086,fill));
            const sun=new DirectionalLight(key,power);
            sun.position.copy(center).addScaledVector(new Vector3(...direction),radius);
            sun.target.position.copy(center);sun.castShadow=true;sun.shadow.mapSize.set(768,768);
            Object.assign(sun.shadow.camera,{left:-radius,right:radius,top:radius,bottom:-radius,near:.1,far:radius*5});
            sun.shadow.bias=-.0004;sun.shadow.normalBias=.022;
            scene.add(sun,sun.target);
            result.scene.traverse(o=>{
                if(!o.isMesh)return;
                const ms=[].concat(o.material || []);
                const pane=ms.some(m=>m.name==="Neutral glazing");
                if (pane) for (const m of ms) if (m.name==="Neutral glazing") {
                    m.transmission=0;m.transparent=true;m.opacity=.22;m.depthWrite=false;m.needsUpdate=true;
                }
                if (pane) o.renderOrder=3;
                o.castShadow=!pane;o.receiveShadow=!pane;
            });
            const ground=new Mesh(new PlaneGeometry(radius*100,radius*100),new MeshStandardMaterial({color:sampleStyle[0],roughness:1}));
            ground.rotation.x=-Math.PI/2;ground.position.y=bounds.min.y-.018;ground.receiveShadow=true;scene.add(ground);
            camera=new OrthographicCamera(-1,1,1,-1,.05,radius*180);
            canvas.hidden=false;image.hidden=true;
            resized();
            sizeWatcher=new ResizeObserver(resized);sizeWatcher.observe(stage);
            start.hidden=true;for (const b of controls) b.hidden=false;
            status.textContent="Kéo ngang hoặc dùng mũi tên để xoay.";
            stage.dataset.state="ready";
        } catch (err) {
            if (!disposed) fallback("Không mở được WebGL. Bạn vẫn xem được ảnh render.");
        }
    },{signal});
    controls.forEach(b=>b.addEventListener("click",()=>act(b.dataset.action),{signal}));
    canvas.addEventListener("keydown",e=>{
        const map={ArrowLeft:"left",ArrowRight:"right",ArrowUp:"up",ArrowDown:"down",Home:"home","+":"in","-":"out"};
        const cmd=map[e.key];if(cmd){e.preventDefault();act(cmd);}
    },{signal});
    canvas.addEventListener("pointerdown",e=>{
        if(!loaded || pointer)return;
        pointer={id:e.pointerId,x:e.clientX,y:e.clientY};canvas.setPointerCapture(e.pointerId);
    },{signal});
    canvas.addEventListener("pointermove",e=>{
        if(!pointer || e.pointerId!==pointer.id)return;
        azimuth-=(e.clientX-pointer.x)*.008;
        if(e.pointerType!=="touch") elevation=Math.max(.08,Math.min(1.23,elevation+(e.clientY-pointer.y)*.007));
        pointer.x=e.clientX;pointer.y=e.clientY;requestRedraw();
    },{signal});
    for (const type of ["pointerup","pointercancel","lostpointercapture"])canvas.addEventListener(type,()=>pointer=null,{signal});
    canvas.addEventListener("webglcontextlost",e=>{e.preventDefault();fallback("Kết nối WebGL bị gián đoạn. Đã chuyển về ảnh render.");},{signal});
    return ()=>{
        disposed=true;scopes.abort();
        cancelAnimationFrame(frameRequest);
        sizeWatcher?.disconnect();
        freeTree(scene || loaded?.scene);renderer?.dispose();renderer?.forceContextLoss();
    };
}

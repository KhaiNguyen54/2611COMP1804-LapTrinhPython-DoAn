import {ACESFilmicToneMapping, Box3, Color, DirectionalLight, Group, HemisphereLight,
        LoopOnce, Mesh, MeshStandardMaterial, OrthographicCamera, PCFShadowMap,
        PlaneGeometry, Scene, SRGBColorSpace, Vector3, WebGLRenderer, AnimationMixer} from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';

const SETS = {
    courtyard: [0xd7cbb7,0xe6ece2,0xffe4bb,2.84,1.61,[-1.36,1.75,.68]],
    victorian: [0x93a397,0xe2ebe3,0xffdfb3,2.92,1.49,[-.85,1.25,1.14]],
    weatherboard: [0xd9bf8e,0xefead9,0xffebc7,2.75,1.66,[-.75,1.79,.93]],
    midcentury: [0xc7a18d,0xf1e4e0,0xffd1a3,3.25,1.40,[-1.50,1.05,1.04]],
    duplex: [0xa3acc1,0xebecfb,0xffe6cd,2.47,1.82,[-1.10,1.52,-.59]],
    walkup: [0xbdccba,0xe8eee2,0xffefc9,2.62,1.73,[-.86,1.47,1.17]],
    loft: [0x6f7177,0xd6dcea,0xffd4a7,3.20,1.33,[-1.15,1.29,1.14]],
    tower: [0x788da1,0xd7e6ef,0xffdfb9,2.83,1.52,[-.97,1.53,.92]],
    "mixed-use": [0xa6bac4,0xe8eef3,0xffe8cd,2.66,1.70,[-.98,1.55,1.03]],
};
const EFFECTS = {
    sunset:[0xc59e83,0xe5d9d8,0xffc88e,3.42,1.05,[-1.54,.78,.87]],
    dusk:[0x5a6f83,0xacbfdc,0xffd9b0,1.61,1.42,[-.95,1.02,.55]],
};

export default function({parentElement, data}) {
    const scopes = new AbortController(), request = new AbortController();
    const {signal} = scopes;
    const stage = parentElement.querySelector(".architecture-stage");
    const image = stage.querySelector("img"), canvas = stage.querySelector("canvas");
    const start = parentElement.querySelector("[data-open]"), play = parentElement.querySelector("[data-play]");
    const status = parentElement.querySelector(".architecture-status");
    const light=parentElement.querySelector("[data-light]");const lightLabel=light.parentElement;
    const controls = [...parentElement.querySelectorAll("[data-action]")];
    if (!data || !/^[a-z-]+$/.test(data.model)) return;
    stage.dataset.model=data.model;
    if (data.hero) stage.dataset.hero="true";
    const sampleStyle=SETS[data.model] || SETS.courtyard;
    stage.style.backgroundColor="#"+sampleStyle[0].toString(16).padStart(6,"0");
    const address = new URL("./app/static/architecture/", document.baseURI);
    image.src = new URL(data.model + ".webp", address).href;
    image.alt = "Ảnh render: " + data.name;
    canvas.setAttribute("aria-label", "Mô hình " + data.name + ". Dùng mũi tên để xoay.");
    let renderer, scene, camera, center, radius, loaded, mixer, animation, hemi, sun, ground;
    const outline = [];
    const cameraView = new Vector3(), viewRight = new Vector3(), viewUp = new Vector3();
    const anchor = new Vector3(), lightingFocus = new Vector3(), vertical = new Vector3(0,1,0);
    let aspect=1.28, previousPose="", halfFrame=1;
    const glow=new Set();
    let sizeWatcher, raf = 0, disposed = false, pointer = null;
    const initial = {azimuth: -.64, elevation: .56, zoom: 1};
    let azimuth, elevation, zoom;
    const reset = () => ({azimuth, elevation, zoom} = initial);
    reset();

    function redraw() {
        if (!renderer || !center || disposed) return;
        const pose=[azimuth,elevation,aspect].join("/");
        if (pose!==previousPose) {
            cameraView.set(Math.sin(azimuth)*Math.cos(elevation), Math.sin(elevation),
                Math.cos(azimuth)*Math.cos(elevation));
            viewRight.crossVectors(vertical,cameraView).normalize();
            viewUp.crossVectors(cameraView,viewRight).normalize();
            let minX=Infinity,minY=Infinity,maxX=-Infinity,maxY=-Infinity;
            for (const point of outline) {
                const x=point.dot(viewRight), y=point.dot(viewUp);
                minX=Math.min(minX,x);maxX=Math.max(maxX,x);
                minY=Math.min(minY,y);maxY=Math.max(maxY,y);
            }
            // Fit to the current orbit rather than the opening angle. Deliberate zoom
            // remains relative to this fit, and animation frames reuse the bounds.
            halfFrame=1.20*Math.max((maxY-minY)/2,(maxX-minX)/(2*aspect));
            anchor.copy(center).addScaledVector(viewRight,(maxX+minX)/2)
                .addScaledVector(viewUp,(maxY+minY)/2);
            Object.assign(camera,{left:-halfFrame*aspect,right:halfFrame*aspect,top:halfFrame,bottom:-halfFrame});
            previousPose=pose;
        }
        camera.position.set(
            anchor.x + 4*radius*Math.sin(azimuth)*Math.cos(elevation),
            anchor.y + 4*radius*Math.sin(elevation),
            anchor.z + 4*radius*Math.cos(azimuth)*Math.cos(elevation)
        );
        camera.lookAt(anchor);
        camera.zoom = zoom; camera.updateProjectionMatrix();
        renderer.render(scene, camera);
    }
    function lighting(mode) {
        if (!scene || !hemi || !sun || !ground) return;
        const [bg,sky,key,power,fill,direction]=EFFECTS[mode] || sampleStyle;
        scene.background.setHex(bg);ground.material.color.setHex(bg);
        hemi.color.setHex(sky);hemi.intensity=fill;sun.color.setHex(key);sun.intensity=power;
        sun.position.copy(lightingFocus).addScaledVector(new Vector3(...direction),radius);
        for (const m of glow) {
            m.emissive.setHex(mode==="dusk"?0xffbd7f:0x000000);
            m.emissiveIntensity=mode==="dusk"?.58:0;
        }
        stage.dataset.lighting=mode;
        redraw();
    }
    light.addEventListener("change",()=>lighting(light.value),{signal});
    function resized() {
        if (!renderer || !center) return;
        const width = Math.max(2, stage.clientWidth), height = Math.max(2, stage.clientHeight);
        renderer.setSize(width, height, false);
        aspect = width/height;
        redraw();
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
        redraw();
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
        canvas.hidden=true; image.hidden=false; start.hidden=true; play.hidden=true;lightLabel.hidden=true;
        for (const b of controls) b.hidden=true;
        status.textContent=message; stage.dataset.state="fallback";
        cancelAnimationFrame(raf); raf=0;
    }
    start.addEventListener("click",async() => {
        start.disabled=true;status.textContent="Đang tải mô hình…";
        stage.dataset.state="loading";
        try {
            const wanted = new URL(data.model + ".glb", address);
            // The server may serve GLB as an unrecognized static MIME; parse its bytes directly.
            renderer=new WebGLRenderer({canvas,antialias:true,alpha:false});
            renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1,1.6));
            renderer.shadowMap.enabled=true;renderer.shadowMap.type=PCFShadowMap;
            renderer.outputColorSpace=SRGBColorSpace;renderer.toneMapping=ACESFilmicToneMapping;
            renderer.toneMappingExposure=1.08;
            const response=await fetch(wanted,{signal:request.signal});
            if (!response.ok) throw Error("Missing model");
            const bytes=await response.arrayBuffer();
            const result=await new GLTFLoader().parseAsync(bytes,address.href);
            if (disposed) { freeTree(result.scene);return; }
            loaded=result;scene=new Scene();scene.background=new Color(0xd6cdbd);
            const shell=new Group();shell.add(result.scene);scene.add(shell);
            const bounds=new Box3().setFromObject(result.scene);
            center=bounds.getCenter(new Vector3());
            lightingFocus.copy(center);
            radius=Math.max(1,bounds.getSize(new Vector3()).length()*.55);
            // Cache the world-space corners of each mesh; a single scene-wide bounding
            // box leaves too much empty area around narrow towers and asymmetric lots.
            result.scene.traverse(o=>{
                if(!o.isMesh)return;
                if(!o.geometry.boundingBox)o.geometry.computeBoundingBox();
                const bb=o.geometry.boundingBox;
                for (const x of [bb.min.x,bb.max.x]) for (const y of [bb.min.y,bb.max.y]) for (const z of [bb.min.z,bb.max.z]) {
                    outline.push(new Vector3(x,y,z).applyMatrix4(o.matrixWorld).sub(center));
                }
            });
            if (!outline.length) throw Error("Empty model");
            hemi=new HemisphereLight(0xf0f1ff,0xb4a086,1.94);scene.add(hemi);
            sun=new DirectionalLight(0xffe5c7,2.84);
            sun.position.set(center.x-radius,center.y+2.3*radius,center.z+1.5*radius);
            sun.target.position.copy(center);sun.castShadow=true;sun.shadow.mapSize.set(data.hero?1024:768,data.hero?1024:768);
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
                for (const m of ms) if (/^(glass|blue)$/.test(m.name) && m.emissive) glow.add(m);
                if (pane) o.renderOrder=3;
                o.castShadow=!pane;o.receiveShadow=!pane;
            });
            ground=new Mesh(new PlaneGeometry(radius*100,radius*100),new MeshStandardMaterial({color:0xc8beab,roughness:1}));
            ground.rotation.x=-Math.PI/2;ground.position.y=bounds.min.y-.018;ground.receiveShadow=true;scene.add(ground);
            camera=new OrthographicCamera(-1,1,1,-1,.05,radius*180);
            if (result.animations.length) {
                animation=result.animations[0];
                mixer=new AnimationMixer(result.scene);
                mixer.clipAction(animation).play();
                mixer.setTime(0);
                play.hidden=false;
            }
            canvas.hidden=false;image.hidden=true;
            resized();
            sizeWatcher=new ResizeObserver(resized);sizeWatcher.observe(stage);
            start.hidden=true;for (const b of controls) b.hidden=false;
            lightLabel.hidden=false;lighting(light.value);
            status.textContent="Kéo ngang hoặc dùng mũi tên để xoay.";
            stage.dataset.state="ready";
        } catch (err) {
            if (!disposed) fallback("Không mở được WebGL. Bạn vẫn xem được ảnh render.");
        }
    },{signal});
    controls.forEach(b=>b.addEventListener("click",()=>act(b.dataset.action),{signal}));
    play.addEventListener("click",()=>{
        if (!mixer || !animation || disposed) return;
        cancelAnimationFrame(raf);
        const action=mixer.clipAction(animation);
        action.reset();action.setLoop(LoopOnce,1);action.clampWhenFinished=true;action.play();
        let t0=performance.now(), prev=t0;
        stage.dataset.animation="playing";
        function tick(now) {
            if (disposed || stage.dataset.state!=="ready") return;
            mixer.update(Math.max(0,(now-prev)/1000));prev=now;redraw();
            if(now-t0 < (animation.duration+.10)*1000) raf=requestAnimationFrame(tick);
            else { raf=0;stage.dataset.animation="idle"; }
        }
        raf=requestAnimationFrame(tick);
    },{signal});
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
        pointer.x=e.clientX;pointer.y=e.clientY;redraw();
    },{signal});
    for (const type of ["pointerup","pointercancel","lostpointercapture"])canvas.addEventListener(type,()=>pointer=null,{signal});
    canvas.addEventListener("webglcontextlost",e=>{e.preventDefault();fallback("Kết nối WebGL bị gián đoạn. Đã chuyển về ảnh render.");},{signal});
    return ()=>{
        disposed=true;scopes.abort();request.abort();cancelAnimationFrame(raf);
        sizeWatcher?.disconnect();mixer?.stopAllAction();
        freeTree(scene || loaded?.scene);renderer?.dispose();renderer?.forceContextLoss();
    };
}

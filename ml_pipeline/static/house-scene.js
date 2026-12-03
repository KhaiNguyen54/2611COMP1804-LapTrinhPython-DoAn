const VERTEX_SHADER = `
    attribute vec3 position, surface, tint;
    uniform vec3 right, up, forward;
    uniform vec2 center, scale;
    varying vec3 color;

    void main() {
        gl_Position = vec4((dot(position, right) - center.x) * scale.x,
                           (dot(position, up) - center.y) * scale.y,
                           -dot(position, forward) / 10.0, 1.0);
        float sun = max(dot(surface, normalize(vec3(-0.65, 1.0, 0.65))), 0.0);
        color = tint * (0.55 + 0.43 * sun) + vec3(0.075, 0.080, 0.080);
    }
`;

const FRAGMENT_SHADER = `
    precision mediump float;
    varying vec3 color;
    void main() { gl_FragColor = vec4(color, 1.0); }
`;

function buildModel() {
    const vertices = [];
    const colors = new Map();

    function face(points, hex) {
        if (!colors.has(hex)) {
            colors.set(hex, [0, 2, 4].map(index => parseInt(hex.slice(index, index + 2), 16) / 255));
        }
        const [a, b, c] = points;
        const [ux, uy, uz] = b.map((value, index) => value - a[index]);
        const [vx, vy, vz] = c.map((value, index) => value - a[index]);
        const normal = [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
        const length = Math.hypot(...normal);
        const lighting = normal.map(value => value / length);
        const tint = colors.get(hex);
        for (let i = 1; i < points.length - 1; i++) {
            for (const point of [a, points[i], points[i + 1]]) {
                vertices.push(...point, ...lighting, ...tint);
            }
        }
    }

    function box(x, y, z, width, height, depth, color) {
        const r = x + width, t = y + height, f = z + depth;
        const a = [x, y, z], b = [r, y, z], c = [r, t, z], d = [x, t, z];
        const e = [x, y, f], g = [r, y, f], h = [r, t, f], j = [x, t, f];
        face([e, g, h, j], color);
        face([b, a, d, c], color);
        face([d, j, h, c], color);
        face([a, b, g, e], color);
        face([a, e, j, d], color);
        face([g, b, c, h], color);
    }

    function foliage(x, y, z, radius, height, color) {
        const top = [x, y + height, z], bottom = [x, y - height * 0.76, z];
        const ring = Array.from({length: 8}, (_, i) => {
            const angle = i * Math.PI / 4;
            const reach = radius * (i % 2 ? 0.87 : 1);
            return [x + reach * Math.cos(angle), y + (i % 2 ? height * 0.14 : 0), z + reach * Math.sin(angle)];
        });
        ring.forEach((point, index) => {
            const next = ring[(index + 1) % ring.length];
            face([top, next, point], color);
            face([bottom, point, next], color);
        });
    }

    function arch(x, y, z, radius, thickness, color) {
        for (let i = 0; i < 12; i++) {
            const a = i * Math.PI / 12, b = (i + 1) * Math.PI / 12;
            const point = (angle, r) => [x + Math.cos(angle) * r, y + Math.sin(angle) * r, z];
            face([point(a, radius), point(b, radius), point(b, radius - thickness), point(a, radius - thickness)], color);
        }
    }

    const iron = "294237", limestone = "debe87", paving = "62706a";
    box(-2.44, -0.34, -1.65, 4.88, 0.18, 3.43, "48564c");
    box(-2.38, -0.16, -1.60, 4.76, 0.050, 3.33, "ae986d");
    box(-2.32, -0.11, -1.54, 4.64, 0.11, 3.21, paving);
    box(-2.18, 0, -1.42, 4.36, 0.025, 2.61, "606b49");
    for (let i = 0; i < 14; i++) {
        box(-2.25 + i * 0.32, 0.004, 1.29, 0.300, 0.023, 0.31, i % 3 ? "8c9390" : "a1a49b");
    }

    for (const [x, wall, mortar, trim, roof] of [
        [-1.87, "dfbf90", "bf9e75", "efd4a9", "424c4b"], [-0.03, "a95d40", "c28b67", "e3bc83", "3c4748"],
    ]) {
        const r = x + 1.84, z = 0.64;
        box(x, 0.03, -1.14, 1.84, 2.01, 1.78, wall);
        for (let row = 0; row < 19; row++) {
            const y = 0.11 + row * 0.1;
            box(x, y, z, 1.84, 0.008, 0.011, mortar);
            for (let column = 0; column < 8; column++) {
                box(x + 0.09 + column * 0.22 + (row % 2) * 0.09, y, z, 0.009, 0.100, 0.012, mortar);
            }
        }

        const left = x - 0.04, right = r + 0.04;
        const ridge = -0.24, front = 0.77, back = -1.26;
        face([[left, 2.03, front], [right, 2.03, front], [right, 2.61, ridge], [left, 2.61, ridge]], roof);
        face([[right, 2.03, back], [left, 2.03, back], [left, 2.61, ridge], [right, 2.61, ridge]], roof);
        face([[left, 2.02, back], [left, 2.02, front], [left, 2.61, ridge]], wall);
        face([[right, 2.02, front], [right, 2.02, back], [right, 2.61, ridge]], wall);
        box(left, 2.59, ridge - 0.03, right - left, 0.045, 0.06, "8d9183");
        for (let row = 1; row < 12; row++) {
            const offset = row / 12;
            const y = 2.031 + offset * 0.58;
            const seam = row % 2 ? "626d69" : "566360";
            box(left, y, front + offset * (ridge - front), right - left, 0.008, 0.010, seam);
            box(left, y, back + offset * (ridge - back), right - left, 0.008, 0.010, seam);
        }

        box(x + 0.18, 2.31, -0.67, 0.23, 0.54, 0.28, "995c49");
        box(x + 0.14, 2.83, -0.71, 0.31, 0.08, 0.36, trim);
        box(x, 1.88, z, 1.84, 0.18, 0.13, trim);
        box(x - 0.05, 2.03, z, 1.94, 0.06, 0.16, limestone);
        box(x + 0.61, 2.08, z, 0.62, 0.22, 0.09, trim);
        arch(x + 0.92, 2.15, z + 0.095, 0.25, 0.055, limestone);

        for (const s of [0.13, 0.69]) {
            box(x + s, 0.48, z, 0.45, 0.75, 0.065, trim);
            box(x + s + 0.047, 0.54, z + 0.067, 0.36, 0.63, 0.027, iron);
            box(x + s + 0.082, 0.58, z + 0.096, 0.29, 0.56, 0.012, s > 0.5 ? "c49657" : "dab57c");
            box(x + s + 0.21, 0.56, z + 0.103, 0.029, 0.60, 0.023, iron);
            box(x + s + 0.07, 0.85, z + 0.104, 0.31, 0.025, 0.024, iron);
            box(x + s - 0.018, 0.48, z + 0.055, 0.49, 0.06, 0.10, trim);
        }

        box(x + 1.27, 0.07, z, 0.43, 1.23, 0.067, trim);
        box(x + 1.32, 0.10, z + 0.068, 0.33, 1.13, 0.045, iron);
        box(x + 1.39, 0.69, z + 0.111, 0.19, 0.42, 0.017, "bba975");
        box(x + 1.52, 0.47, z + 0.117, 0.06, 0.033, 0.033, "d9ae5c");

        box(x, 0.025, z, 1.84, 0.09, 0.57, "9c9681");
        box(x + 1.20, 0.03, 1.20, 0.58, 0.05, 0.14, paving);
        face([[x, 1.36, 1.21], [r, 1.36, 1.21], [r, 1.58, z], [x, 1.58, z]], "5b6962");
        box(x, 1.30, 1.19, 1.84, 0.1, 0.048, iron);
        for (const s of [0.04, 0.59, 1.16, 1.76]) {
            box(x + s, 0.11, 1.16, 0.045, 1.23, 0.057, iron);
            box(x + s - 0.015, 1.23, 1.15, 0.075, 0.083, 0.071, limestone);
        }
        for (let i = 0; i < 4; i++) {
            arch(x + 0.24 + i * 0.43, 1.17, 1.239, 0.13, 0.018, limestone);
        }
        for (let i = 0; i < 11; i++) {
            const stake = x + 0.032 + i * 0.107;
            box(stake, 0.024, 1.28, 0.017, 0.38 + (i % 2) * 0.026, 0.020, iron);
        }
        box(x + 0.025, 0.30, 1.276, 1.09, 0.025, 0.026, iron);
        for (const s of [0.22, 0.52, 0.89]) {
            foliage(x + s, 0.15, 1.14, 0.11, 0.15, s > 0.5 ? "768352" : "8c9259");
        }
    }

    box(2.03, 0.025, 0.85, 0.08, 1.46, 0.075, "ac8d66");
    foliage(2.06, 1.4, 0.87, 0.24, 0.44, "708b5a");
    foliage(1.99, 1.75, 0.79, 0.27, 0.50, "819465");
    foliage(2.15, 1.91, 0.90, 0.25, 0.43, "9a9e71");
    return new Float32Array(vertices);
}

function createProgram(gl) {
    const program = gl.createProgram();
    for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX_SHADER], [gl.FRAGMENT_SHADER, FRAGMENT_SHADER]]) {
        const shader = gl.createShader(type);
        gl.shaderSource(shader, source);
        gl.compileShader(shader);
        const compiled = gl.getShaderParameter(shader, gl.COMPILE_STATUS);
        if (compiled) gl.attachShader(program, shader);
        gl.deleteShader(shader);
        if (!compiled) {
            gl.deleteProgram(program);
            return null;
        }
    }
    gl.linkProgram(program);
    if (gl.getProgramParameter(program, gl.LINK_STATUS)) return program;
    gl.deleteProgram(program);
    return null;
}

export default function ({parentElement}) {
    const canvas = parentElement.querySelector("canvas");
    const fallback = parentElement.querySelector("img");
    const tip = parentElement.querySelector("p");
    const gl = canvas.getContext("webgl", {alpha: true, antialias: true});
    if (!gl) return;
    const program = createProgram(gl);
    if (!program) return;

    const mesh = buildModel();
    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, mesh, gl.STATIC_DRAW);
    gl.useProgram(program);
    ["position", "surface", "tint"].forEach((attribute, i) => {
        const location = gl.getAttribLocation(program, attribute);
        gl.vertexAttribPointer(location, 3, gl.FLOAT, false, 36, i * 12);
        gl.enableVertexAttribArray(location);
    });
    const [right, up, forward, center, scale] = ["right", "up", "forward", "center", "scale"]
        .map(name => gl.getUniformLocation(program, name));
    gl.enable(gl.DEPTH_TEST);
    gl.clearColor(0, 0, 0, 0);

    const startingYaw = -0.45, startingPitch = 0.34;
    let yaw = startingYaw, pitch = startingPitch, drag, frame;
    const events = new AbortController();

    function rotate(dx, dy) {
        yaw -= dx;
        pitch = Math.max(0.12, Math.min(0.85, pitch + dy));
        schedule();
    }

    function draw() {
        frame = undefined;
        const {width, height} = canvas.getBoundingClientRect();
        if (!width || !height || gl.isContextLost()) return;
        const density = Math.min(window.devicePixelRatio || 1, 3);
        const pixelWidth = Math.round(width * density), pixelHeight = Math.round(height * density);
        if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
            canvas.width = pixelWidth;
            canvas.height = pixelHeight;
        }
        gl.viewport(0, 0, pixelWidth, pixelHeight);
        const sy = Math.sin(yaw), cy = Math.cos(yaw), sp = Math.sin(pitch), cp = Math.cos(pitch);
        const upX = -sy * sp, upZ = -cy * sp;
        let left = Infinity, bottom = Infinity, rightEdge = -Infinity, top = -Infinity;

        // Fit the projected silhouette so the base and roof stay visible at every angle.
        for (let i = 0; i < mesh.length; i += 9) {
            const x = mesh[i] * cy - mesh[i + 2] * sy;
            const y = mesh[i] * upX + mesh[i + 1] * cp + mesh[i + 2] * upZ;
            left = Math.min(left, x);
            rightEdge = Math.max(rightEdge, x);
            bottom = Math.min(bottom, y);
            top = Math.max(top, y);
        }
        const factor = Math.min(width / (rightEdge - left), height / (top - bottom)) * 1.85;
        gl.uniform3f(right, cy, 0, -sy);
        gl.uniform3f(up, upX, cp, upZ);
        gl.uniform3f(forward, sy * cp, sp, cy * cp);
        gl.uniform2f(center, (left + rightEdge) / 2, (bottom + top) / 2);
        gl.uniform2f(scale, factor / width, factor / height);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.drawArrays(gl.TRIANGLES, 0, mesh.length / 9);
    }

    function schedule() {
        if (frame === undefined) frame = requestAnimationFrame(draw);
    }

    const on = (name, handler) => canvas.addEventListener(name, handler, {signal: events.signal});
    on("pointerdown", event => {
        if (!event.isPrimary || event.button !== 0) return;
        drag = event;
        canvas.setPointerCapture(event.pointerId);
    });
    on("pointermove", event => {
        if (drag?.pointerId !== event.pointerId) return;
        rotate((event.clientX - drag.clientX) * 0.009, (drag.clientY - event.clientY) * 0.008);
        drag = event;
    });
    on("lostpointercapture", () => { drag = undefined; });
    on("keydown", event => {
        const directions = {ArrowLeft: [-0.14, 0], ArrowRight: [0.14, 0], ArrowUp: [0, 0.09], ArrowDown: [0, -0.09]};
        if (Object.hasOwn(directions, event.key)) {
            rotate(...directions[event.key]);
        } else if (event.key === "Home") {
            yaw = startingYaw;
            pitch = startingPitch;
            schedule();
        } else {
            return;
        }
        event.preventDefault();
    });
    on("webglcontextlost", () => {
        fallback.hidden = false;
        canvas.hidden = true;
        tip.hidden = true;
    });

    canvas.hidden = false;
    tip.hidden = false;
    fallback.hidden = true;
    const resize = new ResizeObserver(schedule);
    resize.observe(canvas);
    schedule();
    return () => {
        resize.disconnect();
        events.abort();
        if (frame !== undefined) cancelAnimationFrame(frame);
        gl.deleteBuffer(buffer);
        gl.deleteProgram(program);
    };
}

// Light, drawn in characters whose shape follows it. One <canvas data-art="vessel"> is one drawing (src/components/Drawing.astro).
// Three steps on the graphics card: 1 the light, 18 points for each character; 2 the character that fits those points best; 3 the characters, in colour.
// The way the characters are chosen comes from alexharri.com/blog/ascii-rendering (reimplemented).
import { common, drawings, type DrawingName } from './drawings';

const CELL = [4, 8] as const;
const SUB = [3, 6] as const;
const GLYPHS = " .',:;-=+*/\\|_~^<>()[]{}!irtcxvzo%#8@&0";
const PACE = 0.45; // slow: it should be felt more than seen
const HEAD = '#version 300 es\nprecision highp float;precision highp int;\n';
const VERTEX = HEAD + 'void main(){gl_Position=vec4(vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.),0,1);}';
const light = (art: string) => HEAD + common + art +
  `void main(){vec2 p=(gl_FragCoord.xy-.5*R)*vec2(${(CELL[0] / SUB[0]).toFixed(5)},${(CELL[1] / SUB[1]).toFixed(5)})/U+O;vec2 v=art(p);float l=1.-exp(-clamp(v.x,0.,3.)*1.35);body=1.-exp(-clamp(body,0.,3.));o=vec4(l,v.y,body,max(l,body)*v.y);}`;

const PICK = HEAD +
  `uniform sampler2D L;uniform vec4 G[${GLYPHS.length * 5}];out vec4 o;const int N=${GLYPHS.length};` +
  `void main(){ivec2 c=ivec2(gl_FragCoord.xy)*ivec2(${SUB});vec4 v[5];float m=0.,q=0.;for(int k=0;k<18;k++){vec2 s=texelFetch(L,c+ivec2(k%3,k/3),0).xy;v[k/4][k%4]=s.x;m=max(m,s.x);q+=s.y;}v[4].zw=vec2(0);` +
  'if(m<.045){o=vec4(0);return;}float z=pow(min(m*1.15,1.),.8),best=1e9;int at=0;for(int k=0;k<5;k++)v[k]=pow(v[k]/m,vec4(1.7))*z;' +
  'for(int g=0;g<N;g++){int b=g*5;vec4 e=v[0]-G[b];float d=dot(e,e);if(d>=best)continue;e=v[1]-G[b+1];d+=dot(e,e);if(d>=best)continue;e=v[2]-G[b+2];d+=dot(e,e);if(d>=best)continue;e=v[3]-G[b+3];d+=dot(e,e);if(d>=best)continue;e=v[4]-G[b+4];d+=dot(e,e);if(d<best){best=d;at=g;}}' +
  'o=vec4(float(at)/255.,min(.2+1.25*m,1.),q/18.,1);}';

// tone: on its way from cold to hot the metal takes the middle colours of the heat, never grey.
// lv: a character is as bright as the light around it, so far lines sink into the dark.
const DRAW = HEAD +
  `uniform sampler2D P,A,L,M,W;uniform vec2 R;uniform float D,Q,K,J,B;uniform vec3 C;out vec4 o;const float N=${GLYPHS.length}.;` +
  'vec3 tone(float light,float heat){float x=clamp(light,0.,1.)*.984+.008;float t=smoothstep(J-.10,J+.30,heat);return mix(texture(M,vec2(x,.5)).rgb,texture(W,vec2(x*mix(.66,1.,t),.5)).rgb,smoothstep(0.,.45,t));}' +
  'float grain(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453)-.5;}' +
  `void main(){vec2 px=gl_FragCoord.xy/D,cell=vec2(${CELL}),id=floor(px/cell),f=fract(px/cell),uv=gl_FragCoord.xy/R;vec4 c=texelFetch(P,ivec2(id),0);` +
  'vec4 s=textureLod(L,uv,.6),near=textureLod(L,uv,3.2),mid=textureLod(L,uv,4.8),far=textureLod(L,uv,6.4);' +
  'vec4 b=near*.30+mid*.38+far*.42;float bh=b.w/max(max(b.x,b.z),.02),bl=max(b.x,b.z);' +
  'float lay=max(s.z*.74,s.x*.42)*Q;vec3 g=C;if(lay>0.)g+=tone(lay*.74,s.y)*smoothstep(0.,.55,lay)*K*1.75;' +
  'g=1.-(1.-g)*(1.-tone(.16+.62*bl*Q,bh)*smoothstep(.015,.75,bl)*K*1.7);' +
  'if(c.y>=.001){float ink=texture(A,vec2((floor(c.x*255.+.5)+f.x)/N,1.-f.y)).r;float lv=pow(clamp((c.y-.2)/.8,0.,1.),1.35)*(.46+.54*clamp(max(near.x,near.z)*1.5,0.,1.));float a=ink*B*smoothstep(.0,.60,lv);if(a>0.){vec3 k=tone(.16+.62*lv+.22*c.z*lv*lv,c.z);g=mix(g,max(k,g),a);}}' +
  'o=vec4(g+grain(gl_FragCoord.xy)*.014,1);}';

/** The characters as a picture, and how much ink each has in its 18 parts. */
function letters(scale: number) {
  const w = CELL[0] * scale;
  const h = CELL[1] * scale;
  const sheet = Object.assign(document.createElement('canvas'), { width: w * GLYPHS.length, height: h });
  const parts = new Float32Array(GLYPHS.length * 20); // rows count from below, like the graphics card
  const g = sheet.getContext('2d', { willReadFrequently: true });
  if (!g) return { sheet, parts };
  g.fillStyle = '#fff';
  g.font = `600 ${h * 0.96}px "Geist Mono"`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  [...GLYPHS].forEach((glyph, k) => {
    g.save();
    g.beginPath();
    g.rect(k * w, 0, w, h);
    g.clip();
    g.fillText(glyph, (k + 0.5) * w, h * 0.54);
    g.restore();
  });
  const { data } = g.getImageData(0, 0, sheet.width, h);
  for (let k = 0; k < GLYPHS.length; k++) for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const part = k * 20 + Math.floor((h - 1 - y) / h * SUB[1]) * SUB[0] + Math.floor(x / w * SUB[0]);
    parts[part] = (parts[part] ?? 0) + (data[(y * sheet.width + k * w + x) * 4 + 3] ?? 0) / 255 / (w * h / 18);
  }
  const top = [...parts].sort((a, b) => b - a)[Math.floor(GLYPHS.length * 18 * 0.01)] || 1;
  return { sheet, parts: parts.map((v) => v / top) };
}

const query = new URLSearchParams(location.search).get('still');
const still = query !== null || matchMedia('(prefers-reduced-motion: reduce)').matches;
const moment = Number(query) || 20; // the second a drawing starts from, and the one of its still. ?still stays there, ?still=35 at second 35

interface Program {
  use(): void;
  at(name: string): WebGLUniformLocation | null;
  /** False while the graphics card is still preparing it. */
  ready(): boolean;
}

/** One hidden canvas does all the work and each drawing on the page gets a copy: so the card prepares every formula once, and only when it is needed. */
function studio(main: HTMLCanvasElement, gl: WebGL2RenderingContext) {
  const D = Math.min(2, Math.ceil(devicePixelRatio || 1));
  const parallel = gl.getExtension('KHR_parallel_shader_compile');
  const programs = new Map<string, Program>();
  const ramps = new Map<string, WebGLTexture>();
  let glyphs: { parts: Float32Array; sheet: WebGLTexture } | undefined;
  let pickBound = false;
  let drawBound = false;

  function program(key: string, fragment: () => string): Program {
    const known = programs.get(key);
    if (known) return known;
    const p = gl.createProgram();
    const shaders = ([[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, fragment()]] as const).map(([type, text]) => {
      const shader = gl.createShader(type);
      if (!shader) throw new Error('No shader: the graphics card was lost');
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      gl.attachShader(p, shader);
      return shader;
    });
    gl.linkProgram(p);
    const places = new Map<string, WebGLUniformLocation | null>();
    let state: 'waiting' | 'good' | 'bad' = 'waiting';
    const made: Program = {
      use: () => gl.useProgram(p),
      at(name) {
        if (!places.has(name)) places.set(name, gl.getUniformLocation(p, name));
        return places.get(name) ?? null;
      },
      ready() {
        if (state !== 'waiting') return state === 'good';
        if (parallel && !gl.getProgramParameter(p, parallel.COMPLETION_STATUS_KHR)) return false; // asking for more now would stop the page
        state = gl.getProgramParameter(p, gl.LINK_STATUS) ? 'good' : 'bad';
        if (state === 'bad') console.error(key, shaders.map((shader) => gl.getShaderInfoLog(shader)).join(''));
        for (const shader of shaders) gl.deleteShader(shader);
        return state === 'good';
      },
    };
    programs.set(key, made);
    return made;
  }

  function texture(min: number): WebGLTexture {
    const t = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, min);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, min === gl.NEAREST ? gl.NEAREST : gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  }

  function alphabet() {
    if (glyphs) return glyphs;
    const abc = letters(D * 2);
    const sheet = texture(gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, abc.sheet);
    glyphs = { parts: abc.parts, sheet };
    return glyphs;
  }

  /** A list of colours, from cold to hot, as a strip. */
  function ramp(stops: string): WebGLTexture {
    const known = ramps.get(stops);
    if (known) return known;
    const strip = Object.assign(document.createElement('canvas'), { width: 128, height: 1 });
    const g = strip.getContext('2d');
    if (g) {
      const along = g.createLinearGradient(0, 0, 128, 0);
      const list = stops.split(/\s+/);
      list.forEach((colour, k) => along.addColorStop(k / (list.length - 1), colour));
      g.fillStyle = along;
      g.fillRect(0, 0, 128, 1);
    }
    const t = texture(gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, strip);
    ramps.set(stops, t);
    return t;
  }

  const bind = (unit: number, t: WebGLTexture) => {
    gl.activeTexture(gl.TEXTURE0 + unit);
    gl.bindTexture(gl.TEXTURE_2D, t);
  };
  const target = (min: number, w: number, h: number) => {
    const t = texture(min);
    const f = gl.createFramebuffer();
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    return { t, f, drop: () => { gl.deleteTexture(t); gl.deleteFramebuffer(f); } };
  };

  return function draw(canvas: HTMLCanvasElement) {
    const page = canvas.getContext('2d');
    const name = canvas.dataset['art'] as DrawingName;
    if (!page || !(name in drawings)) return console.error(`No drawing "${name}"`);
    const more = 'full' in canvas.dataset ? 1.55 : 1;
    const [ox = 0, oy = 0] = (canvas.dataset['at'] ?? '0,0').split(',').map(Number);
    const style = getComputedStyle(canvas);
    const hotFrom = parseFloat(style.getPropertyValue('--hot-from'));
    const lightLevel = parseFloat(style.getPropertyValue('--light'));
    const glow = parseFloat(style.getPropertyValue('--glow'));
    const metalStops = style.getPropertyValue('--metal').trim();
    const heatStops = style.getPropertyValue('--heat').trim();
    const ground = (() => { // the browser turns any colour into three numbers
      const g = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d');
      if (!g) return [0, 0, 0];
      g.fillStyle = style.getPropertyValue('--ground').trim();
      g.fillRect(0, 0, 1, 1);
      return [...g.getImageData(0, 0, 1, 1).data].slice(0, 3).map((v) => v / 255);
    })();
    let W = 0;
    let H = 0;
    let across = 1; // one unit of the formula, in pixels
    let up = 1;
    let nx = 0;
    let ny = 0;
    let sized = false;
    let ready = false;
    let lit: ReturnType<typeof target> | undefined;
    let chosen: ReturnType<typeof target> | undefined;
    let one: Program | undefined;
    let two: Program | undefined;
    let three: Program | undefined;
    let metal: WebGLTexture | undefined;
    let heat: WebGLTexture | undefined;
    let uR1: WebGLUniformLocation | null = null;
    let uU1: WebGLUniformLocation | null = null;
    let uT1: WebGLUniformLocation | null = null;
    let uO1: WebGLUniformLocation | null = null;
    let uJ: WebGLUniformLocation | null = null;
    let uB: WebGLUniformLocation | null = null;
    let uK: WebGLUniformLocation | null = null;
    let uR3: WebGLUniformLocation | null = null;
    let uQ: WebGLUniformLocation | null = null;
    let uC: WebGLUniformLocation | null = null;
    let locsReady = false;

    function fit() {
      if (sized) return true;
      const w = canvas.clientWidth;
      const h = canvas.clientHeight;
      if (!w || !h) return false;
      sized = true;
      if (w === W && h === H) return true;
      W = w;
      H = h;
      const { unit = '', span = '' } = canvas.dataset;
      up = unit.endsWith('w') ? parseFloat(unit) * W : unit.endsWith('h') ? parseFloat(unit) * H : Number(unit) || H;
      across = Number(span) ? Math.min(up, W / Number(span)) : up;
      canvas.width = W * D;
      canvas.height = H * D;
      nx = Math.ceil(W / CELL[0]);
      ny = Math.ceil(H / CELL[1]);
      main.width = Math.max(main.width, canvas.width);
      main.height = Math.max(main.height, canvas.height);
      lit?.drop();
      chosen?.drop();
      lit = target(gl.LINEAR_MIPMAP_LINEAR, nx * SUB[0], ny * SUB[1]);
      chosen = target(gl.NEAREST, nx, ny);
      return true;
    }

    /** False while something is not ready. */
    function frame(seconds: number) {
      one ??= program(`light ${name}`, () => light(drawings[name]));
      two ??= program('pick', () => PICK);
      three ??= program('put', () => DRAW);
      if (!one.ready() || !two.ready() || !three.ready() || !fit() || !lit || !chosen) return false;
      const { parts, sheet } = alphabet();
      if (!locsReady) {
        uR1 = one.at('R');
        uU1 = one.at('U');
        uT1 = one.at('T');
        uO1 = one.at('O');
        uJ = three.at('J');
        uB = three.at('B');
        uK = three.at('K');
        uR3 = three.at('R');
        uQ = three.at('Q');
        uC = three.at('C');
        metal = ramp(metalStops);
        heat = ramp(heatStops);
        if (!pickBound) {
          two.use();
          gl.uniform1i(two.at('L'), 0);
          gl.uniform4fv(two.at('G'), parts);
          pickBound = true;
        }
        if (!drawBound) {
          three.use();
          gl.uniform1i(three.at('P'), 0);
          gl.uniform1i(three.at('A'), 1);
          gl.uniform1i(three.at('L'), 2);
          gl.uniform1i(three.at('M'), 3);
          gl.uniform1i(three.at('W'), 4);
          gl.uniform1f(three.at('D'), D);
          drawBound = true;
        }
        locsReady = true;
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER, lit.f);
      gl.viewport(0, 0, nx * SUB[0], ny * SUB[1]);
      one.use();
      gl.uniform2f(uR1, nx * SUB[0], ny * SUB[1]);
      gl.uniform2f(uU1, across, up);
      gl.uniform1f(uT1, seconds);
      gl.uniform2f(uO1, ox, oy);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.bindFramebuffer(gl.FRAMEBUFFER, chosen.f);
      gl.viewport(0, 0, nx, ny);
      two.use();
      bind(0, lit.t);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, canvas.width, canvas.height);
      three.use();
      bind(0, chosen.t);
      bind(1, sheet);
      bind(2, lit.t);
      bind(3, metal!);
      bind(4, heat!);
      gl.uniform1f(uJ, hotFrom);
      gl.uniform1f(uB, lightLevel);
      gl.uniform1f(uK, glow);
      gl.uniform2f(uR3, canvas.width, canvas.height);
      gl.uniform1f(uQ, more);
      gl.uniform3fv(uC, ground);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      page?.drawImage(main, 0, main.height - canvas.height, canvas.width, canvas.height, 0, 0, canvas.width, canvas.height);
      if (!ready) {
        canvas.dataset['ready'] = '';
        ready = true;
      }
      return true;
    }

    let seen = false;
    let last = 0;
    let next = 0;
    let begun = 0;
    const loop = (now: number) => { // about 30 pictures a second, and none out of view
      if (!seen || gl.isContextLost()) return;
      if (now - last > 32) {
        last = now;
        begun ||= now; // it starts to move from the second of its still
        if (frame(moment + (still ? 0 : (now - begun) / 1000 * PACE))) {
          if (still) return;
        } else begun = 0;
      }
      next = requestAnimationFrame(loop);
    };
    const start = () => { last = 0; cancelAnimationFrame(next); next = requestAnimationFrame(loop); };
    new IntersectionObserver((entries) => {
      const was = seen;
      seen = entries.at(-1)?.isIntersecting ?? false;
      if (seen && !was) start();
    }, { rootMargin: '300px' }).observe(canvas);
    new ResizeObserver(() => {
      sized = false;
      if (still && seen) start();
    }).observe(canvas);
    main.addEventListener('webglcontextlost', () => { ready = false; });
    return () => ready || frame(moment);
  };
}

/** Starts every drawing of the page. Without WebGL 2, or when the graphics card gives up, each still stays. */
export async function drawAll() {
  // first the page with its first screen, then the first still; the other stills and the first living drawing can then start together
  if (document.readyState !== 'complete') await new Promise((go) => addEventListener('load', go, { once: true }));
  const [top, ...others] = document.querySelectorAll<HTMLImageElement>('.still img');
  const show = (still: HTMLImageElement) => {
    still.loading = 'eager';
    return still.decode().catch(() => {}); // one that does not come leaves its blur
  };
  const font = document.fonts.load('600 18px "Geist Mono"').catch(() => {}); // without it the characters come from another font
  if (top) await show(top);
  others.forEach(show);
  await font;
  const main = document.createElement('canvas');
  const gl = main.getContext('webgl2', { antialias: false, depth: false, stencil: false });
  if (!gl) return;
  const all = [...document.querySelectorAll<HTMLCanvasElement>('canvas[data-art]')];
  main.addEventListener('webglcontextlost', () => all.forEach((canvas) => delete canvas.dataset['ready']));
  // all of them are prepared now, one after the other from the top, so that each is there before the visitor
  const pause = () => new Promise((go) => setTimeout(go, 16));
  for (const first of all.map(studio(main, gl))) {
    for (let tries = 0; first && !first() && tries < 600 && !gl.isContextLost(); tries++) await pause();
    await pause();
  }
}

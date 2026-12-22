import{n as e,t}from"./hero-mark.XHV78zHr.js";var n=1800,r=[.012,.008],i=[.004,.003],a=`#version 300 es
in vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }
`,o=`#version 300 es
precision highp float;
uniform sampler2D uPhoto;
uniform vec2 uRes;
uniform vec2 uImgSize;
uniform float uFocusX;
uniform float uFitHeight;
uniform float uMinWidth;
uniform float uTop;
uniform vec2 uShift;
uniform float uDpr;
uniform float uCell;
uniform float uCellFine;
uniform float uIntro;
uniform float uPaper;
uniform vec3 uBg;
uniform vec3 uInk;
uniform vec2 uMark;
uniform float uMarkScale;
out vec4 outColor;
${t}
const vec3 CREAM = vec3(0.937, 0.914, 0.863);

float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * 0.1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}

// On ink, whiteness rather than luminance: snow prints, blue sky drops out.
float keyAt(vec2 uv, float lod) {
  vec3 c = textureLod(uPhoto, uv, lod).rgb;
  float hi = max(c.r, max(c.g, c.b));
  float lo = min(c.r, min(c.g, c.b));
  float L = dot(c, vec3(0.299, 0.587, 0.114));
  return mix(L - (hi - lo) * 1.2, L, uPaper);
}

// The photo's UV (y up) at a point of the band (0–1).
vec2 photoUv(vec2 band) {
  float s = max(uRes.y * uFitHeight / uImgSize.y, uRes.x * uMinWidth / uImgSize.x);
  vec2 shown = uRes / (uImgSize * s);
  // Keep the photo's sides out of view, with a margin for the drift.
  float lo = 0.5 * shown.x + 0.012;
  float fx = clamp(uFocusX, lo, max(lo, 1.0 - lo));
  return vec2(fx + (band.x - 0.5) * shown.x, 1.0 - (1.0 - uTop - band.y) * shown.y) - uShift * shown;
}

void main() {
  vec2 frag = gl_FragCoord.xy;
  vec2 band = frag / uRes;

  // The glass, in mark coordinates (y down).
  vec2 p = vec2(frag.x - uMark.x, uMark.y - frag.y) / uMarkScale + CENTER;
  float inside = 1.0 - smoothstep(-1.0, 1.0, sdMark(p) * uMarkScale);

  vec2 uv = photoUv(band);
  float scale = max(uRes.y * uFitHeight / uImgSize.y, uRes.x * uMinWidth / uImgSize.x);
  float lod = max(0.0, log2(1.0 / scale));
  float sharp = keyAt(clamp(uv, 0.0, 1.0), lod);
  float soft = keyAt(clamp(uv, 0.0, 1.0), lod + 3.5);
  float k = sharp + (sharp - soft) * 0.6;
  // Above the photo, continue its sky: the top row, blurred sideways.
  float sky = 0.0;
  for (int i = -4; i <= 4; i++) {
    sky += keyAt(vec2(clamp(uv.x + float(i) * 0.03, 0.0, 1.0), 0.99), lod + 4.0);
  }
  sky /= 9.0;
  k = mix(k, sky, smoothstep(0.96, 1.02, uv.y));
  // Frosted behind the glass: softer, and a touch displaced.
  vec2 fuv = photoUv(band + vec2(0.006, -0.004));
  float frosted = mix(keyAt(clamp(fuv, 0.0, 1.0), lod + 3.0), sky, smoothstep(0.96, 1.02, fuv.y));
  k = mix(k, frosted, inside);

  float edge = step(0.0, uv.y);
  // Thin the print over the bottom of the band, ahead of its CSS fade.
  float fog = mix(0.4, 1.0, smoothstep(0.0, 0.38, band.y));

  // 45° screen, finer behind the glass.
  float cell = mix(uCell, uCellFine, inside);
  vec2 r = mat2(0.7071, -0.7071, 0.7071, 0.7071) * frag / cell * 6.2832;
  float screen = 0.5 + 0.25 * (cos(r.x) + cos(r.y));
  float fw = fwidth(screen) * 0.75;

  vec3 col;
  if (uPaper < 0.5) {
    // Ink ground: light prints as cream dots; the glass a step brighter.
    float v = smoothstep(0.3, 1.0, k) * fog * edge;
    float tone = mix(v * 0.5, v * 0.62 + 0.2, inside) * uIntro;
    tone += (hash(floor(frag / uDpr)) - 0.5) * 0.06 * smoothstep(0.02, 0.2, tone);
    // Ungated, so even dark areas keep a fine pinpoint screen.
    float on = smoothstep(1.0 - tone - fw, 1.0 - tone + fw, screen);
    col = mix(uBg, CREAM * mix(0.55, 1.0, tone), on);
  } else {
    // Paper ground: shadow prints as ink.
    float ink = (1.0 - smoothstep(0.5, 0.98, k)) * mix(0.42, 0.22, inside) * fog * edge * uIntro;
    float on = smoothstep(1.0 - ink - fw, 1.0 - ink + fw, screen) * smoothstep(0.0, 0.03, ink);
    col = mix(uBg, uInk, on);
  }
  outColor = vec4(col, 1.0);
}
`,s=[`uPhoto`,`uRes`,`uImgSize`,`uFocusX`,`uFitHeight`,`uMinWidth`,`uTop`,`uShift`,`uDpr`,`uCell`,`uCellFine`,`uIntro`,`uPaper`,`uBg`,`uInk`,`uMark`,`uMarkScale`];function c(e){let t=(t,n)=>{let r=e.createShader(t);return e.shaderSource(r,n),e.compileShader(r),r},n=e.createProgram(),r=t(e.VERTEX_SHADER,a),i=t(e.FRAGMENT_SHADER,o);if(e.attachShader(n,r),e.attachShader(n,i),e.bindAttribLocation(n,0,`aPos`),e.linkProgram(n),!e.getProgramParameter(n,e.LINK_STATUS))throw Error(e.getShaderInfoLog(i)||e.getProgramInfoLog(n)||`hero photo: link failed`);return e.deleteShader(r),e.deleteShader(i),e.useProgram(n),e.bindBuffer(e.ARRAY_BUFFER,e.createBuffer()),e.bufferData(e.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),e.STATIC_DRAW),e.enableVertexAttribArray(0),e.vertexAttribPointer(0,2,e.FLOAT,!1,0,0),Object.fromEntries(s.map(t=>[t,e.getUniformLocation(n,t)]))}function l(e,t){let n=document.createElement(`canvas`).getContext(`2d`);n.fillStyle=t,n.fillStyle=e||t,n.fillRect(0,0,1,1);let[r,i,a]=n.getImageData(0,0,1,1).data;return[r/255,i/255,a/255]}function u(t,a,o,s){let u=t.getContext(`webgl2`,{alpha:!1,antialias:!1,powerPreference:`low-power`});if(!u)return!1;let d;try{d=c(u)}catch(e){return console.error(e),!1}let f=matchMedia(`(prefers-reduced-motion: reduce)`).matches,p=document.documentElement,m=!1,h=0;u.uniform1i(d.uPhoto,0),u.uniform2f(d.uImgSize,1,1),u.uniform1f(d.uFocusX,o.focusX),u.uniform1f(d.uFitHeight,o.fitHeight),u.uniform1f(d.uMinWidth,o.minWidth),u.uniform1f(d.uTop,o.top);function g(){let n=e(t);n.w&&n.h&&(t.width=n.W,t.height=n.H,u.viewport(0,0,n.W,n.H),u.uniform2f(d.uRes,n.W,n.H),u.uniform1f(d.uDpr,n.dpr),u.uniform1f(d.uCell,n.cell),u.uniform1f(d.uCellFine,n.cellFine),u.uniform2f(d.uMark,n.mark[0],n.mark[1]),u.uniform1f(d.uMarkScale,n.scale))}function _(){let e=p.dataset.theme===`light`,t=getComputedStyle(p);u.uniform1f(d.uPaper,+!!e),u.uniform3f(d.uBg,...l(t.getPropertyValue(`--bg`).trim(),e?`#f6f5f2`:`#141213`)),u.uniform3f(d.uInk,...l(t.getPropertyValue(`--fg`).trim(),`#231f20`))}let v=[0,0],y=[0,0];function b(){u.uniform1f(d.uIntro,m?h:0),u.uniform2f(d.uShift,v[0],v[1]),u.drawArrays(u.TRIANGLES,0,3)}let x=[0,0],S=!1;f||(addEventListener(`pointermove`,e=>{let n=t.getBoundingClientRect(),r=(e.clientX-n.left)/n.width,i=(e.clientY-n.top)/n.height;S=r>=0&&r<=1&&i>=0&&i<=1,x[0]=r-.5,x[1]=i-.5},{passive:!0}),document.documentElement.addEventListener(`pointerleave`,()=>S=!1));let C=0,w=0,T=0,E=-1;function D(e){C=requestAnimationFrame(D);let t=w?Math.min((e-w)/1e3,1/20):0;w=e,T+=t,m&&(E<0&&(E=e),h=1-(1-Math.min((e-E)/n,1))**3),y[0]=Math.sin(T*.07)*i[0]+(S?x[0]*r[0]:0),y[1]=Math.sin(T*.05+1.3)*i[1]-(S?x[1]*r[1]:0);let a=1-Math.exp(-t*2);v[0]+=(y[0]-v[0])*a,v[1]+=(y[1]-v[1])*a,b()}let O=()=>{C||=(w=0,requestAnimationFrame(D))},k=()=>{cancelAnimationFrame(C),C=0},A=new Image;return A.decoding=`async`,A.src=a,A.decode().then(()=>{let e=u.createTexture();u.activeTexture(u.TEXTURE0),u.bindTexture(u.TEXTURE_2D,e),u.pixelStorei(u.UNPACK_FLIP_Y_WEBGL,!0),u.texImage2D(u.TEXTURE_2D,0,u.RGB,u.RGB,u.UNSIGNED_BYTE,A),u.generateMipmap(u.TEXTURE_2D),u.texParameteri(u.TEXTURE_2D,u.TEXTURE_MIN_FILTER,u.LINEAR_MIPMAP_LINEAR),u.texParameteri(u.TEXTURE_2D,u.TEXTURE_MAG_FILTER,u.LINEAR),u.texParameteri(u.TEXTURE_2D,u.TEXTURE_WRAP_S,u.CLAMP_TO_EDGE),u.texParameteri(u.TEXTURE_2D,u.TEXTURE_WRAP_T,u.CLAMP_TO_EDGE),u.uniform2f(d.uImgSize,A.naturalWidth,A.naturalHeight),m=!0,f&&(h=1),b()},e=>console.error(`hero photo: failed to load`,e)),new ResizeObserver(()=>{g(),b()}).observe(t),new MutationObserver(()=>{_(),b()}).observe(p,{attributes:!0,attributeFilter:[`data-theme`]}),f||new IntersectionObserver(([e])=>e.isIntersecting?O():k()).observe(t),t.addEventListener(`webglcontextlost`,()=>{k(),s?.()}),g(),_(),b(),!0}for(let e of document.querySelectorAll(`[data-hero-photo]`)){let t=e.querySelector(`canvas`),n=JSON.parse(e.dataset.layout),r=()=>e.dataset.fallback=``;u(t,e.dataset.src,n,r)||r()}
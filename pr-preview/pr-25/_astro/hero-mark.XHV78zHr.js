var e=[[-48.069,-444.1],[48.069,-444.1],[408.629,180.42],[360.569,263.68],[-360.569,263.68],[-408.629,180.42]],t=[[155.119,0],[77.559,134.34],[-77.559,134.34],[-155.119,0],[-77.559,-134.34],[77.559,-134.34]],n={x:-433.63,y:-469.1,w:867.26,h:757.77},r=[n.x+n.w/2,n.y+n.h/2],i=.75,a=.69,o=1800,s=[-210,150];function c(e,t){let n=(e[0]-t[0][0])**2+(e[1]-t[0][1])**2,r=1;for(let i=0,a=t.length-1;i<t.length;a=i++){let o=t[a][0]-t[i][0],s=t[a][1]-t[i][1],c=e[0]-t[i][0],l=e[1]-t[i][1],u=Math.min(1,Math.max(0,(c*o+l*s)/(o*o+s*s)));n=Math.min(n,(c-o*u)**2+(l-s*u)**2);let d=e[1]>=t[i][1],f=e[1]<t[a][1],p=o*l>s*c;(d&&f&&p||!d&&!f&&!p)&&(r=-r)}return r*Math.sqrt(n)}function l(n){let r=Math.max(c(n,e)-25,-(c(n,t)-50));return Math.min(r,Math.hypot(n[0],n[1])-80)}var u=e=>e.map(([e,t])=>`vec2(${e.toFixed(3)}, ${t.toFixed(3)})`).join(`, `),d=`
const vec2 CENTER = vec2(${r[0].toFixed(3)}, ${r[1].toFixed(3)});
const vec2 OUTER[6] = vec2[6](${u(e)});
const vec2 HOLE[6] = vec2[6](${u(t)});

float sdPolygon(vec2 p, vec2 v[6]) {
  float d = dot(p - v[0], p - v[0]);
  float s = 1.0;
  for (int i = 0; i < 6; i++) {
    int j = i == 0 ? 5 : i - 1;
    vec2 e = v[j] - v[i];
    vec2 w = p - v[i];
    vec2 b = w - e * clamp(dot(w, e) / dot(e, e), 0.0, 1.0);
    d = min(d, dot(b, b));
    bvec3 c = bvec3(p.y >= v[i].y, p.y < v[j].y, e.x * w.y > e.y * w.x);
    if (all(c) || all(not(c))) s = -s;
  }
  return s * sqrt(d);
}

float sdMark(vec2 p) {
  float glass = max(sdPolygon(p, OUTER) - ${25 .toFixed(1)}, -(sdPolygon(p, HOLE) - ${50 .toFixed(1)}));
  return min(glass, length(p) - ${80 .toFixed(1)});
}
`,f=e=>Math.max(2,Math.round(e/Math.SQRT2))*Math.SQRT2;function p(e){let t=e.clientWidth,r=e.clientHeight,o=Math.min(devicePixelRatio||1,2),s=Math.round(t*o),c=Math.round(r*o);return{w:t,h:r,dpr:o,W:s,H:c,scale:Math.min(t*i/n.w,r*a/n.h)*o,mark:[s/2,c*.56],cell:f((t<640?3.4:4.4)*o),cellFine:f((t<640?3.4:4.4)*o*.75)}}var m=`#version 300 es
in vec2 aPos;
void main() { gl_Position = vec4(aPos, 0.0, 1.0); }
`,h=`#version 300 es
precision highp float;
uniform vec2 uOrigin;
uniform vec2 uMark;
uniform float uScale;
uniform float uDpr;
uniform float uCell;
uniform float uCellFine;
uniform float uTime;
uniform float uIntro;
uniform vec2 uGlow;
uniform float uGlowBoost;
uniform float uPaper;
out vec4 outColor;

${d}
const vec3 INK = vec3(0.039, 0.035, 0.031);
const vec3 CREAM = vec3(0.937, 0.914, 0.863);
const vec3 WHITE = vec3(1.0, 0.985, 0.955);

float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * 0.1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}

float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

// Premultiplied "over": lay colour c at alpha a on top of acc.
void over(inout vec4 acc, vec3 c, float a) { acc = vec4(c * a, a) + acc * (1.0 - a); }

void main() {
  // In the band frame, so the screen aligns with the art's.
  vec2 frag = gl_FragCoord.xy + uOrigin;
  // Mark coordinates (y down, like the SVG).
  vec2 p = vec2(frag.x - uMark.x, uMark.y - frag.y) / uScale + CENTER;

  float dMat = sdMark(p);
  float dPx = dMat * uScale;
  float inside = 1.0 - smoothstep(-1.0, 1.0, dPx);
  float deep = smoothstep(0.0, -70.0, dMat);

  // The glass: a quiet frosted tone, a little brighter toward its foot.
  vec2 q = (p - CENTER) / ${n.h.toFixed(2)};
  float frost = 0.2 + 0.08 * q.y + 0.08 * (noise(p / 70.0) - 0.5);
  float level = frost * inside;

  vec2 gp = p - uGlow;
  float glowR = 150.0 * uGlowBoost;
  float bloom = exp(-dot(gp, gp) / (glowR * glowR));
  float breath = 0.9 + 0.1 * sin(uTime * 0.9);
  float glow = bloom * breath * (deep * 0.95 + (1.0 - inside) * 0.2 * exp(-max(dMat, 0.0) / 70.0)) * uIntro;

  float tone = clamp(level * uIntro + glow * 1.1, 0.0, 1.0);
  tone += (hash(floor(frag / uDpr)) - 0.5) * 0.06 * smoothstep(0.02, 0.2, tone);

  float cell = mix(uCell, uCellFine, inside);
  vec2 r = mat2(0.7071, -0.7071, 0.7071, 0.7071) * frag / cell * 6.2832;
  float screen = 0.5 + 0.25 * (cos(r.x) + cos(r.y));
  float fw = fwidth(screen) * 0.75;

  float a = atan(p.y - CENTER.y, p.x - CENTER.x);
  float glint = pow(0.5 + 0.5 * cos(a - uTime * 0.45), 18.0);
  float bw = 5.0 * uDpr;
  float lw = 0.75 * uDpr;
  float band = 1.0 - smoothstep(-0.75, 0.75, abs(dPx + bw * 0.5) - bw * 0.5);
  float rims = max(
    1.0 - smoothstep(lw - 0.75, lw + 0.75, abs(dPx)),
    1.0 - smoothstep(lw - 0.75, lw + 0.75, abs(dPx + bw))
  );
  float halo = exp(-max(dPx, 0.0) / (12.0 * uDpr)) * (1.0 - inside) * 0.35;
  float draw = smoothstep(0.0, 1.0, uIntro * 1.7 - (0.5 + 0.5 * sin(a)) * 0.7);
  float lit = clamp(glow * 1.6 + glint * 0.35, 0.0, 1.0);
  float bandLevel = mix(0.62, 0.9, lit);

  vec4 col = vec4(0.0);
  if (uPaper < 0.5) {
    // Ink ground: light is printed as cream dots.
    // Gate on tone, so bare canvas stays fully transparent.
    float on = smoothstep(1.0 - tone - fw, 1.0 - tone + fw, screen) * smoothstep(0.0, 0.03, tone);
    over(col, CREAM, on * mix(0.55, 1.0, tone));
    over(col, mix(CREAM, WHITE, smoothstep(0.6, 1.0, glow)), smoothstep(0.2, 1.0, glow) * 0.85);
    over(col, CREAM, clamp(halo * mix(0.35, 1.0, lit) * draw, 0.0, 1.0));
    over(col, CREAM, band * draw * bandLevel);
    over(col, mix(CREAM, WHITE, lit), rims * draw);
  } else {
    // Paper ground: the same light is left unprinted, so ink marks the glass.
    float ink = level * 1.4 * uIntro + glow * 0.5;
    float on = smoothstep(1.0 - ink - fw, 1.0 - ink + fw, screen) * smoothstep(0.0, 0.03, ink);
    over(col, INK, on);
    over(col, INK, smoothstep(0.35, 1.0, glow) * 0.5);
    over(col, INK, halo * draw * 0.1);
    over(col, INK, band * draw * bandLevel);
    over(col, INK, rims * draw);
  }
  outColor = col;
}
`;function g(e){let t=(t,n)=>{let r=e.createShader(t);return e.shaderSource(r,n),e.compileShader(r),r},n=e.createProgram(),r=t(e.VERTEX_SHADER,m),i=t(e.FRAGMENT_SHADER,h);if(e.attachShader(n,r),e.attachShader(n,i),e.bindAttribLocation(n,0,`aPos`),e.linkProgram(n),!e.getProgramParameter(n,e.LINK_STATUS))throw Error(e.getShaderInfoLog(i)||e.getProgramInfoLog(n)||`hero mark: link failed`);return e.deleteShader(r),e.deleteShader(i),e.useProgram(n),e.bindBuffer(e.ARRAY_BUFFER,e.createBuffer()),e.bufferData(e.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),e.STATIC_DRAW),e.enableVertexAttribArray(0),e.vertexAttribPointer(0,2,e.FLOAT,!1,0,0),Object.fromEntries([`uOrigin`,`uMark`,`uScale`,`uDpr`,`uCell`,`uCellFine`,`uTime`,`uIntro`,`uGlow`,`uGlowBoost`,`uPaper`].map(t=>[t,e.getUniformLocation(n,t)]))}function _(e,t,i){let a=t.getContext(`webgl2`,{alpha:!0,premultipliedAlpha:!0,antialias:!1,powerPreference:`low-power`});if(!a)return!1;let c;try{c=g(a)}catch(e){return console.error(e),!1}let u=matchMedia(`(prefers-reduced-motion: reduce)`).matches,d=document.documentElement,f=()=>+(d.dataset.theme===`light`),m=1,h=0,_=0;function v(){let r=p(e);if(!r.w||!r.h)return;m=r.scale/r.dpr,h=r.mark[0]/r.dpr,_=(r.H-r.mark[1])/r.dpr;let i=Math.round((n.w+320)*r.scale),o=Math.round((n.h+320)*r.scale),s=Math.round(r.mark[0]-i/2),l=Math.round(r.H-r.mark[1]-o/2);Object.assign(t.style,{width:`${i/r.dpr}px`,height:`${o/r.dpr}px`,left:`${s/r.dpr}px`,top:`${l/r.dpr}px`}),t.width=i,t.height=o,a.viewport(0,0,i,o),a.uniform2f(c.uOrigin,s,r.H-l-o),a.uniform2f(c.uMark,r.mark[0],r.mark[1]),a.uniform1f(c.uScale,r.scale),a.uniform1f(c.uDpr,r.dpr),a.uniform1f(c.uCell,r.cell),a.uniform1f(c.uCellFine,r.cellFine)}let y=[0,0],b=[...s],x=[...s],S=!1,C=0,w=t=>{let n=e.getBoundingClientRect();y[0]=(t.clientX-n.left-h)/m+r[0],y[1]=(t.clientY-n.top-_)/m+r[1],S=!0},T=()=>S=!1;u||(t.addEventListener(`pointermove`,w),t.addEventListener(`pointerdown`,e=>{w(e),C=1}),t.addEventListener(`pointerleave`,T),t.addEventListener(`pointercancel`,T),t.addEventListener(`pointerup`,e=>e.pointerType!==`mouse`&&T()));let E=0,D=+!!u,O=-1,k=0;function A(){a.uniform1f(c.uTime,E),a.uniform1f(c.uIntro,D),a.uniform2f(c.uGlow,b[0],b[1]),a.uniform1f(c.uGlowBoost,1+C*.8),a.uniform1f(c.uPaper,f()),a.drawArrays(a.TRIANGLES,0,3)}let j=0;function M(e){j=requestAnimationFrame(M);let t=k?Math.min((e-k)/1e3,1/20):0;k=e,E+=t,O<0&&(O=e),D=1-(1-Math.min((e-O)/o,1))**3,S&&l(y)<80?x.splice(0,2,y[0],y[1]):x.splice(0,2,s[0]+Math.sin(E*.23)*120+Math.sin(E*.61)*40,s[1]+Math.sin(E*.17+1.3)*60);let n=1-Math.exp(-t*(S?4:1.5));b[0]+=(x[0]-b[0])*n,b[1]+=(x[1]-b[1])*n,C*=Math.exp(-t*2.2),A()}let N=()=>{j||=(k=0,requestAnimationFrame(M))},P=()=>{cancelAnimationFrame(j),j=0};return new ResizeObserver(()=>{v(),A()}).observe(e),new MutationObserver(A).observe(d,{attributes:!0,attributeFilter:[`data-theme`]}),u||new IntersectionObserver(([e])=>e.isIntersecting?N():P()).observe(e),t.addEventListener(`webglcontextlost`,()=>{P(),i?.()}),v(),A(),!0}export{p as n,_ as r,d as t};
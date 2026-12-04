import { useEffect, useRef } from 'react';
import * as THREE from 'three';
import { reduceMotion } from '@/lib/utils';

/**
 * three.js particle field in WHU colors. Points drift slowly, and the whole cloud
 * tilts toward the pointer. Pure WebGL, no React Three Fiber, to keep the bundle small.
 */
export function ParticleField({ className = '' }: { className?: string }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const host = ref.current;
    if (!host || reduceMotion()) return;
    let gl: WebGLRenderingContext | WebGL2RenderingContext | null = null;
    try {
      gl = document.createElement('canvas').getContext('webgl2') ?? document.createElement('canvas').getContext('webgl');
    } catch { /* no WebGL */ }
    if (!gl) return;

    const renderer = new THREE.WebGLRenderer({ antialias: false, alpha: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.setClearColor(0x000000, 0);
    host.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 100);
    camera.position.z = 14;

    const COUNT = 2800;
    const pos = new Float32Array(COUNT * 3);
    const col = new Float32Array(COUNT * 3);
    const seed = new Float32Array(COUNT);
    const palette = [0x1f9d74, 0x41b6e6, 0x8be0c3, 0xf8a3bc, 0xffffff].map((c) => new THREE.Color(c));
    for (let i = 0; i < COUNT; i++) {
      // flattened disc with gaussian-ish spread, denser near the centre
      const r = Math.pow(Math.random(), 0.6) * 16;
      const a = Math.random() * Math.PI * 2;
      pos[i * 3] = Math.cos(a) * r;
      pos[i * 3 + 1] = (Math.random() - 0.5) * 9;
      pos[i * 3 + 2] = Math.sin(a) * r * 0.5 - 4;
      const c = palette[Math.random() < 0.72 ? (Math.random() < 0.6 ? 0 : 1) : Math.floor(Math.random() * palette.length)];
      col.set([c.r, c.g, c.b], i * 3);
      seed[i] = Math.random() * 1000;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
    geo.setAttribute('seed', new THREE.BufferAttribute(seed, 1));

    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
      uniforms: { uTime: { value: 0 }, uPixel: { value: renderer.getPixelRatio() } },
      vertexShader: `
        attribute vec3 color; attribute float seed;
        uniform float uTime; uniform float uPixel;
        varying vec3 vColor; varying float vAlpha;
        void main() {
          vec3 p = position;
          p.y += sin(uTime * 0.35 + seed) * 0.35;
          p.x += cos(uTime * 0.22 + seed * 1.3) * 0.25;
          vec4 mv = modelViewMatrix * vec4(p, 1.0);
          float depth = clamp((mv.z + 30.0) / 30.0, 0.15, 1.0);
          gl_PointSize = (2.6 + 5.0 * fract(seed * 0.37)) * depth * uPixel * (18.0 / -mv.z);
          vColor = color;
          vAlpha = depth * (0.7 + 0.3 * fract(seed * 0.91));
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        varying vec3 vColor; varying float vAlpha;
        void main() {
          float d = length(gl_PointCoord - 0.5);
          float a = smoothstep(0.5, 0.05, d) * vAlpha;
          gl_FragColor = vec4(vColor, a);
        }`,
    });
    const points = new THREE.Points(geo, mat);
    scene.add(points);

    // a few faint connecting lines for structure
    const lineGeo = new THREE.BufferGeometry();
    const lp: number[] = [];
    for (let i = 0; i < 90; i++) {
      const a = Math.floor(Math.random() * COUNT) * 3;
      const b = Math.floor(Math.random() * COUNT) * 3;
      const dx = pos[a] - pos[b], dy = pos[a + 1] - pos[b + 1], dz = pos[a + 2] - pos[b + 2];
      if (dx * dx + dy * dy + dz * dz < 36) lp.push(pos[a], pos[a + 1], pos[a + 2], pos[b], pos[b + 1], pos[b + 2]);
    }
    lineGeo.setAttribute('position', new THREE.Float32BufferAttribute(lp, 3));
    const lines = new THREE.LineSegments(lineGeo, new THREE.LineBasicMaterial({ color: 0x41b6e6, transparent: true, opacity: 0.3 }));
    scene.add(lines);

    const target = { x: 0, y: 0 };
    const onMove = (e: PointerEvent) => {
      const r = host.getBoundingClientRect();
      target.x = ((e.clientX - r.left) / r.width - 0.5) * 2;
      target.y = ((e.clientY - r.top) / r.height - 0.5) * 2;
    };
    window.addEventListener('pointermove', onMove, { passive: true });

    const resize = () => {
      const { clientWidth: w, clientHeight: h } = host;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(host);

    let raf = 0;
    let visible = true;
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; }, { threshold: 0 });
    io.observe(host);
    const clock = new THREE.Clock();
    const tick = () => {
      raf = requestAnimationFrame(tick);
      if (!visible) return;
      const t = clock.getElapsedTime();
      mat.uniforms.uTime.value = t;
      points.rotation.y += ((target.x * 0.25) - points.rotation.y) * 0.03 + 0.0004;
      points.rotation.x += ((target.y * 0.15) - points.rotation.x) * 0.03;
      lines.rotation.copy(points.rotation);
      renderer.render(scene, camera);
    };
    tick();

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      window.removeEventListener('pointermove', onMove);
      geo.dispose(); mat.dispose(); lineGeo.dispose(); (lines.material as THREE.Material).dispose();
      renderer.dispose();
      host.removeChild(renderer.domElement);
    };
  }, []);

  return <div ref={ref} className={`pointer-events-none absolute inset-0 [&>canvas]:h-full [&>canvas]:w-full ${className}`} aria-hidden="true" />;
}

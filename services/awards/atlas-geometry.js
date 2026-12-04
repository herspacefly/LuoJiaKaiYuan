import * as THREE from "three";

const TAU = Math.PI * 2;
const ANGLE = 2.399963229728653;
const nearColor = new THREE.Color(0x8be8e2);
const iceColor = new THREE.Color(0x9acbf1);
const distantColor = new THREE.Color(0x858fc9);

function random(seed) {
  let state = seed >>> 0;
  return () => {
    state = (Math.imul(1664525, state) + 1013904223) >>> 0;
    return state / 4294967296;
  };
}

function band(rand) {
  return rand() + rand() + rand() + rand() - 2;
}

function cloudMaterial(points, pixelRatio) {
  const depth = points ? "gl_PointSize = aSize * uRatio * clamp(24.0 / -eye.z, .48, 1.65);" : "";
  const brush = points ? `
    float radius = length(gl_PointCoord - .5) * 2.0;
    if (radius > 1.0) discard;
    alpha *= mix(exp(-4.3 * radius * radius), 1.0 - smoothstep(.38, 1.0, radius), .33);
  ` : "";
  return new THREE.ShaderMaterial({
    uniforms: { uActive: { value: -2 }, uHover: { value: -2 }, uRatio: { value: pixelRatio } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `
      uniform float uActive;
      uniform float uHover;
      uniform float uRatio;
      attribute vec3 aTint;
      attribute float aOpacity;
      attribute float aSector;
      attribute float aSize;
      varying vec3 vTint;
      varying float vOpacity;
      void main() {
        vec4 eye = modelViewMatrix * vec4(position, 1.0);
        gl_Position = projectionMatrix * eye;
        bool current = abs(aSector - uActive) < .1;
        bool hovered = abs(aSector - uHover) < .1;
        float focus = aSector < -.5 ? 1.0 : current ? 1.0 : hovered ? .73 : .29;
        vTint = current ? mix(aTint, vec3(.36, .83, .82), .42) : aTint;
        vOpacity = aOpacity * focus * clamp(80.0 / max(1.0, -eye.z), .24, 1.0);
        ${depth}
      }
    `,
    fragmentShader: `
      varying vec3 vTint;
      varying float vOpacity;
      void main() {
        float alpha = vOpacity;
        ${brush}
        gl_FragColor = vec4(vTint, alpha);
      }
    `,
  });
}

function batch(points, ratio) {
  const coords = [], tints = [], opacity = [], sectors = [], sizes = [];
  return {
    point(x, y, z, tint, alpha, sector = -1, size = 1) {
      coords.push(x, y, z);
      tints.push(tint.r, tint.g, tint.b);
      opacity.push(alpha);
      sectors.push(sector);
      sizes.push(size);
    },
    build() {
      const mesh = new THREE.BufferGeometry();
      for (const [name, values, size] of [
        ["position", coords, 3], ["aTint", tints, 3], ["aOpacity", opacity, 1],
        ["aSector", sectors, 1], ["aSize", sizes, 1],
      ]) mesh.setAttribute(name, new THREE.Float32BufferAttribute(values, size));
      return points ? new THREE.Points(mesh, cloudMaterial(true, ratio)) : new THREE.LineSegments(mesh, cloudMaterial(false, ratio));
    },
  };
}

function line(group, a, b, color, opacity, sector) {
  group.point(a.x, a.y, a.z, color, opacity, sector);
  group.point(b.x, b.y, b.z, color, opacity, sector);
}

export function assignCenters(editions, positions) {
  const ordered = [...editions].sort((a, b) => a.id - b.id);
  for (const edition of ordered) {
    if (positions.has(edition.id)) continue;
    const index = positions.size;
    const family = [...positions.values()].filter(group => group.eventId === edition.event_id);
    let center = new THREE.Vector3();
    if (index === 1) center.set(-11.9, 1.45, -10);
    else if (index === 2) center.set(12.1, -1.4, -11);
    else if (index > 2) {
      const ring = 19 + 8 * Math.floor((index - 3) / 9);
      const angle = (index - 3) * ANGLE + 1.25;
      center.set(Math.cos(angle) * ring, Math.sin(index * 1.7) * 7, Math.sin(angle) * ring - 12);
    }
    if (family.length) {
      const a = family.length * ANGLE + .37;
      center.copy(family[0].center).add(new THREE.Vector3(Math.cos(a) * 8.4, Math.sin(a) * 4.2, -5.2 - family.length * 2.1));
    }
    positions.set(edition.id, { center, sector: index, eventId: edition.event_id });
  }
  return ordered.map(edition => ({ ...edition, ...positions.get(edition.id) }));
}

function field(stars, low) {
  const rand = random(4809);
  const total = low ? 4200 : 9200;
  for (let i = 0; i < total; i++) {
    const x = (rand() - .5) * 155;
    const z = rand() * 100 - 76;
    const diffuse = i % 5 < 2;
    const y = diffuse ? (rand() - .5) * 93 : x * .23 + 5 * Math.sin(x / 19) + (z + 18) * .13 + band(rand) * 10;
    const bright = i % 27 === 0;
    const tint = i % 11 === 0 ? distantColor : i % 7 === 0 ? nearColor : iceColor;
    stars.point(x, y, z, tint, bright ? .56 : .15 + rand() * .24, -1, bright ? 2 + rand() * 2.8 : .8 + rand() * 1.57);
  }
}

function sectorCloud(stars, lines, group, count) {
  const { center, sector, id } = group;
  const rand = random(id * 9811 + 29);
  const tint = sector % 3 === 2 ? distantColor : iceColor;
  const roots = [];
  for (let i = 0; i < 35; i++) {
    const angle = i * ANGLE;
    const r = 1.1 + 4.3 * Math.sqrt((i + 1) / 35);
    const anchor = new THREE.Vector3(Math.cos(angle) * r, Math.sin(angle) * r * .56, Math.sin(angle * 1.9) * 2);
    roots.push(anchor.add(center));
  }
  for (let i = 0; i < count; i++) {
    const root = roots[i % roots.length];
    const soft = i % 5 !== 0;
    const reach = soft ? 1.18 : 3.0;
    stars.point(root.x + reach * band(rand), root.y + reach * band(rand) * .62, root.z + reach * band(rand),
      i % 8 === 0 ? nearColor : tint, soft ? .23 + rand() * .40 : .15, sector,
      soft ? .85 + rand() * 2.3 : 4.4 + rand() * 4.8);
  }
  for (let i = 0; i < roots.length; i++) {
    const root = roots[i];
    const nearby = roots.filter(other => other !== root).sort((a, b) => a.distanceToSquared(root) - b.distanceToSquared(root));
    for (const other of nearby.slice(0, 2)) line(lines, root, other, tint, .29, sector);
    if (i % 4 === 0) line(lines, root, roots[(i + 7) % roots.length], nearColor, .15, sector);
  }
  const angleStep = TAU / 132;
  const ring = (index, radius) => {
    const a = index * angleStep;
    return new THREE.Vector3(radius * Math.cos(a), radius * .41 * Math.sin(a) + radius * .20 * Math.cos(a),
      radius * .70 * Math.sin(a)).add(center);
  };
  for (let i = 0; i < 132; i++) {
    if (i % 33 < 27) line(lines, ring(i, 6.25), ring(i + 1, 6.25), tint, .36, sector);
    if (i % 2 === 0) line(lines, ring(i, 7.05), ring(i, i % 6 === 0 ? 7.28 : 7.15), iceColor, .32, sector);
  }
}

export function buildAtlas(groups, ratio, low) {
  const stars = batch(true, ratio);
  const lines = batch(false, ratio);
  field(stars, low);
  const density = Math.max(28, Math.min(low ? 640 : 1200, Math.floor((low ? 4100 : 7500) / Math.max(groups.length, 1))));
  for (const group of groups) sectorCloud(stars, lines, group, density);
  for (const [index, group] of groups.entries()) {
    const near = groups.slice(index + 1).find(other => other.center.distanceToSquared(group.center) < 550);
    if (!near) continue;
    const chord = near.center.clone().sub(group.center).normalize();
    const start = group.center.clone().addScaledVector(chord, 4.8);
    const end = near.center.clone().addScaledVector(chord, -4.8);
    if (start.distanceToSquared(end) > 4) {
      const bend = start.clone().lerp(end, .43).add(new THREE.Vector3(0, -1.1, .8));
      line(lines, start, bend, distantColor, .16);
      line(lines, bend, end, distantColor, .16);
    }
  }
  return [stars.build(), lines.build()];
}

export function layoutProjects(projects, center) {
  const byTrack = new Map();
  for (const project of projects) {
    if (!byTrack.has(project.track)) byTrack.set(project.track, []);
    byTrack.get(project.track).push(project);
  }
  const spread = projects.length > 24 ? 1.42 : 1;
  return [...byTrack.entries()].flatMap(([, entries], trackIndex) => {
    const offsets = (trackIndex / byTrack.size) * TAU;
    const separation = byTrack.size > 1 ? 1.8 : 0;
    return entries.map((project, i) => {
      const a = ANGLE * i + .5 + offsets;
      const radius = (2.2 + 3.25 * Math.sqrt((i + .4) / entries.length)) * spread;
      return { project, position: new THREE.Vector3(
        Math.cos(a) * radius + Math.cos(offsets) * separation,
        Math.sin(a) * radius * .71 + Math.sin(offsets) * separation * .7 + .16,
        Math.sin(a * 1.4) * radius * .40,
      ).add(center), screen: new THREE.Vector3() };
    });
  });
}

export function connectProjects(nodes, center, ratio) {
  const lines = batch(false, ratio);
  const edges = new Set();
  for (const node of nodes) {
    const closest = nodes.filter(other => other !== node && node.project.track === other.project.track)
      .sort((a, b) => node.position.distanceToSquared(a.position) - node.position.distanceToSquared(b.position)).slice(0, 2);
    if (!closest.length) line(lines, node.position, center, iceColor, .27);
    for (const target of closest) {
      const key = [node.project.id, target.project.id].sort().join("/");
      if (edges.has(key)) continue;
      edges.add(key);
      line(lines, node.position, target.position, nearColor, .42);
    }
  }
  return lines.build();
}

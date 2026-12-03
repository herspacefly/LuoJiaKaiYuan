import * as THREE from "three";

const TILE = 80;
const COLORS = [0x96d5dd, 0xefd098, 0xc0d9ef, 0xd8a88b];
const backgrounds = ["#25596e", "#315285", "#42636c", "#344775", "#356d65"];

function paint(context, x, y, project, image) {
  context.clearRect(x, y, TILE, TILE);
  if (image) {
    const crop = Math.min(image.naturalWidth, image.naturalHeight);
    context.drawImage(image, (image.naturalWidth - crop) / 2, (image.naturalHeight - crop) / 2, crop, crop,
      x, y, TILE, TILE);
    return;
  }
  const shade = context.createLinearGradient(x, y, x + TILE, y + TILE);
  shade.addColorStop(0, backgrounds[project.id % backgrounds.length]);
  shade.addColorStop(1, "#163350");
  context.fillStyle = shade;
  context.fillRect(x, y, TILE, TILE);
  context.textAlign = "center";
  context.textBaseline = "middle";
  context.fillStyle = "#e8f6ff";
  context.font = "600 35px system-ui, sans-serif";
  context.fillText([...project.name][0] || "奖", x + TILE / 2, y + TILE / 2 + 1);
}

export function makeAvatars(nodes, requestRender) {
  const grid = Math.max(1, Math.ceil(Math.sqrt(nodes.length)));
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = grid * TILE;
  const ctx = canvas.getContext("2d");
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.minFilter = THREE.LinearFilter;
  texture.generateMipmaps = false;
  const geometry = new THREE.PlaneGeometry(1, 1);
  const coordinates = [], colors = [], medals = [];
  const place = new THREE.Matrix4();
  const material = new THREE.ShaderMaterial({
    uniforms: { atlas: { value: texture }, viewport: { value: new THREE.Vector2(1, 1) },
      highlight: { value: -1 }, selected: { value: -1 }, columns: { value: grid }, size: { value: 1 } },
    depthWrite: false, transparent: true,
    vertexShader: `
      uniform vec2 viewport;
      uniform float highlight;
      uniform float selected;
      uniform float size;
      attribute vec2 tile;
      attribute vec3 border;
      attribute float medal;
      varying vec2 vUv;
      varying vec2 vTile;
      varying vec3 vBorder;
      varying float vActive;
      void main() {
        vec4 eye = modelViewMatrix * instanceMatrix[3];
        vec4 clip = projectionMatrix * eye;
        vActive = abs(float(gl_InstanceID)-selected)<.1 || abs(float(gl_InstanceID)-highlight)<.1 ? 1.0 : 0.0;
        float pixels = size * clamp(22.0 / -eye.z, .72, 1.22) * (1.0 + .17*vActive + .12*medal);
        clip.xy += position.xy * (2.0 * pixels / viewport) * clip.w;
        gl_Position = clip;
        vUv = uv;
        vTile = tile;
        vBorder = border;
      }
    `,
    fragmentShader: `
      uniform sampler2D atlas;
      uniform float columns;
      varying vec2 vUv;
      varying vec2 vTile;
      varying vec3 vBorder;
      varying float vActive;
      void main() {
        float d = length(vUv-.5);
        if (d > .499) discard;
        vec2 texel = (vTile + clamp((vUv-.5)*1.22+.5, .0125, .9875))/columns;
        vec3 face = texture2D(atlas, texel).rgb;
        vec3 edge = mix(vBorder, vec3(.68,.98,.98), vActive);
        vec3 color = mix(face, edge, smoothstep(.425,.444,d));
        color = mix(color, vec3(.075,.16,.26), smoothstep(.473,.485,d)*.82);
        gl_FragColor = vec4(color, (1.0-smoothstep(.476,.499,d)) * .99);
        #include <colorspace_fragment>
      }
    `,
  });
  const mesh = new THREE.InstancedMesh(geometry, material, nodes.length);
  mesh.frustumCulled = false;
  mesh.renderOrder = 2;
  const images = [];
  nodes.forEach(({ project, position }, i) => {
    const column = i % grid, row = Math.floor(i / grid);
    paint(ctx, column * TILE, row * TILE, project);
    coordinates.push(column, grid - row - 1);
    const color = new THREE.Color(COLORS[project.rank.band] || COLORS[0]);
    colors.push(color.r, color.g, color.b);
    medals.push(Number(project.rank.band === 1));
    mesh.setMatrixAt(i, place.makeTranslation(position.x, position.y, position.z));
    if (project.avatar) {
      const url = new URL(project.avatar, location.origin);
      if (url.origin === location.origin) {
        const image = new Image();
        image.onload = () => {
          paint(ctx, column * TILE, row * TILE, project, image);
          texture.needsUpdate = true;
          requestRender();
        };
        image.src = url.href;
        images.push(image);
      }
    }
  });
  geometry.setAttribute("tile", new THREE.InstancedBufferAttribute(new Float32Array(coordinates), 2));
  geometry.setAttribute("border", new THREE.InstancedBufferAttribute(new Float32Array(colors), 3));
  geometry.setAttribute("medal", new THREE.InstancedBufferAttribute(new Float32Array(medals), 1));
  mesh.instanceMatrix.needsUpdate = true;
  return {
    mesh, uniforms: material.uniforms,
    dispose() {
      for (const image of images) image.onload = null;
      mesh.dispose();
      material.dispose();
      geometry.dispose();
      texture.dispose();
    },
  };
}

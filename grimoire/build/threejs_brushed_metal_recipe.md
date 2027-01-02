# Procedural Material Recipe: Brushed / Anisotropic Metal

Focused procedural PBR recipe for **brushed / anisotropic metal** (`metal.steel-brushed` in `docs/materials/material-reference.json`), targeting Three.js `MeshPhysicalMaterial` (`three@0.169.0`).

---

## 1. Independent PBR Channel Contract

Never alias albedo/colour noise directly into `roughnessMap` or `anisotropyMap`:

| Channel | Color Space | Range / Prior | Role |
|---|---|---|---|
| `color` / `map` | `THREE.SRGBColorSpace` | `#b8bec4` – `#d4d8dd` | Conductor base tint (neutral steel/titanium) |
| `metalness` | scalar | `1.0` | Pure conductor; no dielectric blend |
| `roughness` | scalar | `0.35` (`0.22` – `0.48`) | Micro-groove satin spread |
| `roughnessMap` | `THREE.NoColorSpace` | `0.75` – `1.0` (multiplies `roughness`) | Directional hairline roughness streaks (G channel) |
| `anisotropy` | scalar | `0.85` (`0.60` – `0.95`) | Stretches specular lobe perpendicular to brush grooves |
| `anisotropyRotation` | scalar | `0.0` (or `Math.PI / 2`) | Aligns brushed highlight with geometry axis |
| `bumpMap` / `bumpScale` | `THREE.NoColorSpace` | `0.002` – `0.005` | Subtle micro-scratch relief without heavy noise |

---

## 2. Parameterized Procedural Generator (Independent Channels)

```js
import * as THREE from 'three';

/**
 * Build independent procedural CanvasTextures for brushed metal.
 * - Albedo map uses SRGBColorSpace.
 * - Roughness and bump data maps use NoColorSpace.
 */
export function createBrushedMetalMaterial({
  baseColor = '#c4c9cf',
  roughness = 0.35,
  anisotropy = 0.85,
  anisotropyRotation = 0.0,
  streakCount = 900,
  size = 512,
} = {}) {
  const makeCanvas = () => {
    const c = document.createElement('canvas');
    c.width = size;
    c.height = size;
    return c;
  };

  // 1. Albedo map (subtle tonal variation only, SRGB)
  const albedoCanvas = makeCanvas();
  const aCtx = albedoCanvas.getContext('2d');
  aCtx.fillStyle = baseColor;
  aCtx.fillRect(0, 0, size, size);
  for (let i = 0; i < streakCount; i++) {
    const y = Math.random() * size;
    const alpha = 0.02 + Math.random() * 0.03;
    aCtx.strokeStyle = i % 2 === 0 ? `rgba(255,255,255,${alpha})` : `rgba(0,0,0,${alpha})`;
    aCtx.beginPath();
    aCtx.moveTo(0, y);
    aCtx.lineTo(size, y);
    aCtx.stroke();
  }
  const map = new THREE.CanvasTexture(albedoCanvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.wrapS = map.wrapT = THREE.RepeatWrapping;

  // 2. Roughness map (independent linear data map, NoColorSpace)
  const roughCanvas = makeCanvas();
  const rCtx = roughCanvas.getContext('2d');
  rCtx.fillStyle = 'rgb(220,220,220)';
  rCtx.fillRect(0, 0, size, size);
  for (let i = 0; i < streakCount; i++) {
    const y = Math.random() * size;
    const v = Math.floor(175 + Math.random() * 80); // [0.68..1.0] multiplier
    rCtx.strokeStyle = `rgb(${v},${v},${v})`;
    rCtx.beginPath();
    rCtx.moveTo(0, y);
    rCtx.lineTo(size, y);
    rCtx.stroke();
  }
  const roughnessMap = new THREE.CanvasTexture(roughCanvas);
  roughnessMap.colorSpace = THREE.NoColorSpace;
  roughnessMap.wrapS = roughnessMap.wrapT = THREE.RepeatWrapping;

  // 3. Micro-scratch bump map (independent linear data map, NoColorSpace)
  const bumpCanvas = makeCanvas();
  const bCtx = bumpCanvas.getContext('2d');
  bCtx.fillStyle = 'rgb(128,128,128)';
  bCtx.fillRect(0, 0, size, size);
  for (let i = 0; i < streakCount; i++) {
    const y = Math.random() * size;
    const v = Math.floor(96 + Math.random() * 64);
    bCtx.strokeStyle = `rgb(${v},${v},${v})`;
    bCtx.beginPath();
    bCtx.moveTo(0, y);
    bCtx.lineTo(size, y);
    bCtx.stroke();
  }
  const bumpMap = new THREE.CanvasTexture(bumpCanvas);
  bumpMap.colorSpace = THREE.NoColorSpace;
  bumpMap.wrapS = bumpMap.wrapT = THREE.RepeatWrapping;

  return new THREE.MeshPhysicalMaterial({
    map,
    metalness: 1.0,
    roughness,
    roughnessMap,
    anisotropy,
    anisotropyRotation,
    bumpMap,
    bumpScale: 0.003,
  });
}
```

---

## 3. Minimal Demo Scene (PMREM Environment + Key/Rim Lights)

Conductors (`metalness = 1.0`) depend on environment reflections (`PMREMGenerator`) as well as direct lights:

```js
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { createBrushedMetalMaterial } from './brushed_metal.js';

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;

const scene = new THREE.Scene();
const pmrem = new THREE.PMREMGenerator(renderer);
scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

const keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
keyLight.position.set(3, 5, 4);
scene.add(keyLight);

const rimLight = new THREE.DirectionalLight(0xdbeafe, 1.0);
rimLight.position.set(-4, 2, -3);
scene.add(rimLight);

// Before: uniform isotropic steel (anisotropy = 0, no brush streaks)
const beforeMat = new THREE.MeshStandardMaterial({ color: '#c4c9cf', metalness: 1.0, roughness: 0.35 });
// After: anisotropic brushed steel with independent linear roughness & bump maps
const afterMat = createBrushedMetalMaterial({ roughness: 0.35, anisotropy: 0.85 });

const beforeMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 1.2, 64), beforeMat);
beforeMesh.position.x = -0.9;
const afterMesh = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 1.2, 64), afterMat);
afterMesh.position.x = 0.9;
scene.add(beforeMesh, afterMesh);
```

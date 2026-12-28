import { activeUses, createRandom, qualityOf, worldScale } from './core.mjs';

export const META = {
  id: 'camera-fx',
  params: {
    duration: { type: 'number', min: 0.06, max: 2, default: 0.52 },
    kick: { type: 'number', min: 0, max: 0.8, default: 0.16 },
    yaw: { type: 'number', min: -180, max: 180, default: -25 },
    lift: { type: 'number', min: -1, max: 1, default: 0.25 },
    shake: { type: 'number', min: 0, max: 5, default: 1.65 },
    frequency: { type: 'number', min: 2, max: 22, default: 9 },
    fov: { type: 'number', min: -12, max: 12, default: 3.5 },
  },
};

const RAD = Math.PI / 180;
const ZERO = Object.freeze({ drawCalls: 0, triangles: 0, particles: 0, lights: 0 });

// Every instance on one camera shares a rig, so overlapping kicks lift off together in any order.
const rigs = new WeakMap();
function rigOf(THREE, camera) {
  let rig = rigs.get(camera);
  if (rig) return rig;
  const kicks = new Map();
  const basePosition = new THREE.Vector3(), appliedPosition = new THREE.Vector3(), offset = new THREE.Vector3();
  const baseRotation = new THREE.Quaternion(), appliedRotation = new THREE.Quaternion(), delta = new THREE.Quaternion();
  const angles = new THREE.Euler(0, 0, 0, 'YXZ');
  let baseFov, appliedFov, moved = false, rotated = false, zoomed = false;
  rig = {
    kicks,
    get applied() { return moved || rotated || zoomed; },
    lift() {
      // Restore only the channels still owned by this sample; do not overwrite a new authored pose.
      if (moved && camera.position.equals(appliedPosition)) camera.position.copy(basePosition);
      if (rotated && camera.quaternion.equals(appliedRotation)) camera.quaternion.copy(baseRotation);
      if (zoomed && camera.fov === appliedFov) {
        camera.fov = baseFov;
        camera.updateProjectionMatrix();
      }
      moved = rotated = zoomed = false;
    },
    put() {
      let x = 0, y = 0, z = 0, pitch = 0, yaw = 0, roll = 0, fov = 0;
      for (const kick of kicks.values()) {
        x += kick.x; y += kick.y; z += kick.z;
        pitch += kick.pitch; yaw += kick.yaw; roll += kick.roll;
        fov += kick.fov;
      }
      if (x || y || z) {
        basePosition.copy(camera.position);
        appliedPosition.copy(camera.position.add(offset.set(x, y, z).applyQuaternion(camera.quaternion)));
        moved = true;
      }
      if (pitch || yaw || roll) {
        baseRotation.copy(camera.quaternion);
        camera.quaternion.multiply(delta.setFromEuler(angles.set(pitch, yaw, roll)));
        appliedRotation.copy(camera.quaternion);
        rotated = true;
      }
      if (camera.isPerspectiveCamera && fov) {
        baseFov = camera.fov;
        appliedFov = camera.fov = THREE.MathUtils.clamp(baseFov + fov, 1, 179);
        camera.updateProjectionMatrix();
        zoomed = true;
      }
    },
  };
  rigs.set(camera, rig);
  return rig;
}

export function createCameraFx(THREE, camera, { quality = 'desktop', seed = 1, maxActive = 4, reducedMotion = false, parent } = {}) {
  qualityOf(quality);
  if (!camera?.isCamera) throw new TypeError('camera-fx needs a Three.js camera');
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('camera-fx maxActive must be in [1, 8]');
  const rig = rigOf(THREE, camera), key = {}, offset = new THREE.Vector3();
  const { clamp } = THREE.MathUtils;
  let disposed = false;

  function clear() {
    const others = rig.applied;
    rig.lift();
    rig.kicks.delete(key);
    if (others) rig.put();
  }

  return {
    draw(cues, position) {
      if (disposed) return;
      rig.lift();
      rig.kicks.delete(key);
      const uses = activeUses(META, cues, position, maxActive);
      if (!uses.length) { rig.put(); return; }
      let x = 0, y = 0, z = 0, pitch = 0, yaw = 0, roll = 0, fov = 0;
      for (const { params: p, age, index } of uses) {
        const rise = Math.min(0.018, p.duration * 0.18);
        const t = Math.min(1, age / rise);
        const after = Math.max(0, age - rise);
        const end = Math.min(1, (p.duration - age) / (p.duration * 0.22));
        const decay = end * end * Math.exp(-after / Math.min(0.042, p.duration * 0.20));
        const impulse = t * t * (3 - 2 * t) * decay;
        const amount = p.kick * impulse * (reducedMotion ? 0.35 : 1);
        const heading = p.yaw * RAD;
        const horizontal = amount / Math.hypot(1, p.lift);
        x += horizontal * Math.sin(heading);
        y += horizontal * p.lift;
        z += horizontal * Math.cos(heading);
        if (reducedMotion) continue;
        const random = createRandom(seed ^ Math.imul(index + 1, 0x85ebca6b));
        const phase = random() * Math.PI * 2;
        const oscillation = age * p.frequency * Math.PI * 2;
        const angle = p.shake * impulse * RAD * (quality === 'mobile' ? 0.64 : 0.85);
        pitch += angle * (0.74 + 0.26 * Math.cos(oscillation + phase));
        yaw += angle * (0.29 * Math.sin(heading) + 0.16 * Math.sin(oscillation + phase));
        roll += angle * 0.13 * Math.cos(oscillation + phase);
        fov += p.fov * impulse * Math.exp(-after * 14);
      }
      parent?.updateWorldMatrix(true, false);
      const unit = parent ? worldScale(parent) : 1, limit = 5 * RAD;
      offset.set(x, y, z).clampLength(0, 0.8).multiplyScalar(unit);
      rig.kicks.set(key, { x: offset.x, y: offset.y, z: offset.z,
        pitch: clamp(pitch, -limit, limit), yaw: clamp(yaw, -limit, limit), roll: clamp(roll, -limit, limit),
        fov: clamp(fov, -12, 12) });
      rig.put();
    },
    // Hands the host its own pose back; the next draw of any skill on this camera kicks again.
    restore() { rig.lift(); },
    clear,
    dispose() { if (!disposed) clear(); disposed = true; },
    stats() { return ZERO; },
  };
}

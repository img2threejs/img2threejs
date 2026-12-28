import { activeUses, createRandom, qualityOf } from './core.mjs';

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

export function createCameraFx(THREE, camera, { quality = 'desktop', seed = 1, maxActive = 4, reducedMotion = false } = {}) {
  qualityOf(quality);
  if (!camera?.isCamera) throw new TypeError('camera-fx needs a Three.js camera');
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('camera-fx maxActive must be in [1, 8]');
  const basePosition = new THREE.Vector3(), appliedPosition = new THREE.Vector3(), offset = new THREE.Vector3();
  const baseRotation = new THREE.Quaternion(), appliedRotation = new THREE.Quaternion(), delta = new THREE.Quaternion();
  const angles = new THREE.Euler(0, 0, 0, 'YXZ');
  let baseFov, appliedFov, moved = false, rotated = false, zoomed = false, disposed = false;

  function restore() {
    // Restore only the channels still owned by this sample; do not overwrite a new authored pose.
    if (moved && camera.position.equals(appliedPosition)) camera.position.copy(basePosition);
    if (rotated && camera.quaternion.equals(appliedRotation)) camera.quaternion.copy(baseRotation);
    if (zoomed && camera.fov === appliedFov) {
      camera.fov = baseFov;
      camera.updateProjectionMatrix();
    }
    moved = rotated = zoomed = false;
  }

  return {
    draw(cues, position) {
      if (disposed) return;
      restore();
      const uses = activeUses(META, cues, position, maxActive);
      if (!uses.length) return;
      let x = 0, y = 0, z = 0, pitch = 0, yaw = 0, roll = 0, fov = 0;
      for (const { params: p, age, index } of uses) {
        const u = age / p.duration;
        const attack = 1 - Math.exp(-age * 225);
        const fall = (1 - u) ** 2 * Math.exp(-3 * u) * attack;
        const amount = p.kick * fall * (reducedMotion ? 0.35 : 1);
        const heading = p.yaw * RAD;
        const horizontal = amount / Math.hypot(1, p.lift);
        x += horizontal * Math.sin(heading);
        y += horizontal * p.lift;
        z += horizontal * Math.cos(heading);
        if (reducedMotion) continue;
        const random = createRandom(seed ^ Math.imul(index + 1, 0x85ebca6b));
        const phase = random() * Math.PI * 2;
        const oscillation = age * p.frequency * Math.PI * 2;
        const angle = p.shake * fall * RAD * (quality === 'mobile' ? 0.75 : 1);
        pitch += angle * (Math.cos(oscillation + phase) * 0.78 + Math.sin(oscillation * 1.61 - phase) * 0.22);
        yaw += angle * 0.68 * Math.sin(oscillation * 0.83 + phase);
        roll += angle * 0.42 * Math.cos(oscillation * 1.17 + 2 * phase);
        fov += p.fov * fall * (1 - u);
      }
      if (x || y || z) {
        basePosition.copy(camera.position);
        offset.set(x, y, z).clampLength(0, 0.8).applyQuaternion(camera.quaternion);
        appliedPosition.copy(camera.position.add(offset));
        moved = true;
      }
      if (pitch || yaw || roll) {
        baseRotation.copy(camera.quaternion);
        const limit = 5 * RAD;
        angles.set(THREE.MathUtils.clamp(pitch, -limit, limit), THREE.MathUtils.clamp(yaw, -limit, limit),
          THREE.MathUtils.clamp(roll, -limit, limit));
        camera.quaternion.multiply(delta.setFromEuler(angles));
        appliedRotation.copy(camera.quaternion);
        rotated = true;
      }
      if (camera.isPerspectiveCamera && fov) {
        baseFov = camera.fov;
        appliedFov = camera.fov = THREE.MathUtils.clamp(baseFov + THREE.MathUtils.clamp(fov, -12, 12), 1, 179);
        camera.updateProjectionMatrix();
        zoomed = true;
      }
    },
    restore,
    clear: restore,
    dispose() { restore(); disposed = true; },
    stats() { return ZERO; },
  };
}

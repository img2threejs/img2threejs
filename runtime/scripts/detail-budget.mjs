// Single-pass triangle accounting for ordinary WebGL Mesh draws, before camera filtering.
export function countSubmittedTriangles(root) {
  let total = 0;
  root.traverseVisible(object => {
    if (!object.isMesh || object.isBatchedMesh) return;
    const { geometry, material } = object;
    if (!geometry?.isBufferGeometry || geometry.isInstancedBufferGeometry) return;
    const available = geometry.index?.count ?? geometry.attributes.position?.count ?? 0;
    const { start, count } = geometry.drawRange;
    const lo = Math.max(0, start);
    const hi = Math.min(available, start + count);
    if (!(hi > lo)) return;
    const instances = object.isInstancedMesh ? object.count : 1;
    if (Array.isArray(material)) {
      for (const group of geometry.groups) {
        const entry = material[group.materialIndex];
        if (!entry?.visible || entry.wireframe) continue;
        const length = Math.min(hi, group.start + group.count) - Math.max(lo, group.start);
        if (length >= 3) total += Math.floor(length / 3) * instances;
      }
    } else if (material?.visible && !material.wireframe) {
      total += Math.floor((hi - lo) / 3) * instances;
    }
  });
  return total;
}

const controllers = new WeakSet();

function plainGeometry(geometry) {
  return geometry?.isBufferGeometry && !geometry.isInstancedBufferGeometry &&
    geometry.groups.length === 0 && geometry.drawRange.start === 0 && geometry.drawRange.count === Infinity &&
    Object.keys(geometry.morphAttributes).length === 0 && geometry.attributes.position?.itemSize === 3;
}

function plainMesh(mesh) {
  return mesh.isMesh && !mesh.isSkinnedMesh && !mesh.isInstancedMesh && !mesh.isBatchedMesh &&
    !Array.isArray(mesh.material) && plainGeometry(mesh.geometry);
}

function triangleCount(geometry) {
  return (geometry.index?.count ?? geometry.attributes.position.count) / 3;
}

function compatibleAttributes(original, alternate) {
  const keys = Object.keys(original.attributes);
  return keys.length === Object.keys(alternate.attributes).length && keys.every(key => {
    const a = original.attributes[key], b = alternate.attributes[key];
    return b && a.itemSize === b.itemSize && a.normalized === b.normalized &&
      a.array?.constructor === b.array?.constructor && a.isFloat16BufferAttribute === b.isFloat16BufferAttribute &&
      a.gpuType === b.gpuType;
  });
}

function supportedAttributes(geometry) {
  const vertices = geometry.attributes.position.count;
  return Object.values(geometry.attributes).every(attribute =>
    attribute.isBufferAttribute && !attribute.isInstancedBufferAttribute && attribute.count === vertices);
}

function validBuffers(geometry) {
  if (!Object.values(geometry.attributes).every(attribute => attribute.array.every(Number.isFinite))) return false;
  const { index } = geometry;
  if (!index) return true;
  const { array } = index;
  return index.itemSize === 1 && !index.normalized &&
    (array instanceof Uint8Array || array instanceof Uint16Array || array instanceof Uint32Array) &&
    array.every(value => value < geometry.attributes.position.count);
}

export function createDetailBudget(THREE, mesh, {
  nearPixels, hysteresis = 0.2, segments, maxTriangles, build,
}) {
  if (!Number.isFinite(nearPixels) || nearPixels <= 0 || !Number.isFinite(hysteresis) || hysteresis < 0 || hysteresis >= 1 ||
      !Number.isSafeInteger(segments) || segments < 1 || segments > 256 ||
      !Number.isSafeInteger(maxTriangles) || maxTriangles < 1 || typeof build !== 'function') {
    throw new RangeError('Expected positive nearPixels/maxTriangles, hysteresis in [0, 1), segments in [1, 256] and a build factory');
  }
  if (controllers.has(mesh)) throw new Error('Mesh already has a detail budget');
  controllers.add(mesh);

  const original = mesh.geometry;
  const supported = plainMesh(mesh) && supportedAttributes(original) &&
    Number.isInteger(triangleCount(original)) && triangleCount(original) > 0;
  const bounds = supported ? new THREE.Box3().setFromBufferAttribute(original.attributes.position) : null;
  const point = bounds && new THREE.Vector3();
  const viewFromMesh = bounds && new THREE.Matrix4();
  const reduceAt = nearPixels * (1 - hysteresis);
  let reason = supported ? null : 'unsupported-topology';
  let reduced = null;
  let disposed = false;

  function projectedSize(camera, width, height) {
    if ((!camera?.isPerspectiveCamera && !camera?.isOrthographicCamera) || camera.isArrayCamera || bounds.isEmpty() ||
        !Number.isFinite(width) || width <= 0 || !Number.isFinite(height) || height <= 0) return Infinity;
    camera.updateWorldMatrix(true, false);
    mesh.updateWorldMatrix(true, false);
    viewFromMesh.multiplyMatrices(camera.matrixWorldInverse, mesh.matrixWorld);
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (let corner = 0; corner < 8; corner++) {
      point.set(corner & 1 ? bounds.max.x : bounds.min.x, corner & 2 ? bounds.max.y : bounds.min.y,
        corner & 4 ? bounds.max.z : bounds.min.z).applyMatrix4(viewFromMesh);
      if (!Number.isFinite(point.z) || point.z >= -camera.near) return Infinity;
      point.applyMatrix4(camera.projectionMatrix);
      x0 = Math.min(x0, point.x);
      x1 = Math.max(x1, point.x);
      y0 = Math.min(y0, point.y);
      y1 = Math.max(y1, point.y);
    }
    const pixels = Math.max((x1 - x0) * width, (y1 - y0) * height) / 2;
    return Number.isFinite(pixels) && pixels > 0 ? pixels : Infinity;
  }

  function buildReduced() {
    let candidate;
    try {
      candidate = build(segments);
    } catch {
      reason = 'factory-error';
      return;
    }
    if (candidate === original || candidate === mesh.geometry) {
      reason = 'original-geometry';
      return;
    }
    if (!plainGeometry(candidate) || !supportedAttributes(candidate)) reason = 'invalid-geometry';
    else {
      const triangles = triangleCount(candidate);
      if (!Number.isInteger(triangles) || triangles < 1) reason = 'invalid-geometry';
      else if (triangles > maxTriangles || candidate.attributes.position.count > 3 * maxTriangles) reason = 'over-budget';
      else if (triangles >= triangleCount(original)) reason = 'not-lighter';
      else if (!compatibleAttributes(original, candidate)) reason = 'incompatible-attributes';
      else if (!validBuffers(candidate)) reason = 'invalid-geometry';
    }
    if (reason) {
      if (candidate?.isBufferGeometry) candidate.dispose();
    } else reduced = candidate;
  }

  return {
    get reason() { return reason; },
    update(camera, { width, height } = {}) {
      if (disposed) return 'disposed';
      if (mesh.geometry !== original && mesh.geometry !== reduced) return 'external';
      if (reason) return 'original';
      const pixels = projectedSize(camera, width, height);
      if (mesh.geometry === reduced) {
        if (pixels >= nearPixels) mesh.geometry = original;
      } else if (pixels < nearPixels && pixels <= reduceAt) {
        if (!reduced) {
          buildReduced();
          if (disposed) {
            reduced?.dispose();
            reduced = null;
            return 'disposed';
          }
        }
        if (mesh.geometry !== original) return 'external';
        if (reduced) mesh.geometry = reduced;
      }
      return reduced && mesh.geometry === reduced ? 'reduced' : 'original';
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      controllers.delete(mesh);
      if (reduced) {
        if (mesh.geometry === reduced) mesh.geometry = original;
        reduced.dispose();
        reduced = null;
      }
    },
  };
}

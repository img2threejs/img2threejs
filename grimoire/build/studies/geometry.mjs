import * as THREE from 'three';

const outline = points => points.map(([x, y]) => new THREE.Vector2(x, y));

export function lathe({ points, segments }) {
  return new THREE.LatheGeometry(outline(points), segments);
}

export function plate({ points, holes, depth }) {
  const shape = new THREE.Shape(outline(points));
  shape.holes = holes.map(loop => new THREE.Path(outline(loop)));
  return new THREE.ExtrudeGeometry(shape, { depth, steps: 1, bevelEnabled: false });
}

export function grip({ id, count, instanceScale, placement }, material) {
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), material, count);
  mesh.name = id;
  const axis = new THREE.Vector3(0, 1, 0);
  const position = new THREE.Vector3();
  const rotation = new THREE.Quaternion();
  const scale = new THREE.Vector3(...instanceScale);
  const matrix = new THREE.Matrix4();
  // The spec stores the pitch diameter. +Y rotation takes +X toward -Z.
  const pitch = placement.radius / 2;
  const phase = THREE.MathUtils.degToRad(placement.startAngleDeg);
  for (let i = 0; i < count; i++) {
    const angle = phase + i * 2 * Math.PI / count;
    position.set(pitch * Math.cos(angle), 0, -pitch * Math.sin(angle));
    rotation.setFromAxisAngle(axis, angle);
    mesh.setMatrixAt(i, matrix.compose(position, rotation, scale));
  }
  mesh.instanceMatrix.needsUpdate = true;
  return mesh;
}

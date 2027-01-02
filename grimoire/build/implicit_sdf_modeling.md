# Implicit SDF Modeling

This is WS1. It gives the generator a code-side implicit surface path for shapes
that need one welded organic body instead of a stack of separate primitives.

Use it when the reference calls for smooth unions, blended limbs, soft transitions,
or another form that breaks down if you keep stacking boxes and capsules.

## What the spec carries

The spec uses `component.topologyClass: "implicit"` together with
`geometryDescriptor.sdf`.

With any other `topologyClass`, `continuous-sculpt` included, or with none, the component would be
built as its plain `primitive`. Validation refuses an `sdf` there.

A torso, a head and two arms as one body:

```json
{
  "primitives": [
    { "id": "torso", "type": "capsule", "radius": 0.28, "height": 1.1 },
    { "id": "head", "type": "sphere", "center": [0, 1.05, 0], "radius": 0.3 },
    { "id": "arm-l", "type": "capsule", "center": [0.34, 0.15, 0], "radius": 0.1, "height": 0.7 },
    { "id": "arm-r", "type": "capsule", "center": [-0.34, 0.15, 0], "radius": 0.1, "height": 0.7 }
  ],
  "operations": [
    { "type": "smooth-union", "left": "torso", "right": "head", "radius": 0.12, "id": "with-head" },
    { "type": "smooth-union", "left": "with-head", "right": "arm-l", "radius": 0.06, "id": "with-arm-l" },
    { "type": "smooth-union", "left": "with-arm-l", "right": "arm-r", "radius": 0.06, "id": "body" }
  ],
  "resolution": 48,
  "bounds": { "min": [-0.7, -1.1, -0.6], "max": [0.7, 1.6, 0.6] }
}
```

Supported primitives are `sphere`, `capsule`, `box`, `cone`, and `ellipsoid`.
Supported operations are `smooth-union`, `subtract`, and `intersect`.

## Chain the operations

The mesh is the result of the last operation, so each operation takes the result of the one before it,
as in the example. An operation does not change its inputs: `torso` + `arm-l` followed by `torso` +
`arm-r` gives a torso with the right arm only, and two holes cut one after the other from `torso` leave
only the second. Cut the second hole from the result of the first.

An operation without an `id` (or `output`) is called `operation-<index>`, counted from 0. Two groups
that share no primitive can be joined by a final `smooth-union`. Do not join two versions of the same
body that way: it fills the holes cut from each and makes the body thicker, and validation cannot tell.
Validation lists every primitive and every result that the last operation does not use.

Without `operations` the primitives are joined as they are, with no blend at the seams.

## Limits

- `primitives` must be non-empty and stay at or below 64 entries.
- `operations` is optional, but when present it stays at or below 128 entries.
- `resolution` must stay between 4 and 64.
- Optional bounds, when present, must have ordered `min` and `max` vectors.

## Generator behavior

The generator samples the SDF, polygonizes it, and recomputes normals on the
resulting geometry. The output is still procedural code, not an imported mesh.

The emitted geometry keeps the default pipeline unchanged when no SDF block is
present. Subdivision is not available on the emitted `implicit sdf` path.

## Validation rules

- `geometryDescriptor.sdf` must be structurally valid before codegen.
- `sdf` and `visualHull` cannot live on the same component.
- `sdf` and `subdivide` cannot be combined for the implicit path.
- Primitive and operation ids must stay unique.

## Acceptance criteria

- A torso plus limb fixture emits one welded geometry with continuous normals.
- Default object-only specs stay byte-identical.
- Forge unit tests pass and the showcase TypeScript smoke stays clean.

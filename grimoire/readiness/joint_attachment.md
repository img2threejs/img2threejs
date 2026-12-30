# Attachment And Joint Correctness

Use this reference when an object has child parts attached to a parent: branches, limbs, handles, legs, horns, wings, cables, tubes, sockets, panels, hinged parts, or decorative appendages.

## Problem

Detached or floating child parts usually come from treating a child component as a free mesh with only `position`, `rotation`, and `scale`. For attached parts, that is not enough. The reconstruction must know where the child starts, where it ends, what parent socket it connects to, and how much it overlaps or embeds into the parent.

## Attachment Contract

Every child appendage, connector, limb, branch, tube, handle, leg, horn, wing, cable, or hinged part should define:

- `parent`: parent component id.
- `attachment.parentId`: same semantic parent id.
- `attachment.parentSocket`: named socket or contact region on the parent.
- `attachment.localStart`: child root point in parent-local coordinates.
- `attachment.localEnd`: child tip/end point in parent-local coordinates.
- `attachment.baseRadius` and `attachment.endRadius` when the child is tube/limb/branch-like.
- `attachment.embedDepth` or `attachment.overlap`: how far the child penetrates or blends into the parent.
- `attachment.contactType`: `embedded`, `socket`, `overlap`, `hinge`, `surface-contact`, or `glued`.
- `attachment.gapTolerance`: maximum acceptable visible gap.
- `attachment.evidenceRefs`: image regions that justify this attachment.

If the attachment point cannot be inferred from the image, record that as `request-input` or lower the fidelity target. Do not silently place the part in mid-air.

## Generator Rule

For endpoint-based parts, place the pivot group at `localStart`, generate the visible mesh from `localStart` to `localEnd`, and orient the mesh along that direction. Do not center the mesh at an arbitrary transform position.

## Hinges: Turning About An Edge

An authored `transform` can only turn a part about its own centre (or its `localStart`, for
endpoint-based parts). When a part turns about an edge, such as a lid, door, book cover or carton
panel, give it a `hinge`:

```json
"hinge": { "axisStart": [-1, -1.5, 0], "axisEnd": [-1, 1.5, 0], "restAngleDeg": 0 }
```

- `axisStart` and `axisEnd` are two points on the crease in the **parent's frame**, the same frame
  as the part's own `transform.position` and `attachment.localStart`. That frame's origin is the
  parent's pivot (its centre, for most primitives) and it turns with the parent's `rotation`.
- `transform` keeps its usual meaning and describes the part at fold angle 0. Adding a hinge at
  angle 0 moves nothing, so author the closed pose first and then add the crease.
- `restAngleDeg` is the fold angle the factory is built at. It is optional and defaults to 0.
- Positive angles follow the right-hand rule along `axisStart` to `axisEnd`. Swap the two points to
  reverse the direction.
- A child of a hinged part is authored in that part's frame as usual, with no allowance for the
  fold. It swings with the part, and its own hinge adds to the parent's: back, then spine, then cover.

To fold at runtime, set the absolute angle in radians on the hinge node, about its local Y:

```ts
const { hinges } = model.userData.sculptRuntime;
hinges.cover.rotation.y = -Math.PI / 2;
```

`nodes[id]` still holds the part's authored transform and still turns it about its own pivot, so do
not use it to fold. `hinges` is present only when the spec declares a hinge. `actionProfile.pivot`
is metadata and moves nothing.

On the character track, a hinge on a part that has a rig bone, or on an ancestor of one, is
refused: skinned meshes follow bones, not component pivots. Rotate the bone instead.

A hinge says nothing about collision. A fold can be clear at both ends and still pass through
another part in between, so check intermediate angles. `standProud` is pushed out once, in the pose at
`restAngleDeg`; if the part folds afterwards, check that it still clears its target.

## Screenshot Review

During `structural-pass` and `form-refinement`, inspect:

1. Are child roots visibly touching, overlapping, or embedded into the parent?
2. Are there floating joints or air gaps at branch roots, handles, limbs, legs, tubes, or connectors?
3. Does the child pivot sit at the semantic joint rather than at the center of the mesh?
4. Does deformation/bending originate from the joint/root?
5. Are parent sockets and child roots still aligned after rotation, scale, and animation?

If floating joints are visible, choose `refine-spec` when attachment data is missing, or `refine-code` when the spec has correct attachment data but the generated mesh does not use it.

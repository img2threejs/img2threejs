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
- `attachment.baseRadius` and `attachment.endRadius` when the child is tube/limb/branch-like. They take
  precedence over `dimensions`; see [Size Of A Straight Part](#size-of-a-straight-part).
- `attachment.embedDepth` or `attachment.overlap`: how far the child penetrates or blends into the parent.
- `attachment.contactType`: `embedded`, `socket`, `overlap`, `hinge`, `surface-contact`, or `glued`.
- `attachment.gapTolerance`: maximum acceptable visible gap.
- `attachment.evidenceRefs`: image regions that justify this attachment.

If the attachment point cannot be inferred from the image, record that as `request-input` or lower the fidelity target. Do not silently place the part in mid-air.

## Generator Rule

For endpoint-based parts, place the pivot group at `localStart`, generate the visible mesh from `localStart` to `localEnd`, and orient the mesh along that direction. Do not center the mesh at an arbitrary transform position.

Endpoint-based parts are an attached `cylinder`, `cone` or `capsule`, and a `tube` or `curve-sweep` without
its own path. The endpoints also turn the part, so leave `transform.rotation` at `[0, 0, 0]`: it is applied
on top, to pose the part about `localStart`. A wheel on a Z axle needs `localStart` and `localEnd` one tyre
width apart along Z and no rotation.

## Size Of A Straight Part

The length is always the distance from `localStart` to `localEnd`. Put the two points at the part's own two
ends, not at the ends of the row or the edge it sits on. The thickness comes from the first of these that is given:

1. `attachment.baseRadius`. Without `endRadius` the part then tapers to 55% of it, so give both for an even rod.
2. `dimensions`, for a `cylinder`, `cone` or `capsule`: `radius`, or `width` and `depth` across the part with
   `height` along it. This is the form to write. When it does not fit the endpoints and another one does, that
   is used: the box that a round part fills in the parent's frame, or the length in `width`, `depth` or
   `length`. A section with two different sizes keeps its `width` along the parent's X when the part stands or
   hangs; lying diagonally it has no defined roll, so use a `box` with a rotation there. Without `endRadius` a cylinder or capsule stays even and a cone
   ends in a point.
3. Neither, or the 1, 1, 1 of a new spec: a radius of 0.06 that tapers to 55%. This is also what a `tube` or
   `curve-sweep` without a path gets, whatever its `dimensions`.

`transform.scale` does not size such a part, a radius is never below 0.005 (0.003 at the far end), and an
attached capsule has flat ends. The validator warns when the endpoints are more than 25% (or the
contact depth, if that is more) away from the declared length, when the sizes do not tell the thickness, and when `transform.rotation`
repeats the turn that the endpoints already make.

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

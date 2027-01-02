"""Bind a weapon's local sculpt sockets to reference-aware direction. No image inference here."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from forge.vfx._io import number, only_fields, protect_inputs, read_json, require, run, text, write_json
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_shared"))
from console import use_utf8_output  # noqa: E402

IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*\Z")
CLAIMS = ("class", "massFeel", "strikingPart", "grip")


def identifier(value) -> bool:
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def claim(value, field: str, sources=("observed", "inferred")) -> dict:
    require(isinstance(value, dict) and text(value.get("value"))
            and value.get("source") in sources and text(value.get("evidence")),
            f"{field}: expected value, source ({'/'.join(sources)}) and image/evidence locator")
    only_fields(value, {"value", "source", "evidence"}, field)
    return {key: value[key] for key in ("value", "source", "evidence")}


def vector(value) -> bool:
    return isinstance(value, list) and len(value) == 3 and all(map(number, value))


def make_brief(spec: dict, request: str, observations: dict) -> dict:
    require(text(request), "request: pass the user's nonempty request")
    only_fields(observations, {*CLAIMS, "motifs", "bindings", "requiredSockets"}, "observations")
    components = spec.get("componentTree")
    require(isinstance(components, list) and components and all(isinstance(c, dict) for c in components),
            "sculpt spec: expected nonempty componentTree")
    sockets = {}
    component_ids, declared_anchors = set(), set()
    roles = {"strike": ("strike", "striking", "striking-face", "impact", "head", "blade", "edge", "tip"),
             "grip": ("grip", "handle", "haft", "hilt")}
    parts = {}
    automatic_anchors = {}
    for component in components:
        component_id = component.get("id")
        profile = component.get("actionProfile") or {}
        require(identifier(component_id) and isinstance(profile, dict), "sculpt spec: invalid component id or actionProfile")
        component_ids.add(component_id)
        for purpose, names in roles.items():
            if any(component.get(field) in names for field in ("role", "id")) or profile.get("animationRole") in names:
                parts.setdefault(purpose, component_id)
        rows = profile.get("sockets", [])
        require(isinstance(rows, list) and all(isinstance(row, dict) for row in rows),
                f"{component_id}: expected actionProfile.sockets array")
        for socket in rows:
            socket_id = socket.get("id")
            position = socket.get("localPosition", socket.get("position"))
            anchor = f"{component_id}:{socket_id}"
            require(identifier(socket_id) and anchor not in declared_anchors, f"{anchor}: invalid or duplicate socket id")
            declared_anchors.add(anchor)
            # A name without a local transform cannot be inventoried as a resolved mount.
            if not vector(position):
                continue
            sockets[anchor] = {"component": component_id, "id": socket_id, "localPosition": position,
                               "source": "sculpt-spec"}
            for purpose, names in roles.items():
                if purpose not in automatic_anchors and (socket_id in names or socket.get("role") in names):
                    parts[purpose] = component_id
                    automatic_anchors[purpose] = anchor

    assessment = spec.get("preSpecAssessment") or {}
    object_class = assessment.get("objectClass") if isinstance(assessment, dict) else None
    classification = object_class.get("primaryType") if isinstance(object_class, dict) else None
    fields = {"class": {"value": classification, "source": "inferred",
                        "evidence": "sculpt spec preSpecAssessment.objectClass.primaryType"}}
    if not text(classification) or classification == "unassessed":
        fields["class"] = {"value": "unknown", "source": "unknown", "evidence": "No class in the sculpt assessment"}
    fields["massFeel"] = {"value": "unknown", "source": "unknown", "evidence": "Inspect mass distribution in the reference"}
    for field, role in (("strikingPart", "strike"), ("grip", "grip")):
        fields[field] = ({"value": parts[role], "source": "inferred", "evidence": "sculpt component role or socket"}
                         if role in parts else {"value": "unknown", "source": "unknown", "evidence": "No matching sculpt role"})
    for field in CLAIMS:
        if field in observations:
            value = observations[field]
            if field == "massFeel":
                require(isinstance(value, dict) and value.get("source") == "inferred",
                        'massFeel: physical weight is inferred; use "source": "inferred" and cite the visible evidence')
            fields[field] = claim(value, field)

    motifs = observations.get("motifs", [])
    require(isinstance(motifs, list), "motifs: expected an array of sourced observations")
    motifs = [claim(row, "motifs[]") for row in motifs]
    materials = []
    material_rows = spec.get("materials", [])
    require(isinstance(material_rows, list), "materials: expected a sculpt material array")
    for row in material_rows:
        require(isinstance(row, dict) and identifier(row.get("id")), "materials: each sculpt material needs an id")
        materials.append({**{key: row[key] for key in ("id", "name", "type", "baseColor") if key in row},
                          "source": "inferred", "evidence": "sculpt material, not a measured reference finish"})

    bindings = observations.get("bindings", {})
    require(isinstance(bindings, dict) and set(bindings) <= set(roles), "bindings: expected grip and/or strike")

    def check_anchor(anchor, label):
        parts = anchor.split(":") if isinstance(anchor, str) else []
        require(len(parts) == 2 and all(map(identifier, parts)), f"{label}: expected component-id:socket-id")
        require(parts[0] in component_ids, f"{label}: component {parts[0]!r} is not in componentTree")

    for purpose, anchor in bindings.items():
        check_anchor(anchor, f"bindings.{purpose}")
    bindings = dict(bindings)
    required = observations.get("requiredSockets", {})
    require(isinstance(required, dict), "requiredSockets: expected qualified anchor to purpose map")
    for anchor, purpose in required.items():
        check_anchor(anchor, f"requiredSockets.{anchor}")
        require(text(purpose), f"requiredSockets.{anchor}: describe why this socket is needed")
    required = dict(required)
    for purpose, description in (("grip", "Place a pivot/FX socket on the handhold"),
                                 ("strike", "Place a socket on the actual striking face or edge")):
        anchor = bindings.get(purpose, automatic_anchors.get(purpose))
        if anchor is None:
            anchor = f"{parts[purpose]}:{purpose}" if purpose in parts else purpose
        if anchor not in sockets:
            required.setdefault(anchor, description)
        bindings[purpose] = anchor
    tasks = [{"anchor": anchor, "purpose": purpose} for anchor, purpose in required.items() if anchor not in sockets]

    return {"version": 1, "request": request, **fields, "motifs": motifs, "materials": materials,
            "sockets": sockets, "bindings": bindings, "socketTasks": tasks}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("--request", required=True)
    parser.add_argument("--evidence", type=Path, help="optional local visual observations JSON")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    protect_inputs([args.out], [args.spec, args.evidence])
    result = make_brief(read_json(args.spec), args.request, read_json(args.evidence) if args.evidence else {})
    write_json(args.out, result)
    print(f"wrote {args.out} ({len(result['socketTasks'])} unresolved socket tasks)")
    return 0


if __name__ == "__main__":
    use_utf8_output()
    raise SystemExit(run(main))

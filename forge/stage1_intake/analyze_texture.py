#!/usr/bin/env python3
"""Reference texture analysis → finishClass + PBR recipe (Plan 1.3 texture upgrade).

Pure stdlib. Classifies a reference crop's *finish* from image statistics and emits a
material recipe (MeshPhysicalMaterial scalars + palette + procedural hints) that
`generate_threejs_factory.py`'s procedural texture generator consumes. This replaces the
per-object hand-crafting of albedo/roughness maps with a repeatable analysis→recipe step.

finishClass ∈ { gem-metal, gemstone, painted-metal, worn-composite, brushed-steel, plastic }
Recipe scalars grounded in grimoire/build/threejs_texture_reference.md (notebooklm/three.js docs).

Every one of those is a metal, a coating, a polymer or a crystal. Cloth, leather, wood and the like
have no class here, and the nearest match is not an answer: matte wool read as painted metal lost its
roughness of 0.92 to 0.5. A material known to be one of those is refused and its spec left untouched.

CLI:  analyze_texture.py <crop.png> [--json] [--family FAMILY]
API:  analyze(path) -> dict
"""
from __future__ import annotations

import argparse
import colorsys
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_pbr_evidence import build_foreground_mask, load_image, review_mask  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_shared"))
from console import use_utf8_output  # noqa: E402

# MeshPhysicalMaterial scalar presets per finish (see grimoire threejs_texture_reference.md)
RECIPES: dict[str, dict[str, Any]] = {
    "gem-metal":      {"metalness": 0.75, "roughness": 0.14, "clearcoat": 0.60, "clearcoatRoughness": 0.06, "transmission": 0.0, "ior": 1.5,  "envMapIntensity": 1.3, "anisotropy": 0.0, "procedural": "gradient-smoke"},
    # candy-coat: anodized / PVD / pigment-dominant doppler coat. Dielectric-led (low metalness) +
    # clearcoat + trimmed envMapIntensity so the environment reflection can't steal the hue — the
    # exact counter-recipe that fixed the M9 Doppler blue-wash (grimoire/feedback/shading_realism.md).
    "candy-coat":     {"metalness": 0.35, "roughness": 0.18, "clearcoat": 0.60, "clearcoatRoughness": 0.15, "transmission": 0.0, "ior": 1.5,  "envMapIntensity": 0.7, "anisotropy": 0.0, "procedural": "gradient-smoke"},
    "gemstone":       {"metalness": 0.0,  "roughness": 0.05, "clearcoat": 1.00, "clearcoatRoughness": 0.0,  "transmission": 0.9, "ior": 1.54, "envMapIntensity": 1.0, "anisotropy": 0.0, "procedural": "gradient-smoke"},
    "painted-metal":  {"metalness": 0.0,  "roughness": 0.5,  "clearcoat": 1.00, "clearcoatRoughness": 0.05, "transmission": 0.0, "ior": 1.5,  "envMapIntensity": 1.0, "anisotropy": 0.0, "procedural": "flat-clearcoat"},
    "worn-composite": {"metalness": 0.0,  "roughness": 0.9,  "clearcoat": 0.0,  "clearcoatRoughness": 0.0,  "transmission": 0.0, "ior": 1.5,  "envMapIntensity": 0.5, "anisotropy": 0.0, "procedural": "mottle"},
    "brushed-steel":  {"metalness": 1.0,  "roughness": 0.35, "clearcoat": 0.0,  "clearcoatRoughness": 0.0,  "transmission": 0.0, "ior": 1.5,  "envMapIntensity": 1.0, "anisotropy": 1.0, "procedural": "brushed"},
    "plastic":        {"metalness": 0.05, "roughness": 0.6,  "clearcoat": 0.2,  "clearcoatRoughness": 0.3,  "transmission": 0.0, "ior": 1.5,  "envMapIntensity": 0.7, "anisotropy": 0.0, "procedural": "flat-clearcoat"},
}

# Recipe scalars that a spec material holds as a layer, {'base': v, 'variation': ...}.
LAYER_SCALARS = ("metalness", "roughness", "clearcoat", "clearcoatRoughness", "transmission")

# Material families of docs/materials/material-reference.json, split by whether a finish class above can
# describe them. A test holds the two sets to the registry.
FINISH_FAMILIES = {"metal", "coating", "plastic", "rubber", "gemstone", "glass"}
NO_FINISH_FAMILIES = {"fabric", "leather", "skin", "hair", "fur", "wood", "stone", "ceramic"}
# Other words that settle the question, in a declared family or in a material's id and name. "skin",
# "marble" or "satin" are as likely to name a paint finish, so only the exact family name counts there.
# "coat" is left out on purpose: next to wool or leather it is a garment.
NAMED_FAMILIES = {
    "fabric": {"fabric", "cloth", "cotton", "linen", "wool", "woollen", "knit", "denim", "velvet", "tweed", "fleece"},
    "leather": {"leather", "suede"},
    "finish": FINISH_FAMILIES | {
        "metallic", "steel", "chrome", "aluminum", "aluminium", "titanium", "brass", "copper", "gold", "anodized",
        "anodised", "paint", "painted", "coated", "lacquer", "vinyl", "polymer", "composite", "gem",
    },
}
DECLARED_FIELDS = ("materialFamily", "family", "referenceMaterialId")

N = 64  # downsample grid for stats


def _sample(pixels, w, h, mask):
    minx = miny = 1 << 30
    maxx = maxy = -1
    for y in range(h):
        r = y * w
        for x in range(w):
            if mask[r + x]:
                minx = min(minx, x); maxx = max(maxx, x)
                miny = min(miny, y); maxy = max(maxy, y)
    if maxx < 0:
        minx, miny, maxx, maxy = 0, 0, w - 1, h - 1
    bw = max(1, maxx - minx + 1); bh = max(1, maxy - miny + 1)
    grid = []
    for j in range(N):
        sy = min(h - 1, miny + j * bh // N)
        for i in range(N):
            sx = min(w - 1, minx + i * bw // N)
            p = pixels[sy * w + sx]
            grid.append((p[0], p[1], p[2]) if p[3] > 24 else None)
    # A cut-out pixel has no colour, and the statistics below need a full grid: use the average of the rest.
    seen = [p for p in grid if p is not None] or [p for p, keep in zip(pixels, mask) if keep]
    if not seen:
        raise ValueError("the image has no visible pixels to analyze")
    fill = tuple(round(sum(p[c] for p in seen) / len(seen)) for c in range(3))
    return [fill if p is None else p for p in grid]


def _lum(p):
    return (p[0] * 30 + p[1] * 59 + p[2] * 11) / 100.0


def analyze(path: str | Path, interior_crop: bool = False, region: bool = False) -> dict[str, Any]:
    w, h, pixels, _ = load_image(Path(path))
    mask, diagnostics, _warn = build_foreground_mask(w, h, pixels, interior_crop, region)
    g = _sample(pixels, w, h, mask)
    n = len(g)
    lums = [_lum(p) for p in g]
    mean_lum = sum(lums) / n

    # saturation + hue (HSV) — chromatic vs neutral, and hue SPREAD (gem shifts hue, paint doesn't)
    hsv = [colorsys.rgb_to_hsv(p[0] / 255, p[1] / 255, p[2] / 255) for p in g]
    sats = [s for _h, s, _v in hsv]
    mean_sat = sum(sats) / n
    # circular hue spread (robust to wraparound + outliers): 1 - mean resultant length,
    # saturation-weighted. ~0 for a single paint hue, larger for a blue→purple gem shift.
    import math as _m
    sc = ss = wsum = 0.0
    for _h, s, _v in hsv:
        if s > 0.2:
            sc += s * _m.cos(2 * _m.pi * _h)
            ss += s * _m.sin(2 * _m.pi * _h)
            wsum += s
    hue_spread = (1.0 - _m.hypot(sc, ss) / wsum) if wsum > 2.0 else 0.0

    # luminance gradient along rows vs cols (a strong axis gradient = doppler-like finish)
    row_means = [sum(lums[j * N:(j + 1) * N]) / N for j in range(N)]
    col_means = [sum(lums[i + j * N] for j in range(N)) / N for i in range(N)]
    horiz_grad = (max(col_means) - min(col_means)) / 255.0
    vert_grad = (max(row_means) - min(row_means)) / 255.0
    gradient_strength = max(horiz_grad, vert_grad)
    gradient_axis = "horizontal" if horiz_grad >= vert_grad else "vertical"

    # local mottle: mean abs difference to 4-neighbours (worn/patchy surfaces are high)
    diffs = 0.0
    cnt = 0
    for j in range(1, N - 1):
        for i in range(1, N - 1):
            c = lums[j * N + i]
            diffs += abs(c - lums[j * N + i - 1]) + abs(c - lums[j * N + i + 1])
            cnt += 2
    mottle = (diffs / cnt) / 255.0 if cnt else 0.0

    # directional streaks: horizontal high-freq >> vertical high-freq ⇒ brushed metal
    hf_h = sum(abs(lums[j * N + i] - lums[j * N + i - 1]) for j in range(N) for i in range(1, N)) / (N * (N - 1))
    hf_v = sum(abs(lums[j * N + i] - lums[(j - 1) * N + i]) for j in range(1, N) for i in range(N)) / (N * (N - 1))
    streak_ratio = hf_h / (hf_v + 1e-6)
    anisotropy = max(streak_ratio, 1.0 / (streak_ratio + 1e-6))  # directional either axis

    # specular fraction → metalness proxy
    spec_frac = sum(1 for lv in lums if lv > 235) / n

    # ---- classify ----
    if mean_sat < 0.18:  # near-neutral / grey → metal or worn
        if anisotropy > 1.9 and (mean_lum > 95 or spec_frac > 0.03):  # bright directional = brushed metal
            finish = "brushed-steel"
        elif spec_frac > 0.05 and mean_lum > 140:   # bright smooth specular = polished steel
            finish = "brushed-steel"
        elif mottle > 0.02 or mean_lum < 120:       # dark / textured neutral = worn composite/rubber grip
            finish = "worn-composite"
        else:                                        # mid-bright smooth neutral = plastic
            finish = "plastic"
    else:  # chromatic
        # gem/candy/doppler family = a chromatic surface with a strong gradient AND smoky internal
        # variance (the swirl); flat paint has the gradient from lighting only, so low mottle.
        if gradient_strength > 0.18 and mottle > 0.038:
            if spec_frac > 0.05:
                # bright chrome-like specular hotspots → genuinely metallic doppler (high metalness)
                finish = "gem-metal"
            elif mean_lum > 150 and spec_frac < 0.005:
                # bright + clean, no specular blowout → transmissive gemstone (quartz/glass)
                finish = "gemstone"
            else:
                # saturated PIGMENT-DOMINANT coat (colour survives into mid-tones, little chrome)
                # → anodized/PVD/doppler candy-coat, rendered as a dielectric so the env can't
                # steal the hue. This is the M9-Doppler case (was mis-classed high-metalness).
                finish = "candy-coat"
        else:
            finish = "painted-metal"

    # ---- palette stops along the dominant gradient axis (ordered low→high lum) ----
    stops = []
    for k in range(5):
        idx = int(k / 4 * (N - 1))
        if gradient_axis == "horizontal":
            col = [g[j * N + idx] for j in range(N)]
        else:
            col = g[idx * N:(idx + 1) * N]
        r = sum(c[0] for c in col) // len(col)
        gg = sum(c[1] for c in col) // len(col)
        b = sum(c[2] for c in col) // len(col)
        stops.append(f"#{r:02X}{gg:02X}{b:02X}")

    # Hue-survival annotation: flag any saturated blue-leaning violet/blue
    # palette stop (B > R) that would collapse to flat blue under ACES/Reinhard tone-mapping, and
    # suggest a magenta-lean correction (R >= B + a little green). Same rule as extract_gradient_stops.
    palette_risk = []
    for hexs in stops:
        r_ = int(hexs[1:3], 16)
        g_ = int(hexs[3:5], 16)
        b_ = int(hexs[5:7], 16)
        hh, ss, _vv = colorsys.rgb_to_hsv(r_ / 255, g_ / 255, b_ / 255)
        if b_ > r_ and ss > 0.15 and 0.54 <= hh <= 0.83:  # violet/blue hue band on the HSV circle
            palette_risk.append({
                "stop": hexs,
                "hueRisk": "blue-collapse",
                "suggestedRgb": [min(255, b_), max(g_, int(b_ * 0.25)), r_],
            })

    recipe = dict(RECIPES[finish])
    return {
        "finishClass": finish,
        "recipe": recipe,
        "palette": stops,
        "paletteHueRisk": palette_risk,
        "gradientAxis": gradient_axis,
        "stats": {
            "meanLum": round(mean_lum, 1),
            "meanSaturation": round(mean_sat, 3),
            "gradientStrength": round(gradient_strength, 3),
            "mottle": round(mottle, 3),
            "streakRatio": round(streak_ratio, 2),
            "hueSpread": round(hue_spread, 3),
            "specularFraction": round(spec_frac, 3),
        },
        "maskNote": review_mask(w, h, pixels, mask, diagnostics)[0],
    }


def _family_in(text: str) -> str | None:
    """'fabric', 'leather' or 'finish' when the words of `text` say so, None when they say neither or both."""
    words = {word.lower() for word in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", text)}
    words |= {word[:-1] for word in words if word.endswith("s")}
    named = [family for family, vocabulary in NAMED_FAMILIES.items() if words & vocabulary]
    return named[0] if named and "finish" not in named[1:] else None


def declared_family(text: Any) -> str | None:
    """The family a declared word or registry id stands for, or None for a word this tool does not know."""
    if not isinstance(text, str):
        return None
    text = text.split(".", 1)[0].strip()
    plain = text.lower()
    if plain.removesuffix("s") in NO_FINISH_FAMILIES:
        return plain.removesuffix("s")
    family = _family_in(text)
    return plain if family == "finish" else family


def material_family(material: dict[str, Any]) -> str | None:
    """The family a spec material declares, or the one its id and name state outright."""
    for field in DECLARED_FIELDS:
        family = declared_family(material.get(field))
        if family:
            return family
    named = _family_in(f"{material.get('id', '')} {material.get('name', '')}")
    return None if named == "finish" else named


def finish_refusal(family: Any) -> str | None:
    """Why no finish class applies to this family, or None when one can or the family is not known."""
    known = declared_family(family)
    if known not in NO_FINISH_FAMILIES:
        return None
    return (
        f"no finish class describes {known!r}: the vocabulary covers {', '.join(sorted(FINISH_FAMILIES))}. "
        "Keep the authored PBR values, or take a starting prior from docs/materials/material-reference.json"
    )


def _recipe_values(recipe: dict[str, Any]) -> dict[str, Any]:
    """The scalars a recipe writes onto a material. Anisotropy is left alone when the recipe has none."""
    keys = (*LAYER_SCALARS, "ior", "envMapIntensity", *(("anisotropy",) if recipe["anisotropy"] > 0 else ()))
    return {key: recipe[key] for key in keys}


def _base(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    return value["base"] if value.get("base") is not None else value.get("value")


def apply_to_material(material: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """Write the analysed recipe onto a spec material (doc-grounded MeshPhysicalMaterial scalars).
    Layer-shaped fields ({'base': v}) are preserved so validators stay happy.

    Raises ValueError for a family no finish class describes. Every authored scalar the recipe replaces
    is kept in `finishAnalysis.replaced`, so an inferred number never overwrites one unrecorded. One the
    recipe happens to agree with goes in `finishAnalysis.kept`: a later run may pick another class.
    """
    refusal = finish_refusal(material_family(material))
    if refusal:
        raise ValueError(refusal)
    r = result["recipe"]
    written = _recipe_values(r)
    previous = material.get("finishAnalysis")
    previous = previous if isinstance(previous, dict) else {}
    last_recipe = RECIPES.get(str(previous.get("finishClass")))
    # A brushed-steel run before the last one may have left its anisotropy behind.
    last_written = {**_recipe_values(RECIPES["brushed-steel"]), **_recipe_values(last_recipe)} if last_recipe else {}
    authored: dict[str, Any] = {}
    for record in ("kept", "replaced"):
        if isinstance(previous.get(record), dict):
            authored.update(previous[record])
    # A value that is not the last run's own was set by a person since, and supersedes the recorded one.
    for key in written:
        value = _base(material.get(key))
        if key == "ior" and isinstance(material.get(key), dict) and value == last_written.get(key):
            value = material[key].get("value", value)  # written twice below, so either can be the edited one
        if value is not None and value != last_written.get(key):
            authored[key] = value
    kept = {key: value for key, value in authored.items() if value == written.get(key)}
    material["finishAnalysis"] = {
        "finishClass": result["finishClass"],
        "replaced": {key: value for key, value in authored.items() if key not in kept},
        **({"kept": kept} if kept else {}),
    }
    material["finishClass"] = result["finishClass"]
    material["texturePalette"] = result["palette"]
    material["proceduralTexture"] = r["procedural"]
    for key in LAYER_SCALARS:
        existing = material.get(key)
        if isinstance(existing, dict):
            existing["base"] = r[key]
        else:
            material[key] = {"base": r[key], "variation": 0.0}
    material["ior"] = {"base": r["ior"], "value": r["ior"]}
    material["envMapIntensity"] = r["envMapIntensity"]
    if r["anisotropy"] > 0:
        material["anisotropy"] = {"base": r["anisotropy"]}
    return material


def _analyze_and_warn(args) -> dict[str, Any]:
    result = analyze(args.image, args.interior_crop)
    if result["maskNote"]:
        print(f"mask: {result['maskNote']}", file=sys.stderr)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Analyze a reference crop → finishClass + PBR recipe")
    ap.add_argument("image")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--spec", type=Path, help="ObjectSculptSpec to patch a material in")
    ap.add_argument("--material-id", help="material id to apply the recipe to (with --spec)")
    ap.add_argument("--in-place", action="store_true", help="write the spec back")
    ap.add_argument("--family", help="material family of the crop, e.g. fabric, leather, metal, coating; "
                    "overrides the one the spec material declares or its name states")
    ap.add_argument("--interior-crop", action="store_true", help="the image is a crop of one material with no background in it")
    args = ap.parse_args(argv)
    has_patch_target = args.spec is not None and args.material_id is not None
    if (args.spec is None) != (args.material_id is None):
        ap.error("--spec and --material-id must be used together")
    if args.in_place and not has_patch_target:
        ap.error("--in-place requires --spec and --material-id")
    family = declared_family(args.family) or (args.family or "").strip()

    if has_patch_target:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
        mats = [m for m in spec.get("materials", []) if m.get("id") == args.material_id]
        if not mats:
            print(f"material {args.material_id!r} not found in spec", file=sys.stderr)
            return 2
        # A word this tool does not know settles nothing, so it does not displace a family that is known.
        if family and (declared_family(family) or material_family(mats[0]) is None):
            mats[0]["materialFamily"] = family
        refusal = finish_refusal(material_family(mats[0]))
        if refusal:
            print(f"material {args.material_id!r} not changed: {refusal}. If it does belong to a "
                  "covered family, name that one with --family", file=sys.stderr)
            earlier = mats[0].get("finishAnalysis")
            if isinstance(earlier, dict):
                print(f"an earlier run wrote its {earlier.get('finishClass')} recipe here; restore the authored values "
                      f"from finishAnalysis.replaced: {json.dumps(earlier.get('replaced') or {})}", file=sys.stderr)
            return 2
        result = _analyze_and_warn(args)
        apply_to_material(mats[0], result)
        replaced = mats[0]["finishAnalysis"]["replaced"]
        if replaced:
            print(f"replaced on {args.material_id!r}, previous values kept in finishAnalysis.replaced: "
                  + ", ".join(f"{key} {value}" for key, value in replaced.items()), file=sys.stderr)
        if material_family(mats[0]) is None:
            unknown = [mats[0][field] for field in DECLARED_FIELDS
                       if isinstance(mats[0].get(field), str) and mats[0][field].strip()]
            declares = f"declares {unknown[0]!r}, not a family this tool knows" if unknown else "declares no family"
            print(f"material {args.material_id!r} {declares}; if it is not "
                  f"{', '.join(sorted(FINISH_FAMILIES))}, this recipe is wrong for it: rerun with --family",
                  file=sys.stderr)
        if args.in_place:
            args.spec.write_text(json.dumps(spec, indent=2), encoding="utf-8")
            print(f"applied {result['finishClass']} recipe to material {args.material_id!r} in {args.spec.name}")
        else:
            print(json.dumps(mats[0], indent=2))
        return 0

    result = _analyze_and_warn(args)
    refusal = finish_refusal(family)
    if refusal:
        result.update(finishClass=None, recipe=None, finishRefusal=refusal)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"finishClass: {result['finishClass'] or 'none, ' + result['finishRefusal']}")
        print(f"palette:     {result['palette']}")
        print(f"stats:       {result['stats']}")
    return 0


if __name__ == "__main__":
    use_utf8_output()
    raise SystemExit(main())

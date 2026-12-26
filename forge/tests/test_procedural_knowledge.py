"""Method-card corpus for single-image procedural work: contract, retrieval and guidance links.

Retrieval is exercised through the production CLIs (`search_specs.py`, `new_pre_spec_assessment.py`)
against a scratch copy of the code and the committed vocabulary, so index caches never touch the
checkout. The cases below are development cases written independently of the corpus wording; they
show that retrieval works and that bad hits stay visible, not how often it generalises. A retrieved
card is a method. Nothing here treats a card, or its rank, as a measurement of an object.
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unicodedata
import unittest
import zlib
from pathlib import Path

from forge.stage0_route.images import decode as decode_png

ROOT = Path(__file__).resolve().parents[2]
VOCAB = "docs/specs/vocabulary/core_3d_procedural.jsonl"
PROFILES = "forge/_shared/spec_search_profiles.json"
CARD_IDS = tuple(f"core.procedural.{name}" for name in
                 ("camera-pose", "axial-fit", "fastener-seat", "hinge", "thin-solid", "surface-print"))
CARD_FIELDS = frozenset(("record_id", "collection", "domain", "kind", "entity", "title", "aliases", "content",
                         "constraints", "measurements", "source_refs", "evidence_refs", "observation_status",
                         "confidence", "assumptions"))
VIETNAMESE = re.compile("[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.I)

# (card, English, Vietnamese). Written without reference to the card text; accent-free forms are derived.
CONCEPT_QUERIES = (
    ("camera-pose", "recover viewing angle and field of view from corner landmarks in the photo",
     "xác định góc nhìn và trường nhìn từ các điểm mốc ở góc cạnh trong ảnh"),
    ("axial-fit", "how long is a cylindrical barrel when its two circular rims look like ellipses",
     "ước lượng chiều dài thân trụ khi hai vành tròn hiện ra như elip"),
    ("fastener-seat", "screw head is off-centre relative to the hole in the housing",
     "đầu vít bị lệch tâm so với lỗ trên vỏ máy"),
    ("hinge", "lid swings open and cuts through the body shell",
     "nắp xoay mở rồi xuyên qua thân vỏ"),
    ("thin-solid", "plate looks almost invisible edge-on, is it a real slab or just a flat card",
     "tấm mỏng nhìn ngang gần như mất hút, là khối thật hay chỉ mặt phẳng giả"),
    ("surface-print", "lettering wrapped around a curved body appears stretched",
     "chữ in quấn quanh thân cong bị giãn méo"),
)
# Additional public regression queries in the language a builder uses to describe a symptom,
# not the method name. These are development controls, not a qualification set.
SYMPTOM_QUERIES = (
    ("camera-pose", "en", "the render looks too head-on and the verticals converge in the photo; where should the observer be"),
    ("camera-pose", "en", "does viewpoint foreshortening explain why the far end looks squashed even on a rectangular case"),
    ("camera-pose", "vi", "góc chụp làm cạnh đứng tụ lại, nên chỉnh độ nghiêng hay đổi hình của vật"),
    ("hinge", "en", "the flip-out display fouls the casing halfway through opening but looks fine at either end"),
    ("hinge", "en", "how do I give this folding arm its own rotation without turning the whole assembly"),
    ("hinge", "vi", "tay đòn bị cấn giữa lúc gập, cuối hành trình thì lại không chạm"),
    ("hinge", "vi-unaccented", "cho man hinh lat ra ma than may dung yen, phan gap bi ket giua chung"),
    ("fastener-seat", "en", "the countersunk head stands proud and it is not square to its pocket"),
    ("fastener-seat", "vi", "đầu bulông không chìm sát vào mặt tựa, nhìn như bị vênh"),
    ("axial-fit", "en", "can we estimate the spacing of the shoulders on a stepped lens barrel from the two visible oval outlines"),
    ("axial-fit", "vi-unaccented", "tu anh chup xien do duoc do sau cua ong kinh bac tru neu thay hai mep tron khong"),
    ("thin-solid", "en", "from the side the sheet all but disappears; how do I check if it has a solid edge"),
    ("thin-solid", "vi", "mép của miếng ghép gần như mất khi xoay ngang, làm sao biết đó chỉ là một mặt"),
    ("surface-print", "en", "the badge artwork buckles where it wraps around the housing, but the shell itself looks right"),
    ("surface-print", "vi-unaccented", "hoa tiet in tren vo bi beo ngang luc om mat cong, khong muon sua hinh dang vo"),
    # Independent ordinary-language lookups from an external review that a wording change had pushed
    # out of the top three; kept verbatim so the corpus can never copy them back in.
    ("hinge", "en", "button should press down"),
    ("hinge", "en", "the door swings into the frame"),
    ("hinge", "vi", "cửa pin không đóng được"),
    ("surface-print", "en", "text on the barrel is blurry"),
    ("surface-print", "en", "tick marks are misaligned"),
    ("surface-print", "vi", "số khắc trên vòng bị nhòe"),
    # Plain press and slide controls in both languages, written for this file.
    ("hinge", "vi", "nút bấm ấn xuống bị kẹt, không nảy lên lại"),
    ("hinge", "en", "the sliding cover jams halfway along its track"),
)
# Direct and boundary cases: (query, card that must appear in the top three).
DIRECT_POSE = "camera pose"
AMBIGUOUS_FASTENER = "con ốc nằm chệch hốc"
WEAK_PERSPECTIVE = (
    ("is the orthographic shortcut safe when the far rim looks smaller than the near rim", "axial-fit"),
    ("lối tắt phối cảnh yếu có an toàn không khi vành xa nhỏ hơn vành gần", "axial-fit"),
)
UNSUPPORTED = (
    "how many contact pins are on the hidden underside",
    "bao nhiêu chân tiếp xúc nằm ở mặt khuất",
    "what is the recommended retail price of this model",
)
PBR_REGRESSION = (
    "brushed metal roughness anisotropy",
    "clearcoat lacquer layer glossy paint",
    "subsurface scattering wax skin",
    "normal map bump detail",
    "transparent glass opacity blending",
    "vải dệt nếp nhăn mềm",
)
GRIP = "can a lathe revolve model an offset handle with an asymmetric cross section"
SCALE = "absolute size in millimetres from a single photograph"
HIGHLIGHT_SCALE = "can specular highlights serve as a scale bar"
BEFORE_AFTER = "two circular rims on one axis look like ellipses, estimate the length of the barrel"
ALL_QUERIES = tuple(q for _, en, vi in CONCEPT_QUERIES for q in (en, vi)) + tuple(q for _, _, q in SYMPTOM_QUERIES) + (
    DIRECT_POSE, AMBIGUOUS_FASTENER, GRIP, SCALE, HIGHLIGHT_SCALE, BEFORE_AFTER,
    *[q for q, _ in WEAK_PERSPECTIVE], *UNSUPPORTED, *PBR_REGRESSION)


def fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", fold(text))


def write_png(path: Path, width: int, height: int, pixel) -> Path:
    rows = b"".join(b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(width)) for y in range(height))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    return path


def load_cards() -> list[dict]:
    path = ROOT / VOCAB
    assert path.is_file(), f"missing corpus file {VOCAB}"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def headings(path: Path) -> set[str]:
    return {m.group(1).strip() for m in re.finditer(r"^#{1,6}\s+(.+?)\s*$", path.read_text(encoding="utf-8"), re.M)}


def section(path: Path, heading: str) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.search(rf"^(#{{1,6}})\s+{re.escape(heading)}\s*$", text, re.M)
    assert match, f"{path} has no heading {heading!r}"
    rest = text[match.end():]
    end = re.search(rf"^#{{1,{len(match.group(1))}}}\s", rest, re.M)
    return rest[:end.start() if end else len(rest)]


class Mirror:
    """A scratch project root holding the production forge code plus the committed vocabulary."""

    def __init__(self, parent: Path, name: str, *, procedural: bool = True):
        self.root = parent / name
        shutil.copytree(ROOT / "forge", self.root / "forge", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        shutil.copytree(ROOT / "docs/specs/vocabulary", self.root / "docs/specs/vocabulary")
        self.home = parent / f"{name}-home"
        self.home.mkdir()
        if not procedural:
            self.unregister()
        self.env = {**os.environ, "HOME": str(self.home), "IMG2_HOME": str(self.home / "img2"),
                    "PYTHONDONTWRITEBYTECODE": "1"}

    @property
    def profiles(self) -> Path:
        return self.root / PROFILES

    def unregister(self) -> None:
        data = json.loads(self.profiles.read_text(encoding="utf-8"))
        records = data["collections"]["core_3d"]["distilled_records"]
        data["collections"]["core_3d"]["distilled_records"] = [r for r in records if not r.endswith("core_3d_procedural.jsonl")]
        self.profiles.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        (self.root / VOCAB).unlink(missing_ok=True)

    def search(self, query: str, limit: int = 3) -> dict:
        done = subprocess.run(
            [sys.executable, "-B", str(self.root / "forge/stage1_intake/search_specs.py"), query,
             "--collection", "core_3d", "--limit", str(limit), "--json"],
            cwd=self.root, env=self.env, text=True, capture_output=True, timeout=120)
        assert done.returncode == 0, done.stderr
        return json.loads(done.stdout)

    def top(self, query: str, limit: int = 3) -> list[str]:
        return [m["record_id"] for m in self.search(query, limit)["matches"]]

    def assess(self, image: Path, name: str, *queries: str) -> dict:
        out = self.home / "assessment.json"
        out.unlink(missing_ok=True)
        args = [sys.executable, "-B", str(self.root / "forge/stage2_spec/new_pre_spec_assessment.py"), name,
                "--image", str(image), "--out", str(out)]
        for query in queries:
            args += ["--spec-query", query]
        done = subprocess.run(args, cwd=self.root, env=self.env, text=True, capture_output=True, timeout=120)
        assert done.returncode == 0, done.stderr
        return json.loads(out.read_text(encoding="utf-8"))


class SharedMirrors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._scratch = tempfile.TemporaryDirectory()
        parent = Path(cls._scratch.name)
        cls.after = Mirror(parent, "after")
        cls.before = Mirror(parent, "before", procedural=False)

    @classmethod
    def tearDownClass(cls):
        cls._scratch.cleanup()


class CorpusContract(unittest.TestCase):
    def setUp(self):
        self.cards = load_cards()
        self.by_id = {card["record_id"]: card for card in self.cards}

    def test_exactly_the_six_approved_identifiers_in_core_3d(self):
        self.assertEqual(sorted(self.by_id), sorted(CARD_IDS))
        self.assertEqual(len(self.cards), len(CARD_IDS))
        self.assertTrue(all(card["collection"] == "core_3d" for card in self.cards))
        existing = {json.loads(line)["record_id"]
                    for name in ("core_3d.jsonl", "core_3d_reconstruction.jsonl")
                    for line in (ROOT / "docs/specs/vocabulary" / name).read_text(encoding="utf-8").splitlines() if line.strip()}
        self.assertFalse(existing & set(CARD_IDS))

    def test_cards_stay_inside_the_existing_record_shape_and_never_claim_observation(self):
        for card in self.cards:
            with self.subTest(card["record_id"]):
                self.assertLessEqual(set(card), CARD_FIELDS)
                self.assertEqual(set(card), CARD_FIELDS)
                self.assertIn(card["observation_status"], {"inferred", "unverified"})
                self.assertLessEqual(card["confidence"], 0.6)
                self.assertTrue(card["assumptions"])
                self.assertTrue(any("not object evidence" in a.casefold() for a in card["assumptions"]))

    def test_each_card_is_bilingual_with_trigger_contraindication_fallback_and_an_executable_link(self):
        for card in self.cards:
            with self.subTest(card["record_id"]):
                self.assertRegex(card["title"], r" / ")
                self.assertTrue(VIETNAMESE.search(card["title"]) and VIETNAMESE.search(card["content"]))
                self.assertGreaterEqual(sum(1 for a in card["aliases"] if VIETNAMESE.search(a)), 2)
                self.assertGreaterEqual(sum(1 for a in card["aliases"] if not VIETNAMESE.search(a)), 2)
                self.assertTrue(card["content"].startswith("Use when"), "trigger comes first")
                labels = [c.split(":", 1)[0] for c in card["constraints"] if ":" in c]
                self.assertTrue({"Contraindicated", "Fallback", "Not object evidence"} <= set(labels), labels)
                tools = [e["ref"] for e in card["evidence_refs"] if e["kind"] == "tool"]
                self.assertTrue(tools)
                for tool in tools:
                    self.assertTrue((ROOT / tool).is_file(), tool)

    def test_sources_resolve_to_checked_in_sections(self):
        docs = {"grimoire/intake/procedural_decisions.md", "grimoire/build/mechanical_fits.md",
                "grimoire/review/procedural_evidence.md"}
        cited = set()
        for card in self.cards:
            with self.subTest(card["record_id"]):
                for ref in card["source_refs"]:
                    target = ROOT / ref["path"]
                    self.assertTrue(target.is_file(), ref)
                    if "heading" in ref:
                        self.assertIn(ref["heading"], headings(target), ref)
                    cited.add(ref["path"])
                own = [r for r in card["source_refs"] if r["path"] in docs and "heading" in r]
                self.assertTrue(own, "card must cite its own mechanism section")
        self.assertEqual(docs & cited, docs)

    def test_worked_example_and_thresholds_match_the_arithmetic(self):
        card = self.by_id["core.procedural.axial-fit"]
        values = {m["name"]: m for m in card["measurements"]}
        example = values["synthetic worked example"]
        a, b, s = (float(re.search(rf"\b{k}=(\d+(?:\.\d+)?)", example["value"]).group(1)) for k in "abs")
        expected = float(re.search(r"->\s*([\d.]+)", example["value"]).group(1))
        self.assertAlmostEqual(abs(s) / math.sqrt(a * a - b * b), expected, places=3)
        self.assertIn("synthetic", example["context"].casefold())
        self.assertEqual(values["minimum samples per rim"]["value"], "6")
        self.assertEqual(values["minimum supported arc per rim"]["value"], "120")
        self.assertEqual(values["minimum rim diameter"]["value"], "32")
        low, high = (float(x) for x in re.findall(r"\d\.\d+", values["admissible minor/major ratio"]["value"]))
        self.assertEqual((low, high), (0.20, 0.90))
        self.assertEqual(values["reprojection residual limit"]["value"], "2")
        self.assertIn("512", values["reprojection residual limit"]["context"])

    def test_cards_do_not_repeat_the_development_queries_or_leak_private_context(self):
        text = "\n".join(json.dumps(card, ensure_ascii=False) for card in self.cards)
        corpus = words(text)
        corpus_grams = {tuple(corpus[i:i + 4]) for i in range(len(corpus) - 3)}
        for query in ALL_QUERIES:
            tokens = words(query)
            grams = {tuple(tokens[i:i + 4]) for i in range(len(tokens) - 3)}
            with self.subTest(query):
                self.assertFalse(grams & corpus_grams, "a query phrase is copied into the corpus")
        for needle in ("/Users/", "#300", "approv", "sealed"):
            self.assertNotIn(needle.casefold(), text.casefold())

    def test_vocabulary_guide_separates_registered_cards_from_zero_confidence_drafts(self):
        statuses = {(card["observation_status"], card["confidence"]) for card in self.cards}
        self.assertEqual(statuses, {("inferred", 0.5)})
        guide = re.sub(r"\s+", " ", section(ROOT / "docs/specs/vocabulary/README.md", "Method cards (`core_3d_procedural.jsonl`)"))
        # The registered file and the earlier drafts are different provenance and must read that way.
        self.assertRegex(guide, r"(?i)registered.{0,200}`inferred`.{0,80}0\.5")
        self.assertRegex(guide, r"(?i)draft.{0,200}`unverified`.{0,80}confidence 0\b")
        self.assertRegex(guide, r"(?i)draft.{0,200}(never|not) (registered|indexed|import)")
        self.assertRegex(guide, r"(?i)confidence.{0,120}(method|statement).{0,80}not .{0,30}(object|evidence|relevance)")


    def test_card_citations_bind_to_the_reviewed_mechanism_not_just_an_existing_file(self):
        mechanics = "grimoire/build/mechanical_fits.md"
        evidence = "grimoire/review/procedural_evidence.md"
        export = "runtime/scripts/export_mesh_geometry.mjs"
        expected = {
            "camera-pose": (mechanics, "Camera pose and scale", {"forge/stage1_intake/solve_camera_pose.py"}),
            "axial-fit": (mechanics, "Axial length of a revolved part", {"forge/stage2_spec/derive_geometry.py"}),
            "fastener-seat": (mechanics, "Fastener seat registration", {export}),
            "hinge": (mechanics, "Hinge travel", {export, "forge/stage4_review/pairwise_penetration.py"}),
            "thin-solid": (evidence, "Thin solids",
                           {"forge/stage4_review/diagnose_render_multi_angle.py", "forge/stage4_review/turntable_gate.py"}),
            "surface-print": (evidence, "Printed details", {"forge/stage1_intake/build_detail_inventory.py"}),
        }
        for card in self.cards:
            with self.subTest(card["record_id"]):
                path, heading, tools = expected[card["record_id"].rsplit(".", 1)[1]]
                self.assertIn({"path": path, "heading": heading}, card["source_refs"])
                self.assertEqual({r["ref"] for r in card["evidence_refs"] if r["kind"] == "source"}, {path})
                self.assertEqual({r["ref"] for r in card["evidence_refs"] if r["kind"] == "tool"}, tools)
                self.assertLessEqual({r["path"] for r in card["source_refs"]
                                      if not r["path"].endswith(".md")}, tools)


class Registration(SharedMirrors):
    def test_profile_indexes_the_corpus_and_nothing_from_tests(self):
        profile = json.loads((ROOT / PROFILES).read_text(encoding="utf-8"))["collections"]["core_3d"]
        self.assertIn(VOCAB, profile["distilled_records"])
        self.assertEqual(profile["source_roots"], [])
        self.assertFalse([p for p in profile["distilled_records"] + profile["source_roots"] if "tests" in p.split("/")])

    def test_index_gains_exactly_the_six_cards(self):
        broad = "the of and to a in is"
        everything = lambda mirror: {m["record_id"] for m in mirror.search(broad, 2000)["matches"]}
        before, after = everything(self.before), everything(self.after)
        self.assertGreater(len(before), 40)
        self.assertEqual(after - before, set(CARD_IDS))
        self.assertLessEqual(before, after)


class Retrieval(SharedMirrors):
    def test_natural_symptoms_find_the_mechanism_in_the_first_lookup(self):
        for card, language, query in SYMPTOM_QUERIES:
            with self.subTest(card=card, language=language, query=query):
                self.assertIn(f"core.procedural.{card}", self.after.top(query))

    def test_direct_pose_term_ranks_the_pose_card_first(self):
        self.assertEqual(self.after.top(DIRECT_POSE)[0], "core.procedural.camera-pose")
        self.assertNotIn("core.procedural.camera-pose", self.before.top(DIRECT_POSE))

    def test_english_vietnamese_and_unaccented_phrasings_reach_the_same_card(self):
        for card, english, vietnamese in CONCEPT_QUERIES:
            wanted = f"core.procedural.{card}"
            for label, query in (("en", english), ("vi", vietnamese), ("vi-unaccented", fold(vietnamese))):
                with self.subTest(card=card, variant=label):
                    self.assertIn(wanted, self.after.top(query), query)

    def test_ambiguous_vietnamese_fastener_phrase_finds_the_method_in_the_top_three(self):
        wanted = "core.procedural.fastener-seat"
        for query in (AMBIGUOUS_FASTENER, fold(AMBIGUOUS_FASTENER)):
            with self.subTest(query=query):
                self.assertIn(wanted, self.after.top(query))
        # Before the corpus it was a bad neighbourhood: the method was absent from the top three.
        self.assertNotIn(wanted, self.before.top(AMBIGUOUS_FASTENER))

    def test_weak_perspective_risk_surfaces_the_axial_method_with_its_exclusion(self):
        for query, card in WEAK_PERSPECTIVE:
            with self.subTest(query=query):
                hits = self.after.search(query)["matches"]
                self.assertIn(f"core.procedural.{card}", [m["record_id"] for m in hits])
        axial = next(c for c in load_cards() if c["record_id"] == "core.procedural.axial-fit")
        self.assertTrue(any(re.search(r"perspective", c, re.I) and c.startswith("Contraindicated") for c in axial["constraints"]))

    def test_unsupported_unknowns_are_never_answered_by_a_method_card(self):
        function_words = frozenset("how many are on the of is what this a an to in it at for".split())
        cards = {c["record_id"]: c for c in load_cards()}
        for query in UNSUPPORTED:
            with self.subTest(query=query):
                hits = self.after.top(query)
                self.assertFalse(hits[0].startswith("core.procedural."), hits)
                for record_id in (h for h in hits if h in cards):
                    # A method card that slips into the top three matched on function words alone, so
                    # the reader can reject it: it shares no content word with the question.
                    card = cards[record_id]
                    shared = set(words(query)) - function_words & set(words(card["title"] + " " + " ".join(card["aliases"]) + " " + card["content"]))
                    self.assertFalse(shared, (record_id, shared))

    def test_material_queries_keep_their_existing_ranking(self):
        for query in PBR_REGRESSION:
            with self.subTest(query=query):
                self.assertEqual(self.after.top(query), self.before.top(query))

    def test_material_method_stays_separate_from_object_evidence(self):
        top = self.after.top("anodised aluminium roughness and metalness values")
        self.assertIn("pbr", top[0], top)
        self.assertFalse([i for i in top if i.startswith("core.procedural.")])

    def test_asymmetric_grip_query_surfaces_the_card_that_excludes_a_revolve(self):
        hits = self.after.top(GRIP)
        self.assertIn("core.procedural.axial-fit", hits)
        axial = next(c for c in load_cards() if c["record_id"] == "core.procedural.axial-fit")
        self.assertTrue(any(c.startswith("Contraindicated") and re.search(r"asymmetric", c, re.I) for c in axial["constraints"]))

    def test_scale_and_highlight_queries_land_on_a_card_that_denies_them_as_measurements(self):
        cards = {c["record_id"]: c for c in load_cards()}
        for query in (SCALE, HIGHLIGHT_SCALE):
            with self.subTest(query=query):
                procedural = [i for i in self.after.top(query) if i.startswith("core.procedural.")]
                self.assertIn("core.procedural.camera-pose", procedural)
                denial = " ".join(c for c in cards["core.procedural.camera-pose"]["constraints"] if c.startswith("Not object evidence"))
                self.assertRegex(denial, r"(?i)scale")
                self.assertRegex(denial, r"(?i)highlight")

    def test_before_after_same_request_changes_only_method_retrieval(self):
        before, after = self.before.search(BEFORE_AFTER), self.after.search(BEFORE_AFTER)
        self.assertFalse([m for m in before["matches"] if m["record_id"].startswith("core.procedural.")])
        self.assertIn("core.procedural.axial-fit", [m["record_id"] for m in after["matches"]])
        self.assertNotEqual(before["index"]["fingerprint"], after["index"]["fingerprint"])
        # retrieval is not evidence: the card says so on the retrieved record itself
        hit = next(c for c in load_cards() if c["record_id"] == "core.procedural.axial-fit")
        self.assertEqual(hit["observation_status"], "inferred")


class CacheInvalidation(unittest.TestCase):
    def test_corpus_edit_and_unregistration_each_invalidate_the_cache(self):
        with tempfile.TemporaryDirectory() as scratch:
            mirror = Mirror(Path(scratch), "cache")
            first = mirror.search(DIRECT_POSE)
            self.assertEqual((first["index"]["status"], first["index"]["reason"]), ("rebuilt", "missing"))
            second = mirror.search(DIRECT_POSE)
            self.assertEqual(second["index"]["status"], "hit")
            self.assertEqual(second["index"]["fingerprint"], first["index"]["fingerprint"])

            path = mirror.root / VOCAB
            rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
            for row in rows:
                if row["record_id"] == "core.procedural.hinge":
                    row["aliases"] = [*row["aliases"], "zzquux-marker"]
            path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
            edited = mirror.search("zzquux-marker")
            self.assertEqual((edited["index"]["status"], edited["index"]["reason"]), ("rebuilt", "stale"))
            self.assertNotEqual(edited["index"]["fingerprint"], first["index"]["fingerprint"])
            self.assertEqual([m["record_id"] for m in edited["matches"]], ["core.procedural.hinge"])

            mirror.unregister()
            removed = mirror.search(DIRECT_POSE)
            self.assertEqual((removed["index"]["status"], removed["index"]["reason"]), ("rebuilt", "stale"))
            self.assertFalse([m for m in removed["matches"] if m["record_id"].startswith("core.procedural.")])


class AssessmentBundle(SharedMirrors):
    def test_user_query_reaches_the_persisted_bundle_and_its_hits_map_to_documented_decisions(self):
        image = write_png(self.after.home / "part.png", 16, 16, lambda x, y: (90, 120, 150))
        bundle = self.after.assess(image, "Part", AMBIGUOUS_FASTENER)["localSpecSearch"]
        self.assertEqual(bundle["collection"], "core_3d")
        self.assertIn(AMBIGUOUS_FASTENER, bundle["query"])
        self.assertLessEqual(len(bundle["matches"]), 3)
        ids = [m["record_id"] for m in bundle["matches"]]
        self.assertIn("core.procedural.fastener-seat", ids)
        for match in bundle["matches"]:
            with self.subTest(hit=match["record_id"]):
                self.assertTrue(match["source_refs"])
                if not match["record_id"].startswith("core.procedural."):
                    continue
                doc = next(r for r in match["source_refs"] if r["path"].startswith("grimoire/") and r.get("heading")
                           and r["path"] in {"grimoire/build/mechanical_fits.md", "grimoire/review/procedural_evidence.md"})
                body = section(ROOT / doc["path"], doc["heading"])
                for label in ("Use when", "Do not use when", "Fallback", "Run"):
                    self.assertRegex(body, rf"\*\*{label}:\*\*\s*\S", f"{doc} lacks {label}")
                self.assertTrue(re.search(r"`(forge|grimoire|runtime)/[^`\s]+`", body.split("**Run:**", 1)[1]))
        # The bundle keeps every returned hit, method or not, so a bad neighbour is rejected on the
        # record rather than skipped; the decision table names all four outcomes.
        decisions = section(ROOT / "grimoire/intake/procedural_decisions.md", "Retrieval outcome to decision")
        for verdict in ("apply", "estimate", "abstain", "reject"):
            self.assertRegex(decisions, rf"\|\s*{verdict}\s*\|")

    def test_replay_on_an_owned_synthetic_two_rim_fixture(self):
        near_a, near_b, far_a, far_b, shift = 200, 100, 200, 100, 104
        cx, cy = 256, 180
        near_colour, far_colour, gray = (220, 40, 40), (40, 40, 220), (128, 128, 128)

        def rim(x, y, centre_y, a, b):
            return abs(((x - cx) / (a / 2)) ** 2 + ((y - centre_y) / (b / 2)) ** 2 - 1) < 0.035

        def pixel(x, y):
            if rim(x, y, cy, near_a, near_b):
                return near_colour
            if rim(x, y, cy + shift, far_a, far_b):
                return far_colour
            return gray

        def probe_and_measure(image):
            probe = subprocess.run([sys.executable, "-B", str(ROOT / "forge/stage1_intake/probe_image.py"), str(image)],
                                   text=True, capture_output=True, timeout=60)
            self.assertEqual(probe.returncode, 0, probe.stderr)
            info = json.loads(probe.stdout)
            self.assertEqual((info["type"], info["width"], info["height"]), ("png", 512, 512))

            # The same terms can retrieve a method even when the saved image cannot support it.
            bundle = self.after.assess(image, "Part", "two circular rims share one axis and read as ellipses")["localSpecSearch"]
            ids = [m["record_id"] for m in bundle["matches"]]
            self.assertIn("core.procedural.axial-fit", ids)

            # Exact colour labels and axis-aligned extents are for this synthetic replay only.
            width, height, channels, pixels = decode_png(image.read_bytes())
            self.assertEqual((width, height, channels), (512, 512, 3))
            marks = {near_colour: [], far_colour: []}
            rgb = iter(pixels)
            for i, colour in enumerate(zip(rgb, rgb, rgb)):
                if colour in marks:
                    marks[colour].append((i % width, i // width))

            def extent(points):
                if not points:
                    return None
                xs, ys = zip(*points)
                return max(xs) - min(xs) + 1, max(ys) - min(ys) + 1, (min(ys) + max(ys)) / 2

            near, far = extent(marks[near_colour]), extent(marks[far_colour])
            if near is None or far is None:
                return near, far, None
            a, b, y_near = near
            ratio = abs(far[2] - y_near) / math.sqrt(a * a - b * b)
            return near, far, ratio

        image = write_png(self.after.home / "rims.png", 512, 512, pixel)
        near, far, ratio = probe_and_measure(image)
        self.assertIsNotNone(ratio, f"saved PNG needs two rims: {near=}, {far=}")
        a, b, _ = near
        far_major, far_minor, _ = far
        self.assertAlmostEqual(a, near_a, delta=3)
        self.assertAlmostEqual(b, near_b, delta=1)
        self.assertEqual((far_major, far_minor), (a, b))
        self.assertAlmostEqual(ratio, shift / math.sqrt(near_a ** 2 - near_b ** 2), delta=0.03)
        self.assertAlmostEqual(ratio, 0.6, delta=0.03)

        # Unequal rim ratios, with +-1 px marking error, fail the shared-shape test: perspective, not weak.
        def interval(major, minor, error=1.0):
            return (minor - error) / (major + error), (minor + error) / (major - error)

        same_low, same_high = interval(a, b)
        other_low, other_high = interval(160, 91)
        self.assertGreater(other_low, same_high)
        self.assertLess(same_low, same_high)
        eq_low, eq_high = interval(far_major, far_minor)
        self.assertTrue(eq_low <= b / a <= eq_high)

        def near_only(x, y):
            colour = pixel(x, y)
            return gray if colour == far_colour else colour

        for name, draw, expected_near in (("gray", lambda x, y: gray, None), ("near-only", near_only, near)):
            with self.subTest(image=name):
                negative = write_png(self.after.home / f"{name}.png", 512, 512, draw)
                negative_near, negative_far, negative_ratio = probe_and_measure(negative)
                self.assertEqual(negative_near, expected_near)
                self.assertIsNone(negative_far)
                self.assertIsNone(negative_ratio)


class GuidanceLinks(unittest.TestCase):
    ENTRY = "## Single-image procedural entry"

    def entry(self) -> str:
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        start = text.index(self.ENTRY)
        end = text.find("\n## ", start + 10)
        return text[start:end if end >= 0 else len(text)]

    def test_entry_links_every_new_guide_and_every_link_resolves(self):
        links = re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", self.entry())
        for link in links:
            self.assertTrue((ROOT / link).exists(), link)
        for doc in ("grimoire/intake/procedural_decisions.md", "grimoire/build/mechanical_fits.md",
                    "grimoire/review/procedural_evidence.md"):
            self.assertIn(doc, links)

    def test_decision_table_covers_twelve_categories_with_existing_tools_and_a_fallback(self):
        body = section(ROOT / "grimoire/intake/procedural_decisions.md", "Decision table")
        rows = [r for r in body.splitlines() if r.startswith("|")][2:]
        self.assertEqual(len(rows), 12)
        header = [c.strip() for c in next(r for r in body.splitlines() if r.startswith("|")).strip("|").split("|")]
        self.assertEqual(header, ["Category", "Trigger", "Look up", "Measure first", "Threshold and fallback", "Tool"])
        for row in rows:
            cells = [c.strip() for c in row.strip("|").split("|")]
            with self.subTest(cells[0]):
                self.assertEqual(len(cells), 6)
                self.assertTrue(all(cells))
                tools = re.findall(r"`((?:forge|runtime|grimoire|docs)/[^`\s]+)`", cells[5])
                self.assertTrue(tools)
                for tool in tools:
                    self.assertTrue((ROOT / tool).exists(), tool)

    def test_mode_note_sketch_is_parseable_and_promises_no_command(self):
        body = section(ROOT / "grimoire/intake/procedural_decisions.md", "Run-folder mode note")
        sketch = json.loads(re.search(r"```json\n(.*?)```", body, re.S).group(1))
        self.assertEqual((sketch["mode"], sketch["research"]), ("single-image", "local-only"))
        self.assertEqual(sketch["profile"], "procedural-generic")

    def test_shipped_guidance_has_no_personal_paths_or_internal_references(self):
        for path in ("SKILL.md", VOCAB, "docs/specs/vocabulary/README.md", "grimoire/intake/local_spec_search.md",
                     "grimoire/intake/procedural_decisions.md", "grimoire/build/mechanical_fits.md",
                     "grimoire/review/procedural_evidence.md"):
            text = (ROOT / path).read_text(encoding="utf-8")
            with self.subTest(path):
                self.assertNotRegex(text, r"/Users/|/home/\w+|#300|item 300", path)


class StandaloneGuidance(unittest.TestCase):
    MECHANICS = ROOT / "grimoire/build/mechanical_fits.md"
    EVIDENCE = ROOT / "grimoire/review/procedural_evidence.md"
    DESIGN = ROOT / "docs/design/single-image-reconstruction.md"

    def test_guides_only_name_available_executables(self):
        # Markdown links are checked separately. These also catch bare references
        # and shell invocations, even when a misleading command is not a link.
        pattern = r"\b(?:forge|runtime)/[\w./-]+\.(?:py|mjs)\b"
        for guide in (self.MECHANICS, self.EVIDENCE):
            paths = set(re.findall(pattern, guide.read_text(encoding="utf-8")))
            with self.subTest(guide=guide.name):
                self.assertTrue(paths, "no executable citations found")
                self.assertEqual(sorted(path for path in paths if not (ROOT / path).is_file()), [])

    def test_rim_agreement_does_not_establish_a_shared_axis(self):
        for guide, heading in ((self.MECHANICS, "Axial length of a revolved part"),
                               (self.DESIGN, "Fit one axial interval")):
            with self.subTest(guide=guide.name):
                body = " ".join(section(guide, heading).split())
                self.assertNotRegex(body, r"(?i)coaxial.{0,40}\bis a testable assumption")
                self.assertRegex(body, r"(?i)(single|one)[- ]view.{0,100}\b(?:cannot|does not)\b.{0,70}\b(?:coaxial|axis)\b")

    def test_allow_omits_both_static_sampling_directions(self):
        body = " ".join(section(self.MECHANICS, "Hinge travel").split())
        self.assertIn("`--allow` omits both directions.", body)

    def assert_fastener_card_limits_the_check_to_registration(self, cards: list[dict]) -> None:
        card = next(c for c in cards if c["record_id"] == "core.procedural.fastener-seat")
        self.assertIn("Registration only: matching centres and axes do not show that the parts fit.", flat(card["content"]))

    def test_fastener_card_limits_the_check_to_registration(self):
        self.assert_fastener_card_limits_the_check_to_registration(load_cards())

    def test_thin_solid_keeps_whole_view_verdict_and_requires_part_evidence(self):
        body = " ".join(section(self.EVIDENCE, "Thin solids").split())
        card = next(c for c in load_cards() if c["record_id"] == "core.procedural.thin-solid")
        for text in (body, " ".join([card["content"], *card["constraints"]])):
            with self.subTest(source=text[:90]):
                self.assertNotRegex(text, r"(?i)0\.15 for every part")
                self.assertRegex(text, r"(?i)whole (?:frame|view)")
                self.assertRegex(text, r"(?i)(?:part-only|part-isolated).{0,125}\b(?:solid|thickness)\b")
                self.assertRegex(text, r"(?i)thickness.{0,55}\bunmeasured\b")

    def test_suitability_exempts_this_lane_before_requesting_more_references(self):
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        first_rubric = next(line for line in skill.splitlines() if "validation_rubric.md" in line)
        self.assertRegex(first_rubric, r"(?i)single.image.{0,55}(?:no|only|except)")
        rubric = (ROOT / "grimoire/intake/validation_rubric.md").read_text(encoding="utf-8")
        scope = " ".join(rubric.split("## Pass", 1)[0].split())
        self.assertRegex(scope, r"(?i)standalone.{0,35}one.image")
        self.assertRegex(scope, r"(?i)no (?:additional|extra) images")
        self.assertRegex(scope, r"(?i)no (?:catalogue|catalog)")
        self.assertRegex(scope, r"(?i)no product-specific")
        self.assertRegex(scope, r"(?i)measure-only.{0,120}before any.{0,30}(?:access|read)")
        self.assertRegex(scope, r"(?i)unmeasured")
        catalogue = section(ROOT / "grimoire/intake/validation_rubric.md",
                            "Catalogued items: get the real identity before authoring")
        self.assertIn("BEFORE authoring geometry", catalogue)
        self.assertIn("own contract", catalogue)

    def test_measure_only_note_records_actual_probe_metadata_without_a_digest(self):
        guide = ROOT / "grimoire/intake/procedural_decisions.md"
        private = section(guide, "Measure-only private image")
        sample = json.loads(re.search(r"```json\n(.*?)```", private, re.S).group(1))
        allowed = sample["approvedTools"]
        self.assertEqual(allowed, ["forge/stage1_intake/probe_image.py"])
        with tempfile.TemporaryDirectory() as scratch:
            image = write_png(Path(scratch) / "local photo.png", 12, 9, lambda x, y: (0, 0, 0))
            argv = [sys.executable, "-B", str(ROOT / allowed[0])]
            probe = subprocess.run([*argv, str(image)], capture_output=True, text=True, timeout=10)
            self.assertEqual(probe.returncode, 0, probe.stderr)
            actual = json.loads(probe.stdout)
            missing = subprocess.run([*argv, str(image.with_name("absent.png"))],
                                     capture_output=True, text=True, timeout=10)
            self.assertEqual(missing.returncode, 2, missing.stderr)
            self.assertIn("does not exist", missing.stderr)
        read, = [access for access in sample["access"] if access["tool"] == allowed[0]]
        self.assertEqual(read["read"], "file bytes")
        self.assertLessEqual(read["recorded"].keys(), actual.keys(), "probe result cites nonexistent fields")
        self.assertEqual((actual["width"], actual["height"], actual["type"]), (12, 9, "png"))
        self.assertNotIn("sha256", actual)
        self.assertTrue(actual["warnings"], "an exit 0 can still carry technical warnings")
        self.assertEqual(read["exit"], probe.returncode)
        prose = " ".join(private.split("```json", 1)[0].split())
        for rule in (r"(?i)does not (?:emit|return|compute).{0,25}(?:hash|digest)",
                     r"(?i)hash read.{0,85}(?:separately|individually) (?:approved|authorized)",
                     r"(?i)no (?:other|implicit).{0,55}(?:reader|shell)",
                     r"(?i)\bno network\b", r"(?i)derivative crops",
                     r"(?i)visual gate cannot pass", r"(?i)on resume.{0,100}keep the lane"):
            with self.subTest(rule=rule):
                self.assertRegex(prose, rule)

    def test_selection_rows_do_not_offer_nonexistent_sweeps_or_part_collapse(self):
        table = section(ROOT / "grimoire/intake/procedural_decisions.md", "Decision table")
        axial = next(line for line in table.splitlines() if line.startswith("| Revolved"))
        thin = next(line for line in table.splitlines() if line.startswith("| Thin plates"))
        for row, deny, require in (
            (axial, r"(?i)(?:hand-written|hand-coded) sweep",
             (r"(?i)(?:abstain|unmeasured).{0,55}keep the prior", r"(?i)no bundled axial")),
            (thin, r"(?i)every part|for (?:each|a) part|--collapse-ratio",
             (r"(?i)0\.15.{0,40}whole view", r"(?i)unmeasured.{0,70}keep the prior", r"(?i)retain.{0,30}failure")),
        ):
            with self.subTest(category=row.split("|")[1], deny=deny):
                self.assertNotRegex(row, deny)
            for claim in require:
                with self.subTest(category=row.split("|")[1], claim=claim):
                    self.assertRegex(row, claim)

    def test_decision_example_is_manual_pose_only_with_consistent_readbacks(self):
        sample = section(ROOT / "grimoire/intake/procedural_decisions.md", "Run-folder mode note")
        note = json.loads(re.search(r"```json\n(.*?)```", sample, re.S).group(1))
        fastener = note["decisions"][0]
        self.assertNotRegex(fastener["check"], r"\.[a-z]\w{0,6}\b")
        self.assertRegex(fastener["check"], r"(?i)manual.{0,55}pose")
        self.assertRegex(sample, r"(?i)synthetic.{0,55}(?:readbacks|numbers)")
        readbacks = fastener["readbacks"]
        self.assertEqual(readbacks["units"], "mm")
        datum = readbacks["hostDatum"]
        axis = readbacks["boreAxis"]
        tolerances = readbacks["tolerance"]
        self.assertAlmostEqual(math.hypot(*axis), 1)
        self.assertAlmostEqual(math.hypot(*readbacks["fastenerAxis"]), 1)

        def radial_and_axial(v):
            axial = sum(a * b for a, b in zip(v, axis))
            return math.dist(v, [n * axial for n in axis]), axial

        for key, should_pass in (("before", False), ("after", True)):
            with self.subTest(pose=key):
                pose = readbacks[key]
                offset = [a - b for a, b in zip(pose["fastenerCenter"], pose["boreCenter"])]
                radial, axial = radial_and_axial(offset)
                host_anchor = [a + b for a, b in zip(datum, readbacks["expectedBoreOffset"])]
                self.assertAlmostEqual(radial, pose["radial"], places=6)
                self.assertLessEqual(abs(axial - readbacks["expectedSeatOffset"]), tolerances["axial"])
                self.assertLessEqual(math.dist(pose["boreCenter"], host_anchor), tolerances["datum"])
                angle = math.degrees(math.acos(sum(a * b for a, b in zip(axis, readbacks["fastenerAxis"]))))
                self.assertLessEqual(angle, tolerances["angleDeg"])
                self.assertEqual(radial <= tolerances["radial"], should_pass)
        for nonclaim in ("clearance", "contact", "travel"):
            self.assertRegex(fastener["outcome"], rf"(?i){nonclaim}.{{0,55}}unmeasured")

    def test_guides_do_not_cite_missing_local_executables(self):
        decisions = ROOT / "grimoire/intake/procedural_decisions.md"
        pattern = r"(?<![\w./-])(?:[\w./-]+/)?[\w-]+\.(?:py|[cm]?js|[cm]?ts|sh|bash|zsh|rb|pl|command|exe|bat|ps1)\b"
        for guide in (decisions, self.MECHANICS, self.EVIDENCE):
            with self.subTest(guide=guide.name):
                text = guide.read_text(encoding="utf-8").replace("$SKILL/", "")
                names = set(re.findall(pattern, text))
                missing = []
                for name in names:
                    if "/" in name:
                        root = guide.parent if name.startswith(".") else ROOT
                        exists = (root / name).is_file()
                    else:
                        exists = any(next((ROOT / subtree).rglob(name), None)
                                     for subtree in ("forge", "runtime", "scripts"))
                    if not exists:
                        missing.append(name)
                self.assertEqual(sorted(missing), [])

    def test_exporter_example_uses_supported_environment_names(self):
        exporter = (ROOT / "runtime/scripts/mesh_export.mjs").read_text(encoding="utf-8")
        setup = self.MECHANICS.read_text(encoding="utf-8").split("## Camera pose", 1)[0]
        for option, old in (("driver", "PLAYWRIGHT_DRIVER"), ("browser", "CHROMIUM")):
            with self.subTest(option=option):
                match = re.search(rf"values\.{option}\s*\|\|\s*process\.env\.(\w+)", exporter)
                self.assertIsNotNone(match, f"no exporter fallback for --{option}")
                self.assertIn(match[1], setup)
                self.assertNotIn(f'"${old}"', setup)

    def test_legacy_view_collapse_cannot_distinguish_thin_plate_from_sheet(self):
        with tempfile.TemporaryDirectory() as scratch:
            work = Path(scratch)

            def view(name, width):
                left = (200 - width) // 2
                return write_png(work / f"{name}.png", 200, 200,
                                 lambda x, y: (0, 0, 0) if left <= x < left + width and 20 <= y < 180
                                 else (255, 255, 255))

            front = view("front", 160)
            for label, width, expected in (("compact", 80, 0), ("plate", 9, 1), ("sheet", 0, 1)):
                with self.subTest(view=label):
                    orbit = view(label, width)
                    result = subprocess.run(
                        [sys.executable, "-B", str(ROOT / "forge/stage4_review/diagnose_render_multi_angle.py"),
                         "--reference", str(front), "--orbit", str(orbit), "--json"],
                        capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, expected, result.stderr)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["collapseRatio"], 0.15)
                    angle, = report["angles"]
                    self.assertAlmostEqual(angle["ratio"], width / 160)
                    self.assertEqual(angle["degenerate"], bool(expected))


AXIAL_ID = "core.procedural.axial-fit"
FASTENER_ID = "core.procedural.fastener-seat"
MECHANICS = "grimoire/build/mechanical_fits.md"
# The same one-view wording the guides are held to in StandaloneGuidance.
ONE_VIEW_AXIS = re.compile(r"(?i)(single|one)[- ]view.{0,100}\b(?:cannot|does not)\b.{0,70}\b(?:coaxial|axis)\b")
FASTENER_DISCLAIMER = "Registration only: matching centres and axes do not show that the parts fit."
FIT_CLAIM = "Matching centres and axes show that the parts fit."
# Bounded to the card's own registration subject, not a general reading of English. A fit claim
# must be denied right after its own subject; a later occurrence starts a separate claim.
REGISTRATION_SUBJECT = re.compile(r"(?i)\bcent(?:re|er)s and axes\b")
REGISTRATION_DENIAL = re.compile(r"(?i)\s+(?:alone\s+)?(?:(?:do|does|can|could|will|would)\s+not|"
                                 r"cannot|never|(?:are|is)\s+not)\b")
FIT_WORD = re.compile(r"(?i)\bfits?\b")


def flat(text: str) -> str:
    return " ".join(text.split())


def read_cards(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def corpus_copy(directory: Path, record_id: str, change) -> Path:
    """A copy of the shipped corpus with one row passed through `change`; every other row keeps its bytes."""
    lines = (ROOT / VOCAB).read_text(encoding="utf-8").splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if json.loads(line)["record_id"] == record_id]
    assert len(hits) == 1, record_id
    row = json.loads(lines[hits[0]])
    change(row)
    lines[hits[0]] = json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
    path = directory / Path(VOCAB).name
    path.write_text("".join(lines), encoding="utf-8")
    return path


def fastener_contract_breaks(cards: list[dict]) -> list[str]:
    """Why the loaded fastener record no longer limits its check to registration; empty when it does."""
    card = next(c for c in cards if c["record_id"] == FASTENER_ID)
    text = flat(" ".join([card["content"], *card["constraints"]]))
    breaks = [] if FASTENER_DISCLAIMER in text else ["disclaimer missing"]
    for sentence in re.split(r"(?<=[.!?;])\s+", text):
        subjects = REGISTRATION_SUBJECT.finditer(sentence)
        subject = next(subjects, None)
        while subject is not None:
            following = next(subjects, None)
            start = subject.end()
            end = following.start() if following is not None else len(sentence)
            if not REGISTRATION_DENIAL.match(sentence, start, end) and FIT_WORD.search(sentence, start, end):
                breaks.append(sentence)
                break
            subject = following
    return breaks


class AxialOneViewLimits(unittest.TestCase):
    """The axial card asks only what one photograph can give, and says what happens when it cannot."""

    HEADING = "Axial length of a revolved part"
    CARD_BLOCKER = "if that length is essential, report that blocker."
    GUIDE_BLOCKER = "If that length is essential, report the blocker instead of adding another view to this lane."

    def setUp(self):
        self.card = next(c for c in load_cards() if c["record_id"] == AXIAL_ID)
        self.rules = {c.split(":", 1)[0]: flat(c) for c in self.card["constraints"] if ":" in c}
        cited = [r["heading"] for r in self.card["source_refs"] if r["path"] == MECHANICS and "heading" in r]
        self.assertEqual(cited, [self.HEADING, "Weak versus perspective projection",
                                 "Reserved points and bare coaxial parts"])
        self.guide = {heading: flat(section(ROOT / MECHANICS, heading)) for heading in cited}

    def test_proof_of_a_shared_axis_and_an_extra_view_are_no_longer_demanded(self):
        text = " ".join(self.rules.values())
        self.assertNotIn("unproven coaxial or circular rims", text.casefold())
        self.assertNotIn("request another view only if the part is essential", text.casefold())
        self.assertNotRegex(text, r"(?i)\brequest\w*\s+(?:another|a second|more|an? (?:extra|additional|new))\s+views?\b")
        self.assertRegex(self.rules["Fallback"], r"(?i)\bsingle-image lane\b.{0,30}\bno (?:extra|additional|other) view\b")
        # The single-image entry it serves asks the user only about permissions, cost or a missing essential fact.
        entry = flat((ROOT / "docs/design/single-image-reconstruction.md").read_text(encoding="utf-8"))
        self.assertRegex(entry, r"Ask only about permissions, cost or a missing essential fact")

    def test_supported_hypothesis_control_yields_only_a_conditional_inference(self):
        guide = self.guide["Axial length of a revolved part"]
        # The cited guide and the card both say one view cannot establish the shared axis.
        self.assertRegex(guide, ONE_VIEW_AXIS)
        conditional = [rule for rule in self.rules.values() if ONE_VIEW_AXIS.search(rule)]
        self.assertEqual(len(conditional), 1, self.rules)
        rule, = conditional
        self.assertRegex(rule, r"(?i)\bsupported but unproved\b.{0,40}\bcircular, coaxial\b")
        self.assertRegex(rule, r"(?i)\bonly a conditional, inferred\b.{0,40}\bratio or interval\b")
        self.assertRegex(rule, r"(?i)\bnever an automatic\b")
        self.assertRegex(guide, r"(?i)a fitted ratio never authorizes automatic application")
        self.assertRegex(self.guide["Reserved points and bare coaxial parts"], r"(?i)conditional on the declared bounds")
        self.assertRegex(guide, r"(?i)no bundled axial interval estimator")
        # A supported model is not contraindicated merely for lacking proof.
        self.assertNotRegex(self.rules["Contraindicated"], r"(?i)\b(?:unproven|unproved|proof|proven)\b")

    def test_unsupported_hypothesis_or_short_arc_control_abstains_and_keeps_the_prior(self):
        guide = self.guide["Axial length of a revolved part"]
        self.assertIn("one rim or a short arc only", self.rules["Contraindicated"])
        self.assertIn("an unsupported circular or coaxial hypothesis", self.rules["Contraindicated"])
        self.assertRegex(guide, r"(?i)only one rim or a short arc is visible, the model's premises lack support")
        fallback = self.rules["Fallback"]
        self.assertRegex(fallback, r"(?i)\bunsupported hypothesis or an arc below the limits\b")
        self.assertRegex(fallback, r"(?i)\babstain, keep the prior profile and mark the axial length unknown\b")
        self.assert_card_blocks_on_essential_length(self.card)
        self.assertRegex(guide, r"(?i)abstain and keep the prior if a limit fails, "
                                r"an assumption or independent check is\s+unsupported")
        self.assertRegex(guide, r"(?i)leave unsupported axial length `unknown`")
        limits = {m["name"]: m["value"] for m in self.card["measurements"]}
        self.assertEqual((limits["minimum supported arc per rim"], limits["minimum samples per rim"]), ("120", "6"))

    def assert_card_blocks_on_essential_length(self, card):
        fallback, = [flat(rule) for rule in card["constraints"] if rule.lstrip().startswith("Fallback:")]
        decision = fallback.partition("mark the axial length unknown;")[2]
        self.assertTrue(decision.startswith(" " + self.CARD_BLOCKER), f"axial card blocker: {fallback}")

    def assert_guide_blocks_on_essential_length(self, path):
        guide = section(path, self.HEADING)
        fallback, = [flat(p) for p in re.split(r"\n[ \t]*\n", guide) if p.lstrip().startswith("**Fallback:**")]
        decision = fallback.partition("Leave unsupported axial length `unknown`.")[2]
        self.assertTrue(decision.startswith(" " + self.GUIDE_BLOCKER), f"axial guide blocker: {fallback}")
        self.assertNotRegex(fallback, r"(?i)\brequest\w*\s+(?:another|a second|more|an? (?:extra|additional|new))\s+views?\b")

    def test_cited_axial_guide_blocks_only_for_essential_length_without_another_view(self):
        self.assert_guide_blocks_on_essential_length(ROOT / MECHANICS)

    def test_card_blocker_depends_on_the_length_even_if_other_text_mentions_it(self):
        wrong = self.CARD_BLOCKER.replace("that length", "the part")
        for wrapped in (False, True):
            for blocker in (self.CARD_BLOCKER, wrong):
                with self.subTest(wrapped=wrapped, blocker=blocker):
                    rules = self.card["constraints"].copy()
                    slot, = [i for i, rule in enumerate(rules) if rule.lstrip().startswith("Fallback:")]
                    replacement = blocker.replace(" is essential, ", " is\n  essential,\t") if wrapped else blocker
                    rules[slot], count = re.subn(r"(?<=unknown; )if [^.]+\.", replacement, flat(rules[slot]))
                    self.assertEqual(count, 1, "mutate the actual fallback decision")
                    decoy = self.CARD_BLOCKER if blocker == wrong else wrong
                    card = {**self.card, "constraints": [*rules, "Neighboring text: " + decoy]}
                    if blocker == wrong:
                        with self.assertRaisesRegex(AssertionError, "axial card blocker:"):
                            self.assert_card_blocks_on_essential_length(card)
                    else:
                        self.assert_card_blocks_on_essential_length(card)

    def test_guide_blocker_rejects_part_requirement_and_second_view_in_the_fallback(self):
        source = ROOT / MECHANICS
        shipped = source.read_text(encoding="utf-8")
        axial = section(source, self.HEADING)
        # Edit after the unknown-length instruction, not any matching text in a nearby section.
        slot = r"(?<=`unknown`\.)\s+If\s+[^.]+\."
        wrong_part = self.GUIDE_BLOCKER.replace("that length", "the part")
        extra_view = "If that length is essential, request a second view and use it in this lane."
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / Path(MECHANICS).name
            for wrapped in (False, True):
                for blocker in (self.GUIDE_BLOCKER, wrong_part, extra_view):
                    with self.subTest(wrapped=wrapped, blocker=blocker):
                        replacement = blocker.replace(" is essential, ", " is\nessential,\t") if wrapped else blocker
                        decoy = self.GUIDE_BLOCKER if blocker != self.GUIDE_BLOCKER else wrong_part
                        changed, count = re.subn(slot, f" {replacement}\n\n{decoy}", axial)
                        self.assertEqual(count, 1, "mutate the actual fallback decision")
                        path.write_text(shipped.replace(axial, changed, 1), encoding="utf-8")
                        if blocker == self.GUIDE_BLOCKER:
                            self.assert_guide_blocks_on_essential_length(path)
                        else:
                            with self.assertRaisesRegex(AssertionError, "axial guide blocker:"):
                                self.assert_guide_blocks_on_essential_length(path)


class FastenerRegistrationOnly(unittest.TestCase):
    """The shipped fastener record must not assert fit alongside its registration-only disclaimer."""

    ADDITIONS = {
        "negated": "Matching centres and axes never show that the parts fit.",
        "pose-only": "Matching centres and axes show only that the two poses agree.",
        "wrapped": "Matching centres and axes\n   alone do not prove\n  a fit.",
        "independent": "Agreement of bore and fastener axes is a registration result, not a seating result.",
    }
    WRAPPED_DISCLAIMER = "Registration only: matching centres and axes\n  do not show that\n  the parts fit."

    def mutate(self, change) -> list[dict]:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        path = corpus_copy(Path(scratch.name), FASTENER_ID, change)
        shipped = (ROOT / VOCAB).read_text(encoding="utf-8").splitlines()
        mutated = path.read_text(encoding="utf-8").splitlines()
        self.assertEqual([i for i, (a, b) in enumerate(zip(shipped, mutated)) if a != b],
                         [CARD_IDS.index(FASTENER_ID)], "only the fastener row may differ")
        return read_cards(path)

    def test_real_card_keeps_the_disclaimer_and_asserts_no_fit(self):
        self.assertEqual(fastener_contract_breaks(load_cards()), [])

    def test_appended_fit_claim_is_rejected_although_the_disclaimer_stays(self):
        def append(row):
            row["content"] += " " + FIT_CLAIM
        cards = self.mutate(append)
        card = next(c for c in cards if c["record_id"] == FASTENER_ID)
        self.assertIn(FASTENER_DISCLAIMER, flat(card["content"]))
        self.assertEqual(fastener_contract_breaks(cards), [FIT_CLAIM])

    def test_mixed_fit_claims_are_rejected_in_either_order(self):
        for wrapped in (False, True):
            for spelling in ("centres", "centers"):
                denial = self.ADDITIONS["negated"].replace("centres", spelling).removesuffix(".")
                claim = FIT_CLAIM.replace("centres", spelling).removesuffix(".")
                for first, second in ((denial, claim), (claim, denial)):
                    with self.subTest(wrapped=wrapped, spelling=spelling, first=first):
                        addition = f"{first}, but {second.lower()}."

                        def append(row):
                            if wrapped:
                                row["content"] = flat(row["content"]).replace(FASTENER_DISCLAIMER,
                                                                              self.WRAPPED_DISCLAIMER)
                            row["content"] += " " + addition

                        cards = self.mutate(append)
                        StandaloneGuidance().assert_fastener_card_limits_the_check_to_registration(cards)
                        self.assertEqual(fastener_contract_breaks(cards), [addition])

    def test_replacing_the_disclaimer_is_still_rejected(self):
        def replace(row):
            self.assertIn(FASTENER_DISCLAIMER, flat(row["content"]))
            row["content"] = flat(row["content"]).replace(FASTENER_DISCLAIMER, "Registration: " + FIT_CLAIM.lower())
        breaks = fastener_contract_breaks(self.mutate(replace))
        self.assertIn("disclaimer missing", breaks)
        self.assertIn("Registration: " + FIT_CLAIM.lower(), breaks)

    def test_wrapped_primary_disclaimer_passes_the_inherited_check_and_this_one(self):
        def wrap(row):
            content = flat(row["content"])
            self.assertEqual(content.count(FASTENER_DISCLAIMER), 1)
            row["content"] = content.replace(FASTENER_DISCLAIMER, self.WRAPPED_DISCLAIMER)
        # Not self.mutate: a shipped card already wrapped this way would leave no row to differ.
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        cards = read_cards(corpus_copy(Path(scratch.name), FASTENER_ID, wrap))
        self.assertEqual([c for c in cards if c["record_id"] != FASTENER_ID],
                         [c for c in load_cards() if c["record_id"] != FASTENER_ID])
        content = next(c for c in cards if c["record_id"] == FASTENER_ID)["content"]
        self.assertNotIn(FASTENER_DISCLAIMER, content)
        self.assertEqual(flat(content).count(FASTENER_DISCLAIMER), 1)
        # The same assertion StandaloneGuidance runs on the shipped card, then the stricter checker.
        StandaloneGuidance().assert_fastener_card_limits_the_check_to_registration(cards)
        self.assertEqual(fastener_contract_breaks(cards), [])

    def test_negated_pose_only_wrapped_and_independent_additions_are_accepted(self):
        for label, addition in self.ADDITIONS.items():
            with self.subTest(label):
                def append(row, addition=addition):
                    row["content"] += " " + addition
                self.assertEqual(fastener_contract_breaks(self.mutate(append)), [])

    def test_honest_registration_clauses_do_not_inherit_another_claim(self):
        denial = self.ADDITIONS["negated"].removesuffix(".")
        pose = self.ADDITIONS["pose-only"].removesuffix(".")
        additions = {
            "pose before denial": f"{pose}, and {denial.lower()}.",
            "pose after denial": f"{denial}, and {pose.lower()}.",
            "two denials": f"{denial}, and matching centers and axes do not prove a fit.",
            "fit in a separate sentence": f"{pose}! Do the parts fit?",
        }
        for label, addition in additions.items():
            with self.subTest(label):
                def append(row):
                    row["content"] += " " + addition
                self.assertEqual(fastener_contract_breaks(self.mutate(append)), [])


if __name__ == "__main__":
    unittest.main()

"""Construction symptom retrieval through the installed-style local search CLI."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = Path("forge/stage1_intake/search_specs.py")
PROFILES = Path("forge/_shared/spec_search_profiles.json")

CONSTRUCTION_QUERIES = (
    ("sleeve", "How do I model a hollow spacer with a shoulder when a plain cylinder plugs the middle?"),
    ("sleeve", "Ống lót có hai cỡ đường kính, làm sao chừa lòng rỗng và vát miệng ở cả hai đầu?"),
    ("sleeve", "Vo dau noi ong bi bit loi; dung hinh the nao de thay ro bac ngoai va lo xuyen tam?"),
    ("plate", "The oval window in my radio face is just a dark patch. How can I cut it through the panel without centering it?"),
    ("plate", "Làm sao khoét cửa lệch tâm trên mặt hộp và giữ mỗi góc bo một kiểu?"),
    ("plate", "Tam mat loa co mep khong deu, lam the nao duc lo that thay vi to den?"),
    ("grip", "The ribs on my control knob merge into a smooth band and drift away from the index mark. How should I model them?"),
    ("grip", "Muốn dựng gân nổi đều quanh núm vặn, làm sao để các rãnh không dính vào nhau?"),
    ("grip", "Rang chong truot tren nap chai bi lech vach chi thi va mat khe khi xoay, dung the nao?"),
    ("sleeve", "My eyepiece housing looks capped from behind. How do I leave a clear passage right through it?"),
    ("sleeve", "Nhìn từ phía sau, vỏ thị kính trông đặc dù đã chừa lỗ ở đầu trước."),
    ("sleeve", "The eyepiece has one highlight across its end instead of two distinct glints on the lips. How should I shape the rims?"),
    ("plate", "I need an oblong vent through the cover, with two corners of the cover rounder than the others."),
    ("plate", "Can I cut a slot through the faceplate and blend its outer corners tangentially into the straight sides?"),
    ("grip", "Tren vong xoay co vach so, lam sao can gan dau tien vao moc so khong?"),
    ("grip", "When I resize the focus collar, its flutes sink in or touch. How do I keep the spacing around its rim?"),
)

# Elliptical see-through panels and individually rounded casing corners, worded without the plate card's
# existing phrasing; each one must rank the plate method among the CLI's top three.
PLATE_SHAPE_QUERIES = (
    "Tấm che có ô trong suốt hình elip lệch về một bên, dựng thế nào?",
    "Mặt trước có ô nhìn xuyên hình elip, làm sao để thấy được phía sau?",
    "mat truoc co o nhin xuyen hinh elip, lam sao de thay duoc phia sau?",
    "The cover's corners are each radiused separately and the microphone cutouts are ellipses.",
    "Phone casing: individually rounded corners, small microphone cutouts shaped like ellipses.",
)

EXISTING_QUERIES = (
    ("core.pbr-roughness", "Why is the glossy highlight narrow but the matte highlight wide?"),
    ("core.attachment-contract", "How do I seat an attached fixture at the parent socket with embed depth?"),
    ("core.uv-strategy", "Which UV strategy suits cylindrical projection instead of an atlas?"),
    ("core.pbr-roughness", "Why does my eyepiece get a tight glossy highlight instead of a broad matte one?"),
    ("core.description-honest-uncertainty-single-image-limits-convention",
     "The back face is occluded in the reference photo. Should I mark its details as undetermined?"),
    ("core.description-drill-down-macro-to-micro-decomposition",
     "Which grimoire guidance breaks an object into a gist, components and primitives?"),
    ("core.shader-mapping-tubegeometry-straps-cables-belts",
     "Which Three.js mesh follows a flexible cable along a 3D curve?"),
)


class DetailSearchTest(unittest.TestCase):
    def setUp(self) -> None:
        # The CLI derives its root from its own path and writes its BM25 cache there.
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.project = Path(scratch.name)
        for relative in (CLI, Path("forge/_shared/spec_search.py"), Path("forge/_shared/console.py"), PROFILES):
            self.stage(relative)
        # Stage every input the profile declares, so a newly registered vocabulary file is searched
        # here exactly as the CLI searches it; a missing required input fails the copy.
        collection = json.loads((ROOT / PROFILES).read_text(encoding="utf-8"))["collections"]["core_3d"]
        for field, optional in (("source_roots", False), ("optional_source_roots", True), ("distilled_records", False)):
            for declared in collection[field]:
                relative = Path(declared)
                self.assertFalse(relative.is_absolute() or ".." in relative.parts, (field, declared))
                if optional and not (ROOT / relative).exists():
                    continue
                self.stage(relative)

    def stage(self, relative: Path) -> None:
        source, target = ROOT / relative, self.project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, ignore=shutil.ignore_patterns(".*", "__pycache__"))
        else:
            shutil.copyfile(source, target)

    def search(self, query: str) -> list[dict]:
        result = subprocess.run(
            [sys.executable, "-B", str(self.project / CLI), "--json", query],
            cwd=self.project,
            env={**os.environ, "IMG2_HOME": str(self.project / ".img2-empty")},
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["matches"]

    def test_construction_symptoms_surface_reviewed_local_methods(self) -> None:
        for method, query in CONSTRUCTION_QUERIES:
            with self.subTest(method=method, query=query):
                matches = {match["record_id"]: match for match in self.search(query)}
                record_id = f"core.construction.{method}"
                self.assertIn(record_id, list(matches))
                match = matches[record_id]
                self.assertTrue(match["source_refs"])
                for ref in match["source_refs"]:
                    source = (ROOT / ref["path"]).resolve()
                    self.assertTrue(source.is_relative_to(ROOT / "grimoire"), ref)
                    headings = re.findall(r"^#{1,6} (.+)$", source.read_text(encoding="utf-8"), re.M)
                    self.assertIn(ref["heading"], headings, ref)
                self.assertTrue(match["evidence_refs"])
                for ref in match["evidence_refs"]:
                    source = (ROOT / ref["ref"]).resolve()
                    self.assertTrue(source.is_relative_to(ROOT / "grimoire") and source.is_file(), ref)

    def test_elliptical_and_individually_rounded_plates_rank_in_top_three(self) -> None:
        for query in PLATE_SHAPE_QUERIES:
            with self.subTest(query=query):
                top = [match["record_id"] for match in self.search(query)][:3]
                self.assertIn("core.construction.plate", top, top)

    def test_existing_material_attachment_and_uv_results_still_surface(self) -> None:
        for record_id, query in EXISTING_QUERIES:
            with self.subTest(query=query):
                matches = [match["record_id"] for match in self.search(query)]
                self.assertEqual(matches[:1], [record_id], matches)


if __name__ == "__main__":
    unittest.main()

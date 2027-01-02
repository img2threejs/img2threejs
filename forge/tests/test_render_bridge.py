import contextlib
import importlib.util
import io
import json
import struct
import sys
import tempfile
import types
import unittest
import zlib
from pathlib import Path
from unittest import mock

from forge.stage4_review.multi_pass import PASS_IDS
from forge.stage4_review.render_bridge import (
    CAPTURE_PLAN,
    init_manifest,
    record_capture,
    validate_manifest,
    write_manifest,
)

ROOT = Path(__file__).resolve().parents[2]
VIEWS = [item["id"] for item in CAPTURE_PLAN]


def write_png(path: Path, width: int = 8, height: int = 8, colour: tuple = (220, 80, 80)) -> None:
    signature = b"\x89PNG\r\n\x1a\n"

    def chunk(kind: bytes, payload: bytes) -> bytes:
        checksum = zlib.crc32(kind)
        checksum = zlib.crc32(payload, checksum) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", checksum)

    rows = b"".join(b"\x00" + bytes(colour) * width for _ in range(height))
    path.write_bytes(
        signature
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


class RenderBridgeTest(unittest.TestCase):
    def test_init_emits_required_camera_batch(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "reference.png"
            write_png(reference)
            manifest_path = root / "manifest.json"
            manifest = init_manifest(reference, "http://127.0.0.1:5173/#/character", manifest_path, (620, 1000), 1.0, "captures")
            self.assertEqual(manifest["schemaVersion"], 1)
            self.assertEqual({item["id"] for item in manifest["captures"]}, {
                "hero", "orbit-plus35", "orbit-minus35", "profile", "rear", "head-hero", "head-threequarter"
            })
            self.assertEqual(manifest["reference"]["sha256"], __import__("hashlib").sha256(reference.read_bytes()).hexdigest())

    def test_record_and_validate_preserve_screenshot_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "reference.png"
            screenshot = root / "captures" / "hero.png"
            screenshot.parent.mkdir()
            write_png(reference)
            write_png(screenshot, 16, 16)
            manifest_path = root / "manifest.json"
            manifest = init_manifest(reference, "http://127.0.0.1:5173", manifest_path, (620, 1000), 1.0, "captures")
            record_capture(manifest_path, manifest, "hero", screenshot, ready_signal=True)
            write_manifest(manifest_path, manifest)
            result = validate_manifest(manifest_path)
            self.assertTrue(result["passed"])
            saved = json.loads(manifest_path.read_text())
            self.assertEqual(saved["captures"][0]["status"], "recorded")
            self.assertEqual(saved["captures"][0]["image"]["width"], 16)

    def test_validate_detects_changed_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            reference = root / "reference.png"
            write_png(reference)
            manifest_path = root / "manifest.json"
            write_manifest(manifest_path, init_manifest(reference, "http://127.0.0.1:5173", manifest_path, (1, 1), 1.0, "captures"))
            reference.write_bytes(reference.read_bytes() + b"changed")
            result = validate_manifest(manifest_path)
            self.assertFalse(result["passed"])
            self.assertTrue(any("hash changed" in error for error in result["errors"]))


class FakeError(Exception):
    pass


class FakeBrowser:
    """Stands in for Playwright, its browser and its page. `colour` is the build of the model on show."""

    def __init__(self, colour=(220, 80, 80), fail_at=None, not_ready=False, no_browser=False, page_errors=(),
                 console_errors=(), stop=FakeError("Timeout 30000ms exceeded."), no_server=False,
                 launch_error="Executable doesn't exist"):
        self.colour, self.fail_at, self.not_ready, self.no_browser = colour, fail_at, not_ready, no_browser
        self.page_errors, self.console_errors, self.stop = page_errors, console_errors, stop
        self.no_server, self.launch_error = no_server, launch_error
        self.handlers, self.shots, self.opened = {}, [], False

    def __enter__(self):
        self.chromium = self
        return self

    def __exit__(self, *_):
        return None

    def launch(self, **_):
        self.opened = True
        if self.no_browser:
            raise FakeError(self.launch_error)
        return self

    def new_context(self, **_):
        return self

    def new_page(self):
        return self

    def on(self, event, handler):
        self.handlers[event] = handler

    def goto(self, *_, **__):
        if self.no_server:
            raise FakeError("net::ERR_CONNECTION_REFUSED")

    def report(self):
        for error in self.page_errors:
            self.handlers["pageerror"](error)
        for error in self.console_errors:
            self.handlers["console"](types.SimpleNamespace(type="error", text=error))

    def wait_for_function(self, *_, **__):
        if self.not_ready or self.fail_at is None:
            self.report()
        if self.not_ready:
            raise self.stop

    def evaluate(self, script, *_):
        if "canvas.width" in script:
            return {"width": 8, "height": 8}
        return {"ok": True, "capturePass": True}

    def locator(self, _):
        return self

    def screenshot(self, path, **_):
        if len(self.shots) + 1 == self.fail_at:
            self.report()
            raise self.stop
        self.shots.append(Path(path).relative_to(self.root).as_posix())
        write_png(Path(path), colour=self.colour)

    def close(self):
        return None


class PlaywrightCaptureTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.path = self.root / "manifest.json"
        write_png(self.root / "reference.png")
        write_manifest(self.path, init_manifest(
            self.root / "reference.png", "http://127.0.0.1:5173", self.path, (8, 8), 1.0, "captures"))
        spec = importlib.util.spec_from_file_location("capture_adapter", ROOT / "scripts/capture_threejs_playwright.py")
        self.adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.adapter)

    def use_v2(self):
        manifest = self.saved()
        manifest["fidelityTrack"] = "glb-mediated-v2"
        manifest["reference"] |= {"kind": "glb", "browserUrl": "/reference.glb"}
        for item in manifest["captures"]:
            item["reference"] = {
                "path": f"reference/{item['id']}.png",
                "status": "pending",
                "passes": {name: {"path": f"reference/{item['id']}/{name}.png", "status": "pending"}
                           for name in PASS_IDS},
            }
        write_manifest(self.path, manifest)

    def saved(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def recorded(self, reference=False) -> list:
        items = self.saved()["captures"]
        return [item["id"] for item in items if (item["reference"] if reference else item)["status"] == "recorded"]

    def run_adapter(self, browser, *arguments) -> tuple:
        browser.root = self.root
        api = types.ModuleType("playwright.sync_api")
        api.Error, api.sync_playwright = FakeError, lambda: browser
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(sys.modules, {"playwright": types.ModuleType("playwright"), "playwright.sync_api": api}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = self.adapter.main(["--manifest", str(self.path), *arguments])
        return code, out.getvalue(), err.getvalue()

    def test_a_timeout_keeps_the_views_that_were_done(self):
        code, _, error = self.run_adapter(FakeBrowser(fail_at=3, page_errors=["RangeError: out of memory"]))
        self.assertEqual(code, 2)
        self.assertEqual(self.recorded(), VIEWS[:2])
        self.assertTrue(all(item["screenshotSha256"] for item in self.saved()["captures"][:2]))
        self.assertIn(f"at view {VIEWS[2]}", error)
        self.assertIn("Playwright capture failed: Timeout 30000ms exceeded.", error)
        self.assertIn("RangeError: out of memory", error)
        self.assertEqual(self.saved()["evidence"]["consoleErrors"], ["RangeError: out of memory"])
        self.assertTrue(validate_manifest(self.path)["passed"])
        self.assertFalse(validate_manifest(self.path, require_complete=True)["passed"])

    def test_a_killed_run_keeps_the_views_that_were_done(self):
        with self.assertRaises(KeyboardInterrupt):
            self.run_adapter(FakeBrowser(fail_at=3, stop=KeyboardInterrupt()))
        self.assertEqual(self.recorded(), VIEWS[:2])

    def test_a_page_that_never_becomes_ready_says_why(self):
        code, _, error = self.run_adapter(FakeBrowser(
            not_ready=True, page_errors=["TypeError: createModel is not a function"], console_errors=["404 model.ts"]))
        self.assertEqual(code, 2)
        self.assertIn("did not become ready", error)
        self.assertIn("createModel is not a function", error)
        self.assertIn("404 model.ts", error)
        self.assertNotIn("--missing", error)
        self.assertEqual(self.recorded(), [])
        self.assertEqual(
            self.saved()["evidence"]["consoleErrors"], ["404 model.ts", "TypeError: createModel is not a function"])

    def test_text_from_the_page_is_bounded_when_printed(self):
        noise = [f"frame {index} \x1b[31m\n" + "x" * 5000 for index in range(200)]
        _, _, error = self.run_adapter(FakeBrowser(not_ready=True, page_errors=noise))
        self.assertLess(len(error), 3000)
        self.assertNotIn("\x1b", error)
        self.assertIn("195 more", error)
        self.assertEqual(len(self.saved()["evidence"]["consoleErrors"]), 200)

    def test_missing_captures_only_the_rest(self):
        self.run_adapter(FakeBrowser(fail_at=3))
        before = self.saved()["captures"][:2]
        browser = FakeBrowser()
        code, out, _ = self.run_adapter(browser, "--missing")
        self.assertEqual(code, 0)
        self.assertEqual(browser.shots, [f"captures/{view}.png" for view in VIEWS[2:]])
        self.assertEqual((json.loads(out)["captured"], json.loads(out)["kept"]), (VIEWS[2:], VIEWS[:2]))
        self.assertEqual(self.saved()["captures"][:2], before)
        self.assertTrue(validate_manifest(self.path, require_complete=True)["passed"])

    def test_missing_takes_changed_and_deleted_files_again(self):
        self.run_adapter(FakeBrowser())
        write_png(self.root / "captures/profile.png", 9, 9)
        (self.root / "captures/rear.png").unlink()
        browser = FakeBrowser()
        self.assertEqual(self.run_adapter(browser, "--missing", "--capture-id", "hero", "--capture-id", "rear")[0], 0)
        self.assertEqual(browser.shots, ["captures/rear.png"])
        browser = FakeBrowser()
        self.assertEqual(self.run_adapter(browser, "--missing")[0], 0)
        self.assertEqual(browser.shots, ["captures/profile.png"])
        self.assertTrue(validate_manifest(self.path, require_complete=True)["passed"])

    def test_missing_with_nothing_missing_opens_no_browser(self):
        self.run_adapter(FakeBrowser())
        before, browser = self.path.read_bytes(), FakeBrowser()
        code, out, _ = self.run_adapter(browser, "--missing")
        self.assertEqual((code, json.loads(out)["captured"], browser.opened), (0, [], False))
        self.assertEqual(self.path.read_bytes(), before)

    def test_the_default_captures_everything_again(self):
        self.run_adapter(FakeBrowser())
        old = [item["screenshotSha256"] for item in self.saved()["captures"]]
        browser = FakeBrowser(colour=(10, 20, 30))
        code, out, _ = self.run_adapter(browser)
        self.assertEqual((code, len(browser.shots)), (0, len(VIEWS)))
        self.assertEqual(list(json.loads(out)), ["captured", "mode", "browser", "consoleErrors"])
        self.assertTrue(all(a != b["screenshotSha256"] for a, b in zip(old, self.saved()["captures"])))

    def test_views_of_the_build_before_do_not_survive_a_failed_recapture(self):
        for failure in ({"fail_at": 3}, {"not_ready": True}):
            with self.subTest(failure):
                self.run_adapter(FakeBrowser())
                self.assertEqual(self.run_adapter(FakeBrowser(colour=(10, 20, 30), **failure))[0], 2)
                browser = FakeBrowser(colour=(10, 20, 30))
                self.run_adapter(browser, "--missing")
                self.assertEqual(len({item["screenshotSha256"] for item in self.saved()["captures"]}), 1)
                self.assertEqual(len(browser.shots), 5 if "fail_at" in failure else 7)

    def test_a_run_that_never_had_a_browser_or_a_valid_id_changes_nothing(self):
        self.run_adapter(FakeBrowser())
        before = self.path.read_bytes()
        code, _, error = self.run_adapter(FakeBrowser(no_browser=True))
        self.assertEqual(code, 2)
        self.assertIn("while starting the browser", error)
        self.assertEqual(self.run_adapter(FakeBrowser(), "--capture-id", "hero", "--capture-id", "typo")[0], 2)
        self.assertEqual(self.path.read_bytes(), before)

    def test_a_server_that_is_not_running_costs_no_recorded_view(self):
        self.run_adapter(FakeBrowser())
        code, _, error = self.run_adapter(FakeBrowser(no_server=True))
        self.assertEqual((code, self.recorded()), (2, VIEWS))
        self.assertIn("while opening the page: Playwright capture failed: net::ERR_CONNECTION_REFUSED", error)
        self.assertTrue(validate_manifest(self.path, require_complete=True)["passed"])

    def test_the_reason_a_browser_did_not_start_is_printed_whole(self):
        log = "\n".join(["<launching> chrome", *(f"--disable-feature-{index}" for index in range(200)),
                         "error while loading shared libraries: libnspr4.so"])
        self.assertIn(log, self.run_adapter(FakeBrowser(no_browser=True, launch_error=log))[2])

    def test_the_first_failure_is_told_even_if_the_manifest_cannot_be_saved(self):
        real = self.adapter.write_manifest
        def full_disk(path, manifest):
            if any(item["status"] == "recorded" for item in manifest["captures"]):
                raise OSError(28, "No space left on device")
            real(path, manifest)
        self.adapter.write_manifest = full_disk
        error = self.run_adapter(FakeBrowser(fail_at=1, page_errors=["bad \ud83d end"]))[2]
        self.assertIn("Timeout 30000ms exceeded.", error)
        self.assertEqual(self.saved()["evidence"]["consoleErrors"], ["bad ? end"])
        error = self.run_adapter(FakeBrowser(fail_at=2, page_errors=["TypeError: x"]))[2]
        self.assertIn(f"at view {VIEWS[0]}", error)
        self.assertIn("the manifest could not be saved: [Errno 28] No space left on device", error)
        self.assertIn("recorded in this run: none", error)

    def test_a_failure_without_text_is_named(self):
        self.assertIn("MemoryError", self.run_adapter(FakeBrowser(fail_at=1, stop=MemoryError()))[2])

    def test_console_errors_still_exit_1(self):
        code, out, _ = self.run_adapter(FakeBrowser(console_errors=["404 wood.png"]))
        self.assertEqual((code, json.loads(out)["consoleErrors"]), (1, ["404 wood.png"]))
        self.assertEqual(self.recorded(), VIEWS)
        self.assertEqual({tuple(item["consoleErrors"]) for item in self.saved()["captures"]}, {("404 wood.png",)})
        self.assertFalse(validate_manifest(self.path)["passed"])

    def test_a_v2_view_counts_only_with_all_its_passes(self):
        self.use_v2()
        for mode, folder in (("procedural", "captures"), ("reference", "reference")):
            with self.subTest(mode):
                reference = mode == "reference"
                code, _, error = self.run_adapter(FakeBrowser(fail_at=6 + 3), "--mode", mode)
                self.assertEqual(code, 2)
                self.assertIn(f"at view {VIEWS[1]}, pass {PASS_IDS[2]}", error)
                self.assertEqual(self.recorded(reference), VIEWS[:1])
                half = self.saved()["captures"][1]
                half = half["reference"] if reference else half
                self.assertEqual({item["status"] for item in half["passes"].values()}, {"pending"})
                (self.root / folder / VIEWS[0] / "depth.png").unlink()
                browser = FakeBrowser()
                self.assertEqual(self.run_adapter(browser, "--missing", "--mode", mode)[0], 0)
                self.assertEqual(len(browser.shots), len(VIEWS) * len(PASS_IDS))
                self.assertEqual(self.recorded(reference), VIEWS)
                browser = FakeBrowser()
                self.run_adapter(browser, "--missing", "--mode", mode)
                self.assertEqual(browser.shots, [])

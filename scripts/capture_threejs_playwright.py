#!/usr/bin/env python3
"""Optional Playwright adapter for the Python↔Three.js render bridge.

The target page must expose:

    window.__IMG2THREEJS_READY__ = true
    window.__IMG2THREEJS_CAPTURE__.setCamera(cameraSpec)

The adapter captures the actual browser canvas/viewport. It never renders a
replacement scene in Python and fails closed when the runtime contract is absent.

Each finished view is saved in the manifest at once, so a later failure keeps it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from forge._shared.console import use_utf8_output  # noqa: E402
from forge.stage4_review.render_bridge import (  # noqa: E402
    clear_capture,
    find_capture,
    manifest_path,
    needs_capture,
    read_manifest,
    record_capture,
    record_capture_pass,
    record_reference_capture,
    PASS_IDS,
    write_manifest,
)


def page_text(text: str, limit: int = 300) -> str:
    """One printable line of bounded length: the page can write anything here, terminal codes included."""
    line = " ".join("".join(char if char.isprintable() else " " for char in text).split())
    return line if len(line) <= limit else f"{line[: limit // 2]} ... {line[-(limit // 2) :]}"


def storable(text: str) -> str:
    """A page can log half a surrogate pair, which no UTF-8 file can hold."""
    return text.encode("utf-8", "replace").decode("utf-8")


def describe_errors(label: str, errors: list[str], limit: int = 5) -> list[str]:
    distinct = list(dict.fromkeys(page_text(error) for error in errors))
    lines = [f"{label} (text from the page): {error}" for error in distinct[:limit]]
    if len(distinct) > limit:
        lines.append(f"{label}: {len(distinct) - limit} more in the manifest under evidence.consoleErrors")
    return lines


def capture(
    manifest_path_value: Path, capture_ids: list[str], headed: bool, timeout_ms: int, mode: str, missing: bool = False
) -> dict:
    try:
        from playwright.sync_api import Error as PlaywrightError  # type: ignore[import-not-found]
        from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError(
            "Playwright is not installed. Install it in an isolated environment "
            "(`python3 -m pip install playwright` and `playwright install chromium`) "
            "or use the existing Chrome DevTools MCP adapter."
        ) from exc

    manifest = read_manifest(manifest_path_value)
    runtime = manifest.get("runtime", {})
    viewport = runtime.get("viewport", [620, 1000])
    dpr = float(runtime.get("devicePixelRatio", 1))
    url = str(runtime.get("url", ""))
    if not url:
        raise ValueError("manifest runtime.url is missing")
    reference = manifest.get("reference", {})
    fidelity_v2 = manifest.get("fidelityTrack") == "glb-mediated-v2"
    if mode == "reference":
        if reference.get("kind") != "glb":
            raise ValueError("--mode reference requires a GLB reference manifest")
        if not reference.get("browserUrl"):
            raise ValueError("GLB reference manifest needs reference.browserUrl for the browser adapter")
    selected = capture_ids or [str(item["id"]) for item in manifest.get("captures", [])]
    console_errors: list[str] = []
    page_errors: list[str] = []
    browser_info: dict = {}
    is_reference = mode == "reference"
    chosen = selected
    if missing:
        selected = [
            item for item in chosen if needs_capture(manifest_path_value, manifest, item, reference=is_reference)
        ]
        if not selected:
            return {"captured": [], "kept": chosen, "mode": mode, "browser": browser_info, "consoleErrors": []}
    for capture_id in selected:
        find_capture(manifest, capture_id)
    done: list[str] = []
    opened = False
    step = "while starting the browser"

    def save() -> None:
        manifest.setdefault("evidence", {})["browser"] = browser_info
        manifest["evidence"]["consoleErrors"] = console_errors + page_errors
        write_manifest(manifest_path_value, manifest)

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=not headed)
            browser_info = {"adapter": "playwright", "browser": "chromium", "headless": not headed}
            context = browser.new_context(
                viewport={"width": int(viewport[0]), "height": int(viewport[1])},
                device_scale_factor=dpr,
            )
            page = context.new_page()
            page.on("pageerror", lambda error: page_errors.append(storable(str(error))))
            page.on(
                "console",
                lambda message: console_errors.append(storable(message.text)) if message.type == "error" else None,
            )
            step = "while opening the page"
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
            opened = True
            # These views are wanted anew. If the run stops half way, what an older build left behind must
            # not stand as recorded: validate would accept the mix and --missing would skip it.
            for capture_id in selected:
                clear_capture(manifest, capture_id, reference=is_reference)
            save()
            step = "before the first view: the page did not become ready (window.__IMG2THREEJS_READY__)"
            page.wait_for_function("() => Boolean(window.__IMG2THREEJS_READY__)", timeout=timeout_ms)

            step = "before the first view, at the capture contract of the page"
            if fidelity_v2:
                pass_contract = page.evaluate(
                    "() => ({capturePass: typeof window.__IMG2THREEJS_CAPTURE__?.capturePass === 'function'})"
                )
                if not pass_contract.get("capturePass"):
                    raise RuntimeError(
                        "GLB-mediated-v2 route must expose "
                        "window.__IMG2THREEJS_CAPTURE__.capturePass({passId, mode})"
                    )

            mode_result = page.evaluate(
                """
                async ({mode, reference}) => {
                  const api = window.__IMG2THREEJS_CAPTURE__;
                  if (mode !== 'reference') return {ok: true};
                  if (!api || typeof api.setReferenceMode !== 'function') {
                    return {ok: false, reason: 'window.__IMG2THREEJS_CAPTURE__.setReferenceMode is missing'};
                  }
                  await api.setReferenceMode({kind: 'glb', url: reference.browserUrl});
                  return {ok: true};
                }
                """,
                {"mode": mode, "reference": reference},
            )
            if not mode_result.get("ok"):
                raise RuntimeError(str(mode_result.get("reason", "reference mode contract failed")))

            for capture_id in selected:
                step = f"at view {capture_id}"
                capture_spec = find_capture(manifest, capture_id)
                result = page.evaluate(
                    """
                    async (camera) => {
                      const api = window.__IMG2THREEJS_CAPTURE__;
                      if (!api || typeof api.setCamera !== 'function') {
                        return {ok: false, reason: 'window.__IMG2THREEJS_CAPTURE__.setCamera is missing'};
                      }
                      await api.setCamera(camera);
                      return {ok: true};
                    }
                    """,
                    capture_spec,
                )
                if not result.get("ok"):
                    raise RuntimeError(str(result.get("reason", "camera contract failed")))
                page.evaluate(
                    """
                    async (frames) => {
                      for (let i = 0; i < frames; i += 1) {
                        await new Promise((resolve) => requestAnimationFrame(resolve));
                      }
                    }
                    """,
                    2,
                )
                canvas = page.evaluate(
                    """
                    () => {
                      const canvas = document.querySelector('canvas');
                      return canvas ? {width: canvas.width, height: canvas.height} : null;
                    }
                    """
                )
                if not canvas or canvas["width"] <= 0 or canvas["height"] <= 0:
                    raise RuntimeError("Three.js canvas has zero dimensions")
                if mode == "reference":
                    reference_spec = capture_spec.get("reference")
                    if not isinstance(reference_spec, dict) or not reference_spec.get("path"):
                        raise RuntimeError(f"capture {capture_id} has no GLB reference path")
                    screenshot = manifest_path(manifest_path_value, str(reference_spec["path"]))
                else:
                    screenshot = manifest_path(manifest_path_value, str(capture_spec["path"]))
                screenshot.parent.mkdir(parents=True, exist_ok=True)
                pass_paths: dict[str, Path] = {}
                if fidelity_v2:
                    target = capture_spec["reference"] if is_reference else capture_spec
                    for pass_id in PASS_IDS:
                        step = f"at view {capture_id}, pass {pass_id}"
                        pass_path = screenshot
                        if pass_id != "beauty":
                            pass_path = manifest_path(manifest_path_value, str(target["passes"][pass_id]["path"]))
                            pass_path.parent.mkdir(parents=True, exist_ok=True)
                        pass_result = page.evaluate(
                            """
                            async ({passId, mode}) => {
                              const api = window.__IMG2THREEJS_CAPTURE__;
                              const result = await api.capturePass({passId, mode});
                              return result || {ok: true};
                            }
                            """,
                            {"passId": pass_id, "mode": mode},
                        )
                        if pass_result.get("ok") is False:
                            raise RuntimeError(str(pass_result.get("reason", f"{pass_id} pass failed")))
                        # The capture contract may return a selector when the route has a
                        # dedicated pass canvas; default to the target Three.js canvas.
                        selector = str(pass_result.get("selector", "canvas"))
                        page.locator(selector).screenshot(path=str(pass_path))
                        pass_paths[pass_id] = pass_path
                else:
                    page.screenshot(path=str(screenshot), full_page=False)
                ready_value = page.evaluate("() => window.__IMG2THREEJS_READY__")

                # Passes first: the view itself only counts as recorded when all of them are.
                for pass_id, pass_path in pass_paths.items():
                    record_capture_pass(
                        manifest_path_value, manifest, capture_id, pass_id, pass_path, reference=is_reference
                    )
                if is_reference:
                    record_reference_capture(
                        manifest_path_value,
                        manifest,
                        capture_id,
                        screenshot,
                        ready_signal=ready_value,
                        console_errors=console_errors + page_errors,
                    )
                else:
                    record_capture(
                        manifest_path_value,
                        manifest,
                        capture_id,
                        screenshot,
                        ready_signal=ready_value,
                        console_errors=console_errors + page_errors,
                        browser_snapshot={"canvas": canvas},
                    )
                save()
                done.append(capture_id)

            step = "after the last view, while closing the browser"
            browser.close()
    except Exception as exc:
        cause = str(exc) or type(exc).__name__
        # Before the page is open the text is the browser's own: its reason can stand at the end of a long log.
        cause = page_text(cause, 1000) if opened else cause
        prefix = "Playwright capture failed: " if isinstance(exc, PlaywrightError) else ""
        lines = [f"capture stopped {step}: {prefix}{cause}"]
        if browser_info:
            try:
                save()
            except (OSError, ValueError) as unsaved:
                lines.append(f"the manifest could not be saved: {unsaved}")
            lines += describe_errors("page error", page_errors) + describe_errors("console error", console_errors)
            lines.append(f"recorded in this run: {', '.join(done) or 'none'} ({len(done)} of {len(selected)})")
            if 0 < len(done) < len(selected):
                lines.append("add --missing to capture only the rest, if the model has not changed since")
        raise RuntimeError("\n".join(lines)) from exc

    save()
    errors = console_errors + page_errors
    result = {"captured": selected, "mode": mode, "browser": browser_info, "consoleErrors": errors}
    if missing:
        result["kept"] = [item for item in chosen if item not in selected]
    return result


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--capture-id", action="append", default=[], help="capture only this id; repeatable")
    parser.add_argument(
        "--missing",
        action="store_true",
        help="capture only the views that are not recorded or whose file changed; for the same build of the model only",
    )
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--timeout-ms", type=int, default=30000)
    parser.add_argument("--mode", choices=("procedural", "reference"), default="procedural")
    args = parser.parse_args(argv)
    try:
        result = capture(
            args.manifest.expanduser().resolve(), args.capture_id, args.headed, args.timeout_ms, args.mode, args.missing
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if not result["consoleErrors"] else 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    use_utf8_output()
    raise SystemExit(main(sys.argv[1:]))

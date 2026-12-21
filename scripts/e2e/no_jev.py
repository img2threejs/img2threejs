#!/usr/bin/env python3
"""Offline classic/textured acceptance in an empty host home, not visual qualification."""
from __future__ import annotations

import argparse
import errno
import json
import os
from pathlib import Path
import pty
import re
import select
import shlex
import shutil
import signal
import sys
import tempfile
import time

from provision_home import sanitized_environment, subprocess_runner

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "forge/tests"))
from textured_support import FIXTURE_SCRIPT, png_dimensions  # noqa: E402

AUTH_ERROR = re.compile(r"img2-jev login|credential[- ](?:missing|rejected|storage[- ]error)|jev-account-present", re.I)
MODEL = "fixture:offline-review"
RUN_ID = "no-jev-e2e"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run(argv, env, cwd, expected=(0,)):
    argv = [str(arg) for arg in argv]
    code, stdout, stderr = subprocess_runner(argv, env=env, cwd=cwd, timeout=180)
    log_command(argv, stdout + stderr, code, expected)
    return stdout


def log_command(argv, output, code, expected):
    print(f"$ {shlex.join(argv)}\n{output.rstrip()}\nexit={code}", flush=True)
    require(not AUTH_ERROR.search(output), "a default path printed an optional provider credential/login error")
    require(code in expected, "command exited unexpectedly")


def tty_command(argv, env, cwd, phrase):
    argv = [str(arg) for arg in argv]
    pid, master = pty.fork()
    if pid == 0:
        os.chdir(cwd)
        os.execve(argv[0], argv, env)
    deadline = time.monotonic() + 15
    result = bytearray()
    prompted = False
    try:
        while select.select([master], [], [], max(0, deadline - time.monotonic()))[0]:
            try:
                data = os.read(master, 4096)
            except OSError as error:
                if error.errno != errno.EIO:  # Linux returns EIO after the slave closes.
                    raise
                data = b""
            if not data:
                break
            result.extend(data)
            if not prompted and b"to confirm: " in result:
                os.write(master, (phrase + "\n").encode())
                prompted = True
        else:
            os.kill(pid, signal.SIGKILL)
    finally:
        os.close(master)
        _, status = os.waitpid(pid, 0)
    output = result.decode("utf-8", "replace")
    log_command(argv, output, os.waitstatus_to_exitcode(status), (0,))
    require(prompted, "the real controlling terminal never requested confirmation")
    return json.loads(output.splitlines()[-1])


def forge(workspace, env, tool, *args, expected=(0,)):
    return run([sys.executable, ROOT / "forge" / tool, *args], env, workspace, expected)


def textured(workspace, env, bpy_python):
    def cli(tool, *args):
        return forge(workspace, env, f"textured/{tool}.py", *args)

    def mark(step, receipt):
        require((workspace / receipt).is_file(), f"missing {step} evidence")
        forge(workspace, env, "state.py", "mark", step, "--evidence", receipt)

    run([bpy_python, "-I", "-B", "-c", FIXTURE_SCRIPT, "fixture.glb"], env, workspace)
    cli("normalize", "--model", "fixture.glb", "--out-glb", "reference.glb", "--out", "reference-normalize.json")
    cli("render", "--glb", "reference.glb", "--out-dir", "source-views", "--receipt", "reference-render.json",
        "--width", "320", "--height", "320", "--samples", "4", "--only", "front")
    shutil.copyfile(workspace / "source-views/front.png", workspace / "ref.png")
    forge(workspace, env, "state.py", "init", "--profile", "textured", "--max-generations", "1", "--reference", "ref.png")
    forge(workspace, env, "stage1_intake/check_reference_admission.py", "ref.png", "--out", "admission.json")
    mark("reference-admission", "admission.json")
    gen = Path(".img2threejs/textured/gen-1")
    cli("generate", "record", "--gen", "1", "--input", "ref.png", "--task-id", "owned-local-fixture",
        "--tool", "fixture:bpy", "--model", "checker-ellipsoid", "--scenario", "offline", "--credits", "0",
        "--model-file", "fixture.glb", "--note", "Owned offline test fixture; no external generator ran.")
    mark("generate", gen / "generate.json")
    cli("inspect", "--gen", "1")
    mark("inspect", gen / "inspect.json")
    cli("normalize", "--gen", "1")
    mark("normalize", gen / "normalize.json")
    cli("render", "--gen", "1", "--width", "320", "--height", "320", "--samples", "2",
        "--only", "front", "--only", "left34", "--only", "right34")
    mark("render", gen / "render.json")
    next_step = forge(workspace, env, "next.py", "--state", ".img2threejs/state.json")
    require("attest-host-model" in next_step and "likeness.py run" not in next_step, "next step does not lead with host review")
    cli("sheet", "--gen", "1", "--reference", "ref.png")
    cli("likeness", "questions", "--gen", "1")
    route = [sys.executable, ROOT / "forge/route.py"]
    flags = ["--workspace", ".", "--run-id", RUN_ID]
    grant = tty_command([*route, "attest-host-model", *flags, "--image", "ref.png", "--model-id", MODEL,
                        "--token-budget", "64000", "--purpose", "quality-review", "--accept-image-disclosure"],
                        env, workspace, f"attest {RUN_ID} {MODEL}")
    require(grant["presentedAsJev"] is False and grant["decider"] == f"model:{MODEL}", "wrong grant provenance")
    questions = read_json(workspace / gen / "likeness-questions.json")["questions"]
    # Deterministic test inputs for repeat renders of an owned fixture; not live model observations.
    answers = {key: {"choice": "same", "score": 3, "noul": 0}[row["type"]] for key, row in questions.items()}
    (workspace / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
    cli("likeness", "record-model-answers", "--gen", "1", "--model-id", MODEL, "--run-id", RUN_ID,
        "--reference", "ref.png", "--answers", "answers.json")
    mark("likeness", gen / "likeness.json")
    cli("decide")
    cli("deliver", "--reference", "ref.png")
    final = workspace / gen.parent / "final"
    delivery = read_json(final / "delivery.json")
    require(delivery["decider"] == f"model:{MODEL}" and delivery["generation"] == 1, "wrong accepted delivery")
    with (final / "model.glb").open("rb") as stream:
        require(stream.read(4) == b"glTF", "delivery is not a GLB")
    require(png_dimensions(final / "comparison.png") == (1568, 784), "unreadable comparison dimensions")
    for view in ("front", "left34", "right34"):
        require(png_dimensions(final / "renders" / f"{view}.png") == (320, 320), f"unreadable {view} render")
    require(not (final.parent / "jev-tokens.jsonl").exists(), "unexpected paid provider use")
    tty_command([*route, "revoke-host-model", *flags], env, workspace, f"revoke {RUN_ID}")
    refusal = forge(workspace, env, "textured/deliver.py", "--reference", "ref.png", expected=(2,))
    require(not refusal, "revoked delivery unexpectedly wrote to stdout")


def procedural(workspace, env, args):
    shutil.copyfile(args.classic_spec, workspace / "spec.json")
    shutil.copyfile(args.classic_reference, workspace / "ref.png")
    forge(workspace, env, "state.py", "init", "--domain", "generic", "--reference", "ref.png", "--spec", "spec.json")
    state = read_json(workspace / ".img2threejs/state.json")
    require(state["profile"] == "generic", "unexpected generator in the isolated home")
    forge(workspace, env, "next.py", "--state", ".img2threejs/state.json")
    forge(workspace, env, "stage2_spec/validate_sculpt_spec.py", "spec.json", "--strict-quality")
    forge(workspace, env, "stage3_build/generate_threejs_factory.py", "spec.json", "--out", "model.ts")
    run([args.node, Path(__file__).with_name("no_jev_capture.mjs").resolve(), args.node_modules, args.chromium,
         args.classic_assets or workspace], env, workspace)
    require(all(png_dimensions(workspace / name) == (512, 512)
                for name in ("view-0.png", "view-90.png", "view-180.png", "view-270.png", "stripped.png")),
            "unreadable browser screenshot dimensions")
    body = forge(workspace, env, "stage4_review/diagnose_render.py", "--reference", "ref.png", "--render", "view-0.png",
                 "--map-stripped-render", "stripped.png", "--spec", "spec.json", "--pass-id", "blockout", "--in-place", "--json",
                 expected=(0, 1))
    (workspace / "diagnosis.json").write_text(body, encoding="utf-8")
    iou = json.loads(body)["checks"]["silhouetteIoU"]
    forge(workspace, env, "stage4_review/make_comparison_sheet.py", "--reference", "ref.png", "--render", "view-0.png",
          "--out", "comparison.png")
    forge(workspace, env, "stage4_review/append_review.py", "spec.json", "--pass-id", "blockout", "--action", "request-input",
          "--fidelity", str(iou), "--summary", "Offline smoke; silhouette IoU only. No semantic approval.",
          "--reference-screenshot", "ref.png", "--render-screenshot", "view-0.png", "--comparison-image", "comparison.png",
          "--map-stripped-render", "stripped.png", "--require-screenshot-files", "--in-place")
    reviewed = read_json(workspace / "spec.json")
    require(reviewed["reviewHistory"][-1]["action"] == "request-input" and not reviewed["sculptPipeline"]["completedPasses"],
            "classic smoke incorrectly claimed acceptance")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("out", "bpy-python", "node", "node-modules", "chromium", "classic-spec", "classic-reference"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--classic-assets", type=Path, help="Directory of the fixture's server-relative render textures")
    args = parser.parse_args()
    for name, path in vars(args).items():
        if isinstance(path, Path):
            # Preserve the bpy venv interpreter path instead of resolving its symlink.
            setattr(args, name, path.expanduser().absolute())
    args.out.mkdir(parents=True, exist_ok=False)
    tx = args.out / "textured"
    tx.mkdir()
    classic = args.out / "classic"
    classic.mkdir()
    with tempfile.TemporaryDirectory(prefix="img2-no-jev-") as temp:
        root = Path(temp).resolve()
        env = sanitized_environment(root, args.node)
        env.update(IMG2_HOME=str(root / "home/.img2"), IMG2_BLENDER_PYTHON=str(args.bpy_python), PYTHONNOUSERSITE="1")
        Path(env["HOME"]).mkdir()
        Path(env["TMPDIR"]).mkdir(parents=True)
        textured(tx, env, args.bpy_python)
        procedural(classic, env, args)
    print(f"PASS: real bpy fixture delivered; classic browser capture reached review; no Jev login/credential errors. Artifacts: {args.out}")


if __name__ == "__main__":
    main()

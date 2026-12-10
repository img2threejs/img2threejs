#!/usr/bin/env python3
"""Tests for the MiniMax VLM sampler. The network boundary is stubbed — no real endpoint,
no API key, no token. Request construction and response parsing are exercised in isolation."""

from __future__ import annotations

import base64
import json
import sys
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "stage4_review"))

from vlm_provider_minimax import (  # noqa: E402
    CRITERIA,
    DEFAULT_MODEL,
    MiniMaxConfig,
    MiniMaxSamplerError,
    build_request,
    config_from_env,
    encode_image_data_url,
    make_sampler,
    parse_sample,
)


def _response(content: str) -> dict:
    return {"choices": [{"message": {"content": content}}]}


def _good_scores(claimed: str = "cup") -> dict:
    return {"objectness": 0.9, "semantic": 0.88, "structural": 0.86,
            "specular": 0.85, "claimedClass": claimed, "matchesTarget": True}


class MiniMaxConfigTest(unittest.TestCase):
    def test_region_endpoints(self):
        glob = MiniMaxConfig(api_key="k", region="global_en")
        self.assertEqual(glob.endpoint(), "https://api.minimax.io/v1/chat/completions")
        cn = MiniMaxConfig(api_key="k", region="cn_zh")
        self.assertEqual(cn.endpoint(), "https://api.minimaxi.com/v1/chat/completions")

    def test_base_url_override_wins(self):
        cfg = MiniMaxConfig(api_key="k", region="global_en", base_url="https://example.test/v1/")
        self.assertEqual(cfg.endpoint(), "https://example.test/v1/chat/completions")

    def test_unknown_region_raises(self):
        with self.assertRaises(MiniMaxSamplerError):
            MiniMaxConfig(api_key="k", region="mars").endpoint()

    def test_default_model_is_vision_capable(self):
        self.assertEqual(MiniMaxConfig(api_key="k").model, DEFAULT_MODEL)


class ConfigFromEnvTest(unittest.TestCase):
    def test_reads_key_from_env(self):
        import os
        prev = os.environ.get("MINIMAX_API_KEY")
        os.environ["MINIMAX_API_KEY"] = "unit-test-key"
        try:
            cfg = config_from_env(region="cn_zh")
        finally:
            if prev is None:
                del os.environ["MINIMAX_API_KEY"]
            else:
                os.environ["MINIMAX_API_KEY"] = prev
        self.assertEqual(cfg.api_key, "unit-test-key")
        self.assertEqual(cfg.region, "cn_zh")

    def test_missing_key_raises(self):
        with self.assertRaises(MiniMaxSamplerError):
            config_from_env(api_key_env="OCTO_DEFINITELY_UNSET_KEY_ENV")


class BuildRequestTest(unittest.TestCase):
    def test_request_shape(self):
        cfg = MiniMaxConfig(api_key="secret-key", region="global_en", model="MiniMax-M3")
        url, headers, body = build_request(cfg, "data:image/png;base64,AAAA", target_class="cup")
        self.assertEqual(url, "https://api.minimax.io/v1/chat/completions")
        self.assertEqual(headers["Authorization"], "Bearer secret-key")
        self.assertEqual(headers["Content-Type"], "application/json")
        payload = json.loads(body.decode("utf-8"))
        self.assertEqual(payload["model"], "MiniMax-M3")
        user = payload["messages"][-1]
        self.assertEqual(user["role"], "user")
        kinds = [part["type"] for part in user["content"]]
        self.assertIn("text", kinds)
        self.assertIn("image_url", kinds)
        image_part = next(p for p in user["content"] if p["type"] == "image_url")
        self.assertEqual(image_part["image_url"]["url"], "data:image/png;base64,AAAA")


class ParseSampleTest(unittest.TestCase):
    def test_flat_keys(self):
        sample = parse_sample(_response(json.dumps(_good_scores())))
        for crit in CRITERIA:
            self.assertIn(crit, sample)
        self.assertEqual(sample["claimedClass"], "cup")

    def test_nested_criteria_and_snake_case_class(self):
        payload = {"criteria": {c: 0.7 for c in CRITERIA}, "claimed_class": "spoon", "matchesTarget": False}
        sample = parse_sample(_response(json.dumps(payload)))
        self.assertEqual(sample["claimedClass"], "spoon")
        self.assertIs(sample["matchesTarget"], False)
        self.assertAlmostEqual(sample["objectness"], 0.7)

    def test_scores_are_clamped(self):
        payload = {**_good_scores(), **{c: 5.0 for c in CRITERIA}}
        payload["structural"] = -3.0
        sample = parse_sample(_response(json.dumps(payload)))
        self.assertEqual(sample["objectness"], 1.0)
        self.assertEqual(sample["structural"], 0.0)

    def test_rejects_nonfinite_scores(self):
        for raw in ("NaN", "Infinity", "-Infinity", "1e400"):
            with self.subTest(raw=raw), self.assertRaisesRegex(MiniMaxSamplerError, "not finite"):
                parse_sample(_response(json.dumps({**_good_scores(), "semantic": raw})))

    def test_requires_observed_class(self):
        for raw in (None, "", "   ", 1, ["cup"]):
            with self.subTest(raw=raw), self.assertRaisesRegex(MiniMaxSamplerError, "claimedClass"):
                parse_sample(_response(json.dumps({**_good_scores(), "claimedClass": raw})))

    def test_requires_boolean_target_judgment(self):
        for invalid in (None, "false", 0, 1, []):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(MiniMaxSamplerError, "matchesTarget"):
                parse_sample(_response(json.dumps({**_good_scores(), "matchesTarget": invalid})))

    def test_tolerates_json_fence(self):
        fenced = "```json\n" + json.dumps(_good_scores()) + "\n```"
        sample = parse_sample(_response(fenced))
        self.assertEqual(sample["claimedClass"], "cup")

    def test_missing_criterion_raises(self):
        payload = _good_scores()
        del payload["specular"]
        with self.assertRaises(MiniMaxSamplerError):
            parse_sample(_response(json.dumps(payload)))

    def test_non_json_reply_raises(self):
        with self.assertRaises(MiniMaxSamplerError):
            parse_sample(_response("looks good to me"))

    def test_empty_content_raises(self):
        with self.assertRaises(MiniMaxSamplerError):
            parse_sample({"choices": [{"message": {"content": ""}}]})

    def test_no_choices_raises(self):
        with self.assertRaises(MiniMaxSamplerError):
            parse_sample({"choices": []})


class EncodeImageTest(unittest.TestCase):
    def test_data_url_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "render.png"
            img.write_bytes(b"\x89PNG\r\n\x1a\n_fake_")
            data_url = encode_image_data_url(img)
        self.assertTrue(data_url.startswith("data:image/png;base64,"))
        encoded = data_url.split(",", 1)[1]
        self.assertEqual(base64.b64decode(encoded), b"\x89PNG\r\n\x1a\n_fake_")


class MakeSamplerTest(unittest.TestCase):
    def run_live_cli(self, target, measured, observed, *votes, aliases=()):
        from vlm_gate import main

        labels = [observed] * len(votes) if isinstance(observed, str) else observed
        responses = [
            _response(json.dumps({**_good_scores(label), "matchesTarget": vote}))
            for label, vote in zip(labels, votes, strict=True)
        ]
        with tempfile.TemporaryDirectory() as tmp:
            eye = Path(tmp) / "eye.json"
            eye.write_text('{"verdict":"pass"}', encoding="utf-8")
            render = Path(tmp) / "cup.png"
            render.write_bytes(b"sample image")
            output = StringIO()
            with patch.dict("os.environ", {"MINIMAX_API_KEY": "example"}), patch(
                "vlm_provider_minimax._http_transport", side_effect=responses
            ) as send, redirect_stdout(output):
                argv = ["--eye", str(eye), "--image", str(render), "--provider", "minimax",
                               "--model", "MiniMax-M4", "--max-tokens", "4096", "--n-samples", str(len(votes)),
                               "--target-class", target, "--json"]
                if measured is not None:
                    argv.extend(["--geometry-class", measured])
                for alias in aliases:
                    argv.extend(["--target-alias", alias])
                status = main(argv)
        return status, json.loads(output.getvalue()), send

    def test_cli_sends_m4_image_and_output_budget(self):
        status, result, send = self.run_live_cli("cup", "cup", "cup", True)
        self.assertEqual(status, 0)
        self.assertEqual(result["verdict"], "pass")
        send.assert_called_once()
        url, _, body, _ = send.call_args.args
        self.assertEqual(url, "https://api.minimax.io/v1/chat/completions")
        payload = json.loads(body)
        self.assertEqual(payload["model"], "MiniMax-M4")
        self.assertEqual(payload["max_tokens"], 4096)
        self.assertEqual(payload["messages"][-1]["content"][1]["type"], "image_url")

    def test_cli_checks_target_observation_and_geometry_independently(self):
        cases = [
            ("bowl", "cup", True, "uncertain", "probe"),
            ("bowl", "bowl", False, "withhold", "refine-spec"),
            ("bowl", "bowl", True, "uncertain", "probe"),
            (None, "bowl", False, "withhold", "refine-spec"),
            (None, "cup", True, "pass", "continue"),
        ]
        for measured, observed, vote, verdict, action in cases:
            with self.subTest(measured=measured, observed=observed):
                status, result, send = self.run_live_cli("cup", measured, observed, vote)
                self.assertEqual(status, 0 if verdict == "pass" else 1)
                self.assertEqual((result["verdict"], result["action"]), (verdict, action))
                prompt = json.loads(send.call_args.args[2])["messages"][-1]["content"][0]["text"]
                self.assertIn("intended class 'cup'", prompt)
                self.assertNotIn("bowl", prompt)

    def test_equivalent_names_can_pass_without_overriding_measured_geometry(self):
        cases = [
            (None, (), "pass"),
            ("mug", (), "uncertain"),
            ("Mug", ("mug",), "pass"),
            ("coffee mug", ("mug",), "pass"),
            ("bowl", ("mug",), "uncertain"),
        ]
        for measured, aliases, verdict in cases:
            with self.subTest(measured=measured, aliases=aliases):
                _, result, send = self.run_live_cli("coffee mug", measured, "mug", True, aliases=aliases)
                self.assertEqual(result["verdict"], verdict)
                prompt = json.loads(send.call_args.args[2])["messages"][-1]["content"][0]["text"]
                self.assertIn("matchesTarget", prompt)
                self.assertIn("equivalent labels", prompt)

    def test_aliases_share_the_observed_class_vote_in_any_order(self):
        for labels in (("cup", "mug", "coffee mug"), ("mug", "coffee mug", "cup")):
            with self.subTest(labels=labels):
                status, result, _ = self.run_live_cli("coffee mug", "mug", labels,
                                                      True, True, True, aliases=("mug",))
                self.assertEqual((status, result["verdict"]), (0, "pass"))

        status, result, _ = self.run_live_cli("coffee mug", "mug", ("cup", "mug", "cup"),
                                              True, True, True, aliases=("mug",))
        self.assertEqual((status, result["verdict"]), (1, "uncertain"))

    def test_inconsistent_target_votes_request_a_probe(self):
        status, result, _ = self.run_live_cli("coffee mug", None, "mug", True, False, True)
        self.assertEqual(status, 1)
        self.assertEqual((result["verdict"], result["action"]), ("uncertain", "probe"))

    def test_offline_geometry_remains_independent_of_the_live_target(self):
        from vlm_gate import main

        with tempfile.TemporaryDirectory() as tmp:
            eye = Path(tmp) / "eye.json"
            eye.write_text('{"verdict":"pass"}', encoding="utf-8")
            samples = Path(tmp) / "samples.json"
            samples.write_text(json.dumps([_good_scores("cup")]), encoding="utf-8")
            output = StringIO()
            with redirect_stdout(output):
                status = main(["--eye", str(eye), "--samples", str(samples),
                               "--geometry-class", "bowl", "--json"])
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(output.getvalue())["verdict"], "uncertain")

    def test_live_semantic_score_requires_a_target(self):
        config = MiniMaxConfig(api_key="example", model="MiniMax-M4")
        for target in (None, "   "):
            with self.subTest(target=target), self.assertRaisesRegex(MiniMaxSamplerError, "target-class"):
                build_request(config, "data:image/png;base64,AAAA", target)
        _, _, body = build_request(config, "data:image/png;base64,AAAA", "cup")
        self.assertIn("intended class 'cup'", json.loads(body)["messages"][-1]["content"][0]["text"])

    def test_hard_rejection_does_not_initialize_provider(self):
        from vlm_gate import main

        with tempfile.TemporaryDirectory() as tmp:
            eye = Path(tmp) / "eye.json"
            eye.write_text('{"hardGateFailures":["empty render"]}', encoding="utf-8")
            output = StringIO()
            with patch("vlm_provider_minimax.config_from_env") as config, redirect_stdout(output):
                status = main(["--eye", str(eye), "--provider", "minimax", "--model", "MiniMax-M4", "--json"])
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(output.getvalue())["ranVlm"], False)
        self.assertEqual(json.loads(output.getvalue())["verdict"], "reject")
        config.assert_not_called()

    def test_sampler_uses_injected_transport(self):
        calls = {"n": 0, "url": None, "headers": None}

        def fake_transport(url, headers, body, timeout):
            calls["n"] += 1
            calls["url"] = url
            calls["headers"] = headers
            return _response(json.dumps(_good_scores()))

        with tempfile.TemporaryDirectory() as tmp:
            img = Path(tmp) / "render.png"
            img.write_bytes(b"fake-image-bytes")
            cfg = MiniMaxConfig(api_key="secret-key", region="global_en")
            sampler = make_sampler(cfg, img, target_class="cup", transport=fake_transport)
            first = sampler(0)
            second = sampler(1)

        self.assertEqual(calls["n"], 2, "each draw performs one call for self-consistency")
        self.assertEqual(calls["url"], "https://api.minimax.io/v1/chat/completions")
        self.assertEqual(calls["headers"]["Authorization"], "Bearer secret-key")
        self.assertEqual(first["claimedClass"], "cup")
        self.assertEqual(second["objectness"], 0.9)


if __name__ == "__main__":
    unittest.main(verbosity=2)

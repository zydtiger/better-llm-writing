"""Offline unit tests for better-llm-writing."""

from contextlib import contextmanager
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from better_llm_writing import cli, humanize, models


class ModelsTests(unittest.TestCase):
    def test_models_json_lists_all_presets(self):
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            cli.main(["models", "--json"])
        data = json.loads(buf.getvalue())
        self.assertEqual(set(data), set(models.MODELS))
        self.assertEqual(data["humanizer"]["repo"], "ElonCoding/humanizer")

    def test_parse_download_path_uses_last_non_empty_line(self):
        stdout = "Fetching 1 files...\n/cache/models/humanizer-12b-Q4_K_M.gguf\n\n"
        self.assertEqual(
            models.parse_download_path(stdout),
            Path("/cache/models/humanizer-12b-Q4_K_M.gguf"),
        )
        self.assertIsNone(models.parse_download_path("   \n\n"))

    def test_download_resolves_hf_from_path_and_returns_cached_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            gguf = Path(tmp) / "humanizer-12b-Q4_K_M.gguf"
            gguf.write_bytes(b"GGUF")
            completed = subprocess.CompletedProcess(
                args=["hf"], returncode=0, stdout=f"notice\n{gguf}\n"
            )
            with (
                mock.patch.object(models.shutil, "which", return_value="/usr/bin/hf") as which,
                mock.patch.object(models.subprocess, "run", return_value=completed) as run,
            ):
                resolved = models.download("humanizer")
            which.assert_called_once_with("hf")
            self.assertEqual(resolved, gguf)
            cmd = run.call_args.args[0]
            self.assertEqual(cmd[:3], ["/usr/bin/hf", "download", "ElonCoding/humanizer"])

    def test_download_errors_when_hf_missing(self):
        with mock.patch.object(models.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "Hugging Face CLI"):
                models.download("humanizer")


class HumanizeTests(unittest.TestCase):
    def test_parse_gpu_layers_accepts_auto_all_and_nonnegative_ints(self):
        self.assertEqual(humanize.parse_gpu_layers("auto"), "auto")
        self.assertEqual(humanize.parse_gpu_layers("ALL"), "all")
        self.assertEqual(humanize.parse_gpu_layers("0"), "0")
        self.assertEqual(humanize.parse_gpu_layers(16), "16")
        for bad in ("-1", "cpu", ""):
            with self.assertRaises(ValueError):
                humanize.parse_gpu_layers(bad)

    def test_build_server_command_handles_optional_threads(self):
        proto = {
            "binary": "/bin/llama-server",
            "gguf": "/models/a.gguf",
            "gpu_layers": "auto",
            "context": 4096,
            "threads": None,
        }
        cmd = humanize.build_server_command(proto, 12345, "tok")
        self.assertIn("-ngl", cmd)
        self.assertEqual(cmd[cmd.index("-ngl") + 1], "auto")
        self.assertNotIn("-t", cmd)

        proto["threads"] = 8
        cmd_threads = humanize.build_server_command(proto, 12345, "tok")
        self.assertEqual(cmd_threads[cmd_threads.index("-t") + 1], "8")

    def test_rewrite_preserves_blank_line_separators_and_formats_presets(self):
        seen = []

        @contextmanager
        def fake_backend(protocol, log):
            def request(route, body=None, timeout=1500):
                seen.append((route, body))
                if route == "/apply-template":
                    return {"prompt": "CHAT:" + body["messages"][0]["content"]}
                if route == "/tokenize":
                    return {"tokens": [1, 2, 3]}
                if route == "/completion":
                    return {"content": f"REWRITTEN({protocol['preset']})", "truncated": False}
                raise AssertionError(route)

            yield request

        base_protocol = {
            "context": 4096,
            "sampling": {"temperature": 0.88, "top_p": 0.97, "seed": 719, "n_predict": 1600},
        }
        with mock.patch.object(humanize, "backend", fake_backend):
            out = humanize.rewrite("First para.\n\nSecond para.", {**base_protocol, "preset": "humanizer"}, io.StringIO())
            self.assertEqual(out, "REWRITTEN(humanizer)\n\nREWRITTEN(humanizer)\n")

            seen.clear()
            humanize.rewrite("One.", {**base_protocol, "preset": "ozan"}, io.StringIO())
            self.assertEqual(seen[0][0], "/apply-template")

            seen.clear()
            humanize.rewrite("One.", {**base_protocol, "preset": "tulu"}, io.StringIO())
            comp = [body for route, body in seen if route == "/completion"][0]
            self.assertTrue(comp["prompt"].startswith("<|user|>\n"))
            self.assertEqual(comp["stop"], ["<|user|>"])

            seen.clear()
            humanize.rewrite("One.", {**base_protocol, "preset": "guanaco"}, io.StringIO())
            comp = [body for route, body in seen if route == "/completion"][0]
            self.assertTrue(comp["prompt"].startswith("### Human: "))
            self.assertEqual(comp["stop"], ["### Human:"])

    def test_rewrite_rejects_oversized_or_truncated_paragraph(self):
        @contextmanager
        def fake_oversized(protocol, log):
            def request(route, body=None, timeout=1500):
                if route == "/tokenize":
                    return {"tokens": [0] * 3000}
                raise AssertionError(route)

            yield request

        proto = {"preset": "humanizer", "context": 4096, "sampling": {"n_predict": 1600}}
        with mock.patch.object(humanize, "backend", fake_oversized):
            with self.assertRaisesRegex(ValueError, "context budget"):
                humanize.rewrite("Too long.", proto, io.StringIO())

        @contextmanager
        def fake_truncated(protocol, log):
            def request(route, body=None, timeout=1500):
                if route == "/tokenize":
                    return {"tokens": [1, 2]}
                return {"content": "Cut off", "truncated": True}

            yield request

        with mock.patch.object(humanize, "backend", fake_truncated):
            with self.assertRaisesRegex(ValueError, "Incomplete generation"):
                humanize.rewrite("Cut.", proto, io.StringIO())

    def test_humanize_writes_atomic_output_and_validates_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            draft = tmp_path / "draft.txt"
            draft.write_text("Hello world.\n", encoding="utf-8")
            gguf = tmp_path / "custom.gguf"
            gguf.write_bytes(b"GGUF")
            fake_server = tmp_path / "llama-server"
            fake_server.write_text("#!/bin/sh\n", encoding="utf-8")
            fake_server.chmod(0o755)
            output = tmp_path / "revised.txt"

            with (
                mock.patch.object(humanize.shutil, "which", return_value=str(fake_server)),
                mock.patch.object(humanize, "rewrite", return_value="Clean prose.\n") as rewrite_mock,
            ):
                cli.main(
                    [
                        "humanize",
                        str(draft),
                        "--model",
                        str(gguf),
                        "--seed",
                        str(2**32 - 1),
                        "--threads",
                        "4",
                        "-o",
                        str(output),
                    ]
                )
            self.assertEqual(output.read_text(encoding="utf-8"), "Clean prose.\n")
            proto = rewrite_mock.call_args.args[1]
            self.assertEqual(proto["gpu_layers"], "auto")
            self.assertEqual(proto["threads"], 4)
            self.assertEqual(proto["sampling"]["seed"], 2**32 - 1)

            with self.assertRaises(SystemExit) as ctx:
                cli.main(["humanize", str(draft), "--threads", "0"])
            self.assertEqual(ctx.exception.code, 1)


if __name__ == "__main__":
    unittest.main()

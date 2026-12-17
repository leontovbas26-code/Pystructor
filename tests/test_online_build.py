import base64
import gzip
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pystructor_app.online_build import (
    BUILD_REQUEST_MARKER,
    MAX_ONLINE_BUILD_ELEMENTS,
    MAX_PROJECT_JSON_BYTES,
    OnlineBuildRequestError,
    build_from_issue_event,
    parse_online_build_issue_body,
)
from pystructor_core import CanvasDocument, generate_python


def encode_issue_body(payload, codec="gzip"):
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if codec == "gzip":
        encoded = gzip.compress(encoded, mtime=0)
    token = base64.urlsafe_b64encode(encoded).decode("ascii").rstrip("=")
    return f"{BUILD_REQUEST_MARKER}\n<!-- pystructor-online-build-payload:v1:{codec}:{token} -->"


def make_payload(**updates):
    canvas = CanvasDocument("screen.py")
    canvas.add_element("button", "Сохранить")
    payload = {
        "protocol": "pystructor-online-build",
        "version": 1,
        "application_name": "screen",
        "window_title": "Мой интерфейс",
        "canvas": canvas.to_dict(),
    }
    payload.update(updates)
    return payload


class OnlineBuildRequestTests(unittest.TestCase):
    def test_raw_and_gzip_requests_restore_a_validated_canvas(self):
        for codec in ("raw", "gzip"):
            with self.subTest(codec=codec):
                request = parse_online_build_issue_body(encode_issue_body(make_payload(), codec))
                self.assertEqual(request.application_name, "screen")
                self.assertEqual(request.window_title, "Мой интерфейс")
                self.assertEqual(request.canvas.name, "screen.py")
                self.assertEqual(request.canvas.elements[0].text, "Сохранить")
                self.assertIn("root.title('Мой интерфейс')", generate_python(request.canvas, request.window_title))

    def test_issue_must_have_request_marker_and_exactly_one_payload(self):
        valid = encode_issue_body(make_payload())
        with self.assertRaisesRegex(OnlineBuildRequestError, "not a Pystructor"):
            parse_online_build_issue_body("ordinary issue")
        payload_line = valid.splitlines()[-1]
        with self.assertRaisesRegex(OnlineBuildRequestError, "exactly one"):
            parse_online_build_issue_body(f"{valid}\n{payload_line}")

    def test_bad_encoding_and_bad_document_are_rejected(self):
        bad_gzip_token = base64.urlsafe_b64encode(b"not gzip").decode("ascii").rstrip("=")
        bad_encoding = f"{BUILD_REQUEST_MARKER}\n<!-- pystructor-online-build-payload:v1:gzip:{bad_gzip_token} -->"
        with self.assertRaisesRegex(OnlineBuildRequestError, "compressed project data is invalid"):
            parse_online_build_issue_body(bad_encoding)

        for version in (999, True, 1.0):
            with self.subTest(version=version):
                invalid_document = make_payload(version=version)
                with self.assertRaisesRegex(OnlineBuildRequestError, "version is not supported"):
                    parse_online_build_issue_body(encode_issue_body(invalid_document))

        bad_name = make_payload(application_name="../unsafe")
        with self.assertRaisesRegex(OnlineBuildRequestError, "canvas is invalid"):
            parse_online_build_issue_body(encode_issue_body(bad_name))

    def test_compressed_payload_expansion_and_element_count_are_bounded(self):
        bomb = gzip.compress(b"x" * (MAX_PROJECT_JSON_BYTES + 1), mtime=0)
        token = base64.urlsafe_b64encode(bomb).decode("ascii").rstrip("=")
        bomb_body = f"{BUILD_REQUEST_MARKER}\n<!-- pystructor-online-build-payload:v1:gzip:{token} -->"
        with self.assertRaisesRegex(OnlineBuildRequestError, "expanded project data"):
            parse_online_build_issue_body(bomb_body)

        payload = make_payload()
        payload["canvas"]["elements"] = [
            {
                "id": f"item-{index}",
                "kind": "text",
                "text": "x",
                "x": 0,
                "y": 0,
                "fill": None,
                "text_color": "#202638",
                "font_size": 16,
            }
            for index in range(MAX_ONLINE_BUILD_ELEMENTS + 1)
        ]
        with self.assertRaisesRegex(OnlineBuildRequestError, "up to 200 elements"):
            parse_online_build_issue_body(encode_issue_body(payload))

    def test_generated_python_is_data_only_and_pyinstaller_is_called_without_a_shell(self):
        payload = make_payload()
        payload["application_name"] = "Demo & Not A Command"
        payload["canvas"]["elements"][0]["text"] = "__import__('os').system('echo unsafe')"
        body = encode_issue_body(payload)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            event_path = root / "event.json"
            output_dir = root / "build"
            event_path.write_text(json.dumps({"issue": {"body": body}}), encoding="utf-8")

            def fake_pyinstaller(command, cwd, check, env):
                self.assertTrue(check)
                self.assertEqual(cwd, Path.cwd())
                self.assertEqual(env["PYTHONUTF8"], "1")
                self.assertEqual(env["PYTHONIOENCODING"], "utf-8")
                self.assertIsInstance(command, list)
                self.assertIn("--name=Demo & Not A Command", command)
                dist_dir = Path(command[command.index("--distpath") + 1])
                dist_dir.mkdir(parents=True, exist_ok=True)
                (dist_dir / "Demo & Not A Command.exe").write_bytes(b"MZ test")

            with patch("pystructor_app.online_build.subprocess.run", side_effect=fake_pyinstaller) as run:
                executable = build_from_issue_event(event_path, output_dir)

            self.assertTrue(executable.is_file())
            self.assertEqual(executable.read_bytes(), b"MZ test")
            run.assert_called_once()
            source_path = output_dir / "source" / "app.py"
            source = source_path.read_text(encoding="utf-8")
            self.assertIn("__import__('os').system('echo unsafe')", source)
            compile(source, str(source_path), "exec")
            self.assertFalse(run.call_args.kwargs.get("shell", False))

    def test_oversized_issue_body_is_rejected_before_payload_parsing(self):
        with self.assertRaisesRegex(OnlineBuildRequestError, "issue body is too large"):
            parse_online_build_issue_body("x" * 32_001)


if __name__ == "__main__":
    unittest.main()

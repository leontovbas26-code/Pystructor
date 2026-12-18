"""Decode and package a validated Pystructor canvas in the GitHub Actions runner.

Online build requests carry project data only; they never carry executable Python
source. This module validates the request, generates the Tkinter source locally,
and invokes PyInstaller without a shell so user text cannot become a command.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import json
import os
import re
import subprocess
import sys
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pystructor_core import CanvasDocument, generate_python, validate_name

# Keep the build invocation isolated so tests can mock PyInstaller without
# intercepting subprocesses used internally by Cryptodome's platform probe.
_run_pyinstaller = subprocess.run

BUILD_REQUEST_MARKER = "<!-- pystructor-online-build:v1 -->"
PAYLOAD_RE = re.compile(
    r"<!-- pystructor-online-build-payload:v1:(raw|gzip):([A-Za-z0-9_-]+) -->"
)
MAX_ISSUE_BODY_BYTES = 32_000
MAX_ENCODED_PAYLOAD_CHARS = 16_000
MAX_COMPRESSED_PAYLOAD_BYTES = 12_000
MAX_PROJECT_JSON_BYTES = 256_000
MAX_ONLINE_BUILD_ELEMENTS = 200
ARCHIVE_PASSWORD_RE = re.compile(r"[A-Za-z0-9]{24}\Z")
ENCRYPTED_ARCHIVE_NAME = "Pystructor-EXE.zip"


class OnlineBuildRequestError(ValueError):
    """Raised when a GitHub issue does not contain a valid build request."""


@dataclass(frozen=True, slots=True)
class OnlineBuildRequest:
    """One validated, single-canvas app to package."""

    canvas: CanvasDocument
    application_name: str
    window_title: str


def _decode_payload(token: str, codec: str) -> bytes:
    if len(token) > MAX_ENCODED_PAYLOAD_CHARS:
        raise OnlineBuildRequestError("The online build payload is too large.")
    if len(token) % 4 == 1:
        raise OnlineBuildRequestError("The online build payload has invalid Base64URL padding.")

    padded = token + "=" * (-len(token) % 4)
    try:
        packed = base64.b64decode(padded, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as exc:
        raise OnlineBuildRequestError("The online build payload is not valid Base64URL.") from exc
    if base64.urlsafe_b64encode(packed).decode("ascii").rstrip("=") != token:
        raise OnlineBuildRequestError("The online build payload is not canonical Base64URL.")
    if len(packed) > MAX_COMPRESSED_PAYLOAD_BYTES:
        raise OnlineBuildRequestError("The online build payload is too large.")

    if codec == "raw":
        if len(packed) > MAX_PROJECT_JSON_BYTES:
            raise OnlineBuildRequestError("The project data is too large for online building.")
        return packed

    try:
        decompressor = zlib.decompressobj(wbits=16 + zlib.MAX_WBITS)
        unpacked = decompressor.decompress(packed, MAX_PROJECT_JSON_BYTES + 1)
        if len(unpacked) > MAX_PROJECT_JSON_BYTES or decompressor.unconsumed_tail:
            raise OnlineBuildRequestError("The expanded project data exceeds the online build limit.")
        unpacked += decompressor.flush(MAX_PROJECT_JSON_BYTES + 1 - len(unpacked))
    except zlib.error as exc:
        raise OnlineBuildRequestError("The compressed project data is invalid.") from exc

    if (
        len(unpacked) > MAX_PROJECT_JSON_BYTES
        or not decompressor.eof
        or decompressor.unused_data
        or decompressor.unconsumed_tail
    ):
        raise OnlineBuildRequestError("The compressed project data is incomplete or exceeds the limit.")
    return unpacked


def parse_online_build_issue_body(body: str) -> OnlineBuildRequest:
    """Extract and validate the compressed canvas payload from an issue body."""
    if not isinstance(body, str):
        raise OnlineBuildRequestError("The GitHub issue body is missing.")
    try:
        body_size = len(body.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise OnlineBuildRequestError("The GitHub issue body contains invalid Unicode.") from exc
    if body_size > MAX_ISSUE_BODY_BYTES:
        raise OnlineBuildRequestError("The GitHub issue body is too large.")
    if BUILD_REQUEST_MARKER not in body:
        raise OnlineBuildRequestError("This issue is not a Pystructor online build request.")

    payload_marker_count = body.count("<!-- pystructor-online-build-payload:v1:")
    if payload_marker_count != 1:
        raise OnlineBuildRequestError("The issue must contain exactly one Pystructor build payload.")
    matches = list(PAYLOAD_RE.finditer(body))
    if len(matches) != 1:
        raise OnlineBuildRequestError("The Pystructor build payload marker is malformed or unsupported.")

    codec, token = matches[0].groups()
    raw_json = _decode_payload(token, codec)
    try:
        payload: Any = json.loads(raw_json.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise OnlineBuildRequestError("The project payload is not valid UTF-8 JSON.") from exc

    if not isinstance(payload, dict):
        raise OnlineBuildRequestError("The online build payload must be a JSON object.")
    version = payload.get("version")
    if payload.get("protocol") != "pystructor-online-build" or type(version) is not int or version != 1:
        raise OnlineBuildRequestError("This online build request version is not supported.")

    try:
        canvas = CanvasDocument.from_dict(payload.get("canvas"))
        application_name = validate_name(payload.get("application_name"), "application name")
        window_title = validate_name(payload.get("window_title"), "window title")
    except (TypeError, ValueError) as exc:
        raise OnlineBuildRequestError(f"The canvas is invalid: {exc}") from exc

    if len(canvas.elements) > MAX_ONLINE_BUILD_ELEMENTS:
        raise OnlineBuildRequestError(
            f"Online builds support up to {MAX_ONLINE_BUILD_ELEMENTS} elements on one canvas."
        )
    return OnlineBuildRequest(canvas, application_name, window_title)


def build_from_issue_event(
    event_path: Path, output_dir: Path, archive_password: str | None = None
) -> Path:
    """Build a validated Windows EXE and return its AES-256 encrypted ZIP."""
    if not isinstance(archive_password, str) or not ARCHIVE_PASSWORD_RE.fullmatch(archive_password):
        raise OnlineBuildRequestError("A valid 24-character archive password is required.")

    try:
        event = json.loads(event_path.read_text(encoding="utf-8"))
        body = event["issue"]["body"]
    except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
        raise OnlineBuildRequestError("The GitHub issue event could not be read.") from exc

    request = parse_online_build_issue_body(body)
    output_dir = output_dir.resolve()
    source_dir = output_dir / "source"
    dist_dir = output_dir / "dist"
    work_dir = output_dir / "work"
    spec_dir = output_dir / "spec"
    for directory in (source_dir, dist_dir, work_dir, spec_dir):
        directory.mkdir(parents=True, exist_ok=True)

    source_path = source_dir / "app.py"
    source_path.write_text(
        generate_python(request.canvas, window_title=request.window_title),
        encoding="utf-8",
        newline="\n",
    )

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        f"--name={request.application_name}",
        "--distpath",
        str(dist_dir),
        "--workpath",
        str(work_dir),
        "--specpath",
        str(spec_dir),
        str(source_path),
    ]
    build_environment = os.environ.copy()
    # The archive password is only needed by this process, not PyInstaller or
    # any hooks it launches. Do not pass it to the build subprocess.
    build_environment.pop("PYSTRUCTOR_ARCHIVE_PASSWORD", None)
    # GitHub's Windows runner may use a legacy code page such as cp1252 for
    # subprocess output. PyInstaller logs the Unicode application name and
    # paths, so force UTF-8 to avoid a UnicodeEncodeError during the build.
    build_environment["PYTHONUTF8"] = "1"
    build_environment["PYTHONIOENCODING"] = "utf-8"
    _run_pyinstaller(command, cwd=Path.cwd(), check=True, env=build_environment)

    executable = dist_dir / f"{request.application_name}.exe"
    if not executable.is_file():
        raise RuntimeError("PyInstaller completed without producing the expected Windows executable.")

    try:
        import pyzipper
    except ImportError as exc:
        raise RuntimeError("The pinned pyzipper dependency is required to encrypt the EXE archive.") from exc

    archive_path = dist_dir / ENCRYPTED_ARCHIVE_NAME
    password_bytes = archive_password.encode("ascii")
    with pyzipper.AESZipFile(
        archive_path,
        mode="w",
        compression=pyzipper.ZIP_DEFLATED,
        encryption=pyzipper.WZ_AES,
    ) as archive:
        archive.setpassword(password_bytes)
        archive.setencryption(pyzipper.WZ_AES, nbits=256)
        archive.write(executable, arcname=executable.name)
    if not archive_path.is_file():
        raise RuntimeError("The encrypted EXE archive was not created.")
    executable.unlink()
    return archive_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a validated Pystructor canvas as a Windows EXE.")
    parser.add_argument("--event-file", required=True, type=Path, help="GitHub issue event JSON file")
    parser.add_argument("--output-dir", required=True, type=Path, help="Temporary build output directory")
    arguments = parser.parse_args()
    archive_password = os.environ.get("PYSTRUCTOR_ARCHIVE_PASSWORD")
    if not archive_password:
        print("The encrypted archive password was not supplied by the workflow.", file=sys.stderr)
        return 1

    try:
        archive = build_from_issue_event(arguments.event_file, arguments.output_dir, archive_password)
    except (OnlineBuildRequestError, subprocess.CalledProcessError, OSError, RuntimeError) as exc:
        print(f"Online build failed: {exc}", file=sys.stderr)
        return 1

    print(f"Built password-protected Windows EXE archive: {archive}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

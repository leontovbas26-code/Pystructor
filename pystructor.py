#!/usr/bin/env python3
"""Pystructor desktop application entrypoint."""

from __future__ import annotations

import sys

try:
    import tkinter  # noqa: F401 - verify Tkinter is available before importing the UI package.
except ImportError as exc:
    if getattr(exc, "name", None) in {"tkinter", "_tkinter"}:
        raise SystemExit(
            "Pystructor requires Tkinter. On Windows, install Python from python.org and include the Tcl/Tk support."
        ) from exc
    raise

from pystructor_app.app import PystructorApp, main

__all__ = ["PystructorApp", "main"]

if __name__ == "__main__":
    raise SystemExit(main())

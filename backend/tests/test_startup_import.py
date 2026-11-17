"""Regression coverage for the API container's module startup path."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


class StartupImportTest(unittest.TestCase):
    def test_main_module_imports_as_script_without_profile_store_cycle(self) -> None:
        script = (
            "import runpy, uvicorn; "
            "uvicorn.run = lambda *args, **kwargs: None; "
            "runpy.run_module('backend.app.main', run_name='__main__')"
        )
        environment = {**os.environ, "POSTGRES_PASSWORD": ""}
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=REPOSITORY_ROOT,
            env=environment,
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)

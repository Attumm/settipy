import ast
import contextlib
import io
import os
import re
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import patch

import settipy

README_PATH = Path(__file__).resolve().parents[2] / "README.md"


def _extract_python_blocks_by_heading(markdown_text: str) -> Dict[str, List[str]]:
    """Extract fenced ```python code blocks grouped by their nearest Markdown heading."""
    blocks_by_heading: Dict[str, List[str]] = {}
    current_heading = ""
    in_python_block = False
    current_lines: List[str] = []

    for line in markdown_text.splitlines():
        if not in_python_block:
            heading_match = re.match(r"^#{1,6}\s+(.*?)\s*$", line)
            if heading_match:
                current_heading = heading_match.group(1)
            elif line.strip() == "```python":
                in_python_block = True
                current_lines = []
        else:
            if line.strip() == "```":
                in_python_block = False
                blocks_by_heading.setdefault(current_heading, []).append("\n".join(current_lines))
            else:
                current_lines.append(line)

    return blocks_by_heading


class TestReadmeExamples(unittest.TestCase):
    """Ensure standalone Python examples in README.md remain syntactically valid and runnable."""

    blocks_by_heading: Dict[str, List[str]] = {}

    @classmethod
    def setUpClass(cls) -> None:
        cls.blocks_by_heading = _extract_python_blocks_by_heading(
            README_PATH.read_text(encoding="utf-8")
        )

    def test_all_python_blocks_parse(self) -> None:
        parsed_count = 0
        for heading, blocks in self.blocks_by_heading.items():
            for idx, block in enumerate(blocks):
                ast.parse(block, filename=f"README.md [{heading} #{idx}]")
                parsed_count += 1
        self.assertGreaterEqual(parsed_count, 5)

    def test_example_section_executes(self) -> None:
        code = self.blocks_by_heading["Example"][0]
        namespace: Dict[str, Any] = {"__name__": "__readme_test__"}
        with patch.object(sys, "argv", ["example.py", "-FOO", "bar"]):
            with patch.dict(os.environ, {}, clear=True):
                import importlib
                importlib.reload(settipy)
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    exec(compile(code, "<string>", "exec"), namespace)
        self.assertIn("bar", out.getvalue())

    def test_encryption_section_executes(self) -> None:
        code = self.blocks_by_heading["Encryption of passwords"][0]
        key = settipy.generate_key()
        payload = settipy.encrypt(key, "readme-secret")
        namespace: Dict[str, Any] = {"__name__": "__readme_test__"}
        with patch.object(sys, "argv", ["main.py", f"--DBPASS={key}"]):
            with patch.dict(os.environ, {"DBPASS": payload}, clear=True):
                import importlib
                importlib.reload(settipy)
                exec(compile(code, "<string>", "exec"), namespace)
        self.assertEqual("readme-secret", namespace["password"])


if __name__ == "__main__":
    unittest.main()

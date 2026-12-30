"""Loading contract text so that character offsets stay exact.

Every offset in the paralegal package is a Python string index into the text
returned by load_text. The bytes are decoded as UTF-8 with nothing removed:
a byte order mark, if present, stays as character 0, and line endings are not
translated. That way any extract can be checked with text[start:end].
"""

from __future__ import annotations

from pathlib import Path


def load_text(path: Path | str) -> str:
    """Read a contract file as UTF-8 without changing any character."""
    return Path(path).read_bytes().decode("utf-8")

"""Turn two versions of a .docx file into a readable text diff."""

import difflib
import os
import re
import subprocess
import tempfile


def docx_to_markdown(data: bytes) -> str:
    """Convert .docx bytes to GitHub-flavoured Markdown with pandoc."""
    if not data:
        return ""
    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        f.write(data)
        path = f.name
    try:
        result = subprocess.run(
            ["pandoc", path, "-f", "docx", "-t", "gfm", "--wrap=none"],
            capture_output=True,
            check=True,
        )
        return normalize_tables(result.stdout.decode("utf-8"))
    finally:
        os.unlink(path)


_SEP = re.compile(r"^\|(\s*:?-+:?\s*\|)+$")


def normalize_tables(md: str) -> str:
    """Remove column padding in pipe tables so a wider column doesn't
    make every row of the table show up as changed."""
    out = []
    for line in md.splitlines():
        s = line.strip()
        if s.startswith("|") and s.endswith("|"):
            cells = [c.strip() for c in s[1:-1].split("|")]
            if _SEP.match(s):
                cells = ["---"] * len(cells)
            line = "| " + " | ".join(cells) + " |"
        out.append(line)
    return "\n".join(out) + ("\n" if md.endswith("\n") else "")


def diff_markdown(old: str, new: str, old_name: str, new_name: str, context: int = 3):
    """Return (diff_text, added_lines, removed_lines)."""
    old_lines = old.splitlines()
    new_lines = new.splitlines()
    lines = list(
        difflib.unified_diff(
            old_lines, new_lines, fromfile=old_name, tofile=new_name, n=context, lineterm=""
        )
    )
    added = sum(1 for l in lines if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in lines if l.startswith("-") and not l.startswith("---"))
    return "\n".join(lines), added, removed

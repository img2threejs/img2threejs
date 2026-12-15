"""Shared helpers for the docs-quality gates (stdlib only)."""
import re
import subprocess
import sys

FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")


def iter_lines(text):
    """Yield (lineno, line, in_fence). Fence markers themselves count as in_fence."""
    fence = None
    for n, line in enumerate(text.splitlines(), 1):
        m = FENCE_RE.match(line)
        if fence is None:
            if m:
                fence = m.group(1)[0]
                yield n, line, True
                continue
            yield n, line, False
        else:
            yield n, line, True
            if m and m.group(1)[0] == fence and not line.strip().strip(fence):
                fence = None


# Inline code (a backtick run closed by an equal run, within one paragraph) or an HTML comment, whichever
# opens first, so a comment opener inside code hides nothing. An unclosed comment runs to the end.
HIDDEN_INLINE_RE = re.compile(
    r"(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n).)+?(?<!`)\1(?!`)|<!--.*?(?:-->|\Z)", re.DOTALL)


def visible_text(text):
    """Return text as a reader sees it: fenced blocks, HTML comments and inline code blanked.

    Line numbers are kept, so `.split("\\n")[n - 1]` is still line n of the input.
    """
    kept = "\n".join("" if fenced else line for _, line, fenced in iter_lines(text))
    return HIDDEN_INLINE_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), kept)


def strip_frontmatter_lines(text):
    """Return text with a leading YAML front matter block blanked (line numbers kept)."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return "\n".join([""] * (i + 1) + lines[i + 1:])
    return text


def changed_files(base, pattern_suffix=".md"):
    out = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=ACMR", f"{base}...HEAD"],
        capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if f.endswith(pattern_suffix)]


def files_from_args(argv):
    """argv: either explicit files, or `--base <ref>` to use the git diff."""
    if len(argv) >= 2 and argv[0] == "--base":
        return changed_files(argv[1])
    if argv == ["--all"]:
        out = subprocess.run(["git", "ls-files", "*.md"], capture_output=True,
                             text=True, check=True).stdout
        return out.splitlines()
    return argv


def report(problems):
    for p in problems:
        print(p)
    if problems:
        print(f"\n{len(problems)} problem(s) found.", file=sys.stderr)
    return 1 if problems else 0

"""Shared helpers for the docs-quality gates (stdlib only)."""
import bisect
import re
import subprocess
import sys

# A backtick fence's info string holds no backtick; a tilde fence's may.
FENCE_RE = re.compile(r"^\s{0,3}(`{3,}(?!.*`)|~{3,})")
BLANK_LINE_RE = re.compile(r"\n[ \t]*\n")
BACKTICK_RUN_RE = re.compile(r"`+")
# A comment opening a line (0-3 spaces in) starts an HTML block, which interrupts a paragraph.
BLOCK_COMMENT_RE = re.compile(r"\n {0,3}<!--")


def _scan(lines):
    """Return (fenced line indexes, hidden spans) of "\n".join(lines), consuming whichever comes first.

    A fence (opening at a line start, closed by a bare run of its character at least as long), an HTML
    comment (to `-->` or the end) or an inline code span (closed by an equal run, within one paragraph,
    which a blank line, a fence or a line-start comment ends):
    whatever opens first hides what looks like the others inside it.
    """
    joined = "\n".join(lines)
    starts, at = [], 0
    for line in lines:
        starts.append(at)
        at += len(line) + 1
    openers = [k for k, line in enumerate(lines) if FENCE_RE.match(line)]
    open_at = [starts[k] for k in openers]
    fenced, hidden, pos = set(), [], 0
    while pos < len(joined):
        o = bisect.bisect_left(open_at, pos)
        fence = open_at[o] if o < len(openers) else len(joined)
        comment = joined.find("<!--", pos)
        comment = len(joined) if comment < 0 else comment
        tick = BACKTICK_RUN_RE.search(joined, pos)
        code = tick.start() if tick else len(joined)
        if fence <= min(comment, code) and o < len(openers):
            k = openers[o]
            delim = FENCE_RE.match(lines[k]).group(1)
            close = re.compile(rf"^\s{{0,3}}{re.escape(delim[0])}{{{len(delim)},}}\s*$")
            j = next((j for j in range(k + 1, len(lines)) if close.match(lines[j])), len(lines) - 1)
            fenced.update(range(k, j + 1))
            pos = starts[j] + len(lines[j]) + 1
        elif comment < code:
            end = joined.find("-->", comment + 4)
            pos = len(joined) if end < 0 else end + 3
            hidden.append((comment, pos))
        elif tick:
            run = tick.group()
            blank = BLANK_LINE_RE.search(joined, code)
            block = BLOCK_COMMENT_RE.search(joined, code)
            limit = min(blank.start() if blank else len(joined),
                        block.start() if block else len(joined),
                        open_at[o] if o < len(openers) else len(joined))
            closer = re.compile(rf"(?<!`){run}(?!`)").search(joined, tick.end(), limit)
            pos = closer.end() if closer else tick.end()
            if closer:
                hidden.append((code, pos))
        else:
            break
    return fenced, hidden


def iter_lines(text):
    """Yield (lineno, line, in_fence). Fence markers themselves count as in_fence."""
    lines = text.splitlines()
    fenced, _ = _scan(lines)
    for k, line in enumerate(lines):
        yield k + 1, line, k in fenced


def visible_text(text):
    """Return text as a reader sees it: fenced blocks, HTML comments and inline code blanked.

    Line numbers are kept, so `.split("\\n")[n - 1]` is still line n of the input.
    """
    lines = text.splitlines()
    fenced, hidden = _scan(lines)
    chars = list("\n".join(lines))
    for a, b in hidden:
        chars[a:b] = [c if c == "\n" else " " for c in chars[a:b]]
    return "\n".join("" if k in fenced else line for k, line in enumerate("".join(chars).split("\n")))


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

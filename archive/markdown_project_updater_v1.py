#!/usr/bin/env python3
"""
Interactive Markdown-to-Project Updater
Run in the directory containing your .md / .txt update specifications.
Supports Up/Down arrow navigation + Enter confirmation on Windows, macOS, and Linux.
"""

from __future__ import annotations

import difflib
import os
import re
import shutil
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple


IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    ".nox",
    "venv",
    ".venv",
    "env",
    "node_modules",
    "build",
    "dist",
    "__MACOSX",
    ".apply_backups",
}

KNOWN_EXTENSIONLESS = {
    "makefile",
    "gnumakefile",
    "dockerfile",
    "containerfile",
    "procfile",
    "caddyfile",
    "jenkinsfile",
    "vagrantfile",
    "gemfile",
    "rakefile",
    "brewfile",
    "podfile",
    "fastfile",
    "justfile",
    "taskfile",
    "earthfile",
    "snakefile",
    "conanfile",
    "cmakelists",
    "license",
    "licence",
    "readme",
    "changelog",
    "authors",
    "contributors",
    "notice",
    "todo",
    "manifest",
}

KNOWN_DOTFILES_CI = {
    ".ds_store",
    ".xresources",
    ".rprofile",
    ".renviron",
}

KNOWN_FILE_EXTS = {
    ".py", ".pyw", ".pyi", ".pyx", ".pxd",
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts",
    ".html", ".htm", ".xhtml", ".css", ".scss", ".sass", ".less", ".styl",
    ".json", ".jsonc", ".json5", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".config", ".env",
    ".md", ".markdown", ".txt", ".rst", ".adoc", ".tex", ".bib", ".cls", ".sty", ".org", ".wiki",
    ".csv", ".tsv", ".ndjson", ".jsonl", ".xml", ".xslt", ".xsd", ".dtd", ".svg", ".rss", ".atom", ".ics", ".vcf",
    ".sql", ".psql", ".sqlite", ".graphql", ".gql", ".proto", ".prisma", ".avsc", ".thrift", ".capnp", ".fbs",
    ".sh", ".bash", ".zsh", ".fish", ".bat", ".cmd", ".ps1", ".awk", ".sed", ".vbs", ".tcl", ".tk",
    ".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx",
    ".cs", ".fs", ".fsx", ".fsi", ".vb", ".csproj", ".vbproj", ".fsproj", ".sln", ".props", ".targets", ".nuspec", ".resx", ".xaml",
    ".java", ".kt", ".kts", ".scala", ".groovy", ".gradle", ".properties", ".fxml",
    ".go", ".mod", ".sum", ".work", ".rs", ".rb", ".erb", ".gemspec", ".php", ".phtml",
    ".swift", ".m", ".mm", ".plist", ".xcconfig", ".entitlements", ".pbxproj", ".podspec", ".storyboard", ".xib",
    ".r", ".rmd", ".lua", ".pl", ".pm", ".pod", ".dart", ".ex", ".exs", ".erl",
    ".zig", ".zon", ".nim", ".cr", ".jl", ".hs", ".lhs", ".ml", ".mli", ".clj", ".cljs", ".cljc", ".edn",
    ".v", ".sv", ".vhd", ".vhdl", ".asm", ".s", ".inc", ".wasm", ".wat",
    ".glsl", ".hlsl", ".wgsl", ".metal", ".frag", ".vert", ".comp",
    ".vue", ".svelte", ".astro", ".jinja", ".jinja2", ".j2", ".njk", ".hbs", ".mustache", ".ejs", ".pug", ".jade", ".haml", ".slim", ".liquid", ".twig", ".tpl", ".tmpl",
    ".tf", ".tfvars", ".hcl", ".nix", ".bzl", ".bazel", ".star", ".cmake", ".cue", ".dhall", ".jsonnet", ".libsonnet",
    ".sol", ".move", ".cairo",
    ".service", ".socket", ".timer", ".desktop", ".reg", ".inf", ".pro", ".pri", ".qrc", ".rc", ".def", ".map", ".d", ".spec", ".man",
    ".lock", ".log", ".out", ".diff", ".patch", ".ui", ".qss",
}

TEXT_DOC_EXTS = {".md", ".markdown", ".txt"}

# Defer parsing huge .txt/.md files in the picker until the user selects them
MAX_EAGER_PARSE_BYTES = 2 * 1024 * 1024

SHELL_FENCE_LANGS = {
    "bash", "sh", "zsh", "fish", "shell", "console",
    "terminal", "powershell", "ps1", "pwsh", "bat", "cmd", "dosbatch",
}
SHELL_COMPAT_EXTS = {
    ".sh", ".bash", ".zsh", ".fish", ".bat", ".cmd", ".ps1",
    ".env", ".md", ".markdown", ".txt", "",
}
OUTPUT_FENCE_LANGS = {"output", "stdout", "stderr", "tty", "tree", "ascii"}
OUTPUT_COMPAT_EXTS = {".txt", ".log", ".md", ".markdown", ".out"}
DIFF_FENCE_LANGS = {"diff", "patch"}
DIFF_COMPAT_EXTS = {".diff", ".patch", ".md", ".markdown", ".txt"}

FILE_HEADER_KEYWORDS = {
    "file",
    "filename",
    "path",
    "new",
    "created",
    "updated",
    "modified",
    "replaced",
    "added",
    "edit",
    "edited",
    "script",
    "module",
}

PROSE_HEADING_WORDS = FILE_HEADER_KEYWORDS | {
    "create",
    "update",
    "modify",
    "replace",
    "replacement",
    "add",
    "change",
    "changed",
    "full",
    "complete",
    "completed",
    "entire",
    "whole",
    "final",
    "working",
    "code",
    "source",
    "target",
    "implementation",
    "impl",
    "content",
    "contents",
    "listing",
    "version",
    "optional",
    "required",
    "fix",
    "fixed",
    "correct",
    "corrected",
    "patch",
    "patched",
    "revise",
    "revised",
    "refactor",
    "refactored",
    "rewrite",
    "rewritten",
    "clean",
    "cleaned",
    "resolve",
    "resolved",
    "improve",
    "improved",
    "verified",
    "tested",
    "latest",
    "resulting",
    "solution",
    "answer",
    "overwrite",
    "overwritten",
    "drop-in",
    "step",
    "part",
    "section",
}

PROSE_CONNECTOR_WORDS = {
    "for",
    "of",
    "the",
    "a",
    "an",
    "is",
    "here",
    "below",
    "and",
}

SNIPPET_PAREN_WORDS = {
    "snippet",
    "partial",
    "excerpt",
    "example",
    "lines",
    "line",
    "pseudo",
    "pseudocode",
}

_STATUS_WORD_MAP = {
    "new": "NEW",
    "new file": "NEW",
    "created": "NEW",
    "created file": "NEW",
    "added": "NEW",
    "added file": "NEW",
    "updated": "UPDATED",
    "updated file": "UPDATED",
    "modified": "UPDATED",
    "modified file": "UPDATED",
    "replaced": "UPDATED",
    "replacement": "UPDATED",
    "edited": "UPDATED",
    "edited file": "UPDATED",
}

_CODE_LABEL_MODIFIERS = {
    "full",
    "complete",
    "completed",
    "entire",
    "whole",
    "final",
    "working",
    "new",
    "updated",
    "modified",
    "replaced",
    "edited",
    "fixed",
    "correct",
    "corrected",
    "revised",
    "refactored",
    "cleaned",
    "clean",
    "patched",
    "latest",
}

_CODE_LABEL_NOUNS = {
    "file",
    "code",
    "script",
    "module",
    "source",
    "implementation",
    "impl",
    "version",
    "content",
    "contents",
    "listing",
    "solution",
    "replacement",
}

PYTHON_FENCE_LANGS = {"", "py", "python", "python3", "pyw", "pyi"}
VALID_PY_STR_PREFIXES = {"", "r", "u", "b", "f", "fr", "rf", "br", "rb"}
_LIST_NUM_RE = re.compile(r"^\d+(?:\.\d+)*\.?$")

_FENCE_OPEN_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+")

_BT_PATH_PART = r"\*{0,2}`[^`]+`\*{0,2}(?:\s*\*{0,2}\([^)]*\)\*{0,3})?\s*:?\*{0,2}"
_FILE_KW_PART = (
    r"\*{0,2}(?:(?:New|Updated|Modified|Created|Replaced|Added|Edit(?:ed)?)\s+)?(?:File|Filename|Path)\*{0,2}"
    r"\s*(?::\*{0,2}\s+.+|\*{0,2}\s*" + _BT_PATH_PART + r")"
)
_BOLD_WITH_BT = (
    r"\*\*(?:[^*`]|\*(?!\*))*`[^`]+`(?:[^*`]|\*(?!\*))*\*\*"
    r"(?:\s*\*{0,2}\([^)]*\)\*{0,3})?\s*:?"
)
_PLAIN_COLON_LABEL = (
    r"[A-Za-z0-9_ \t\-—–()/*#]{1,64}:"
    r"(?:\s*" + _BT_PATH_PART + r"|\s+\S+(?:\s+\([^)]*\))?\s*:?)"
)
_LIST_PREFIX = r"(?:\*{0,2}(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)]\s+))"

# Support numbered/bulleted markers, `path`, File:/Path:, **New File:** `path`,
# **1. `path` *(New File)***, `1. **Updated `path`:**`, **Full Corrected Code** (`path`):,
# plain `Full Corrected Code: `path`` / `Full Corrected Code: path`, **path**, and
# non-list **...**, while avoiding list-prefixed multi-word prose labels without backticks.
_LABEL_RE = re.compile(
    rf"^\s*(?:"
    rf"{_LIST_PREFIX}?(?:"
    rf"{_BT_PATH_PART}"
    rf"|{_FILE_KW_PART}"
    rf"|\*\*[^*]+\*\*\s*(?::|—|–|-)?\s*(?:\(\s*)?{_BT_PATH_PART}(?:\s*\)\s*:?\*{0,2})?"
    rf"|{_BOLD_WITH_BT}"
    rf"|\*\*[^\s*]+\*\*\s*:?"
    rf"|{_PLAIN_COLON_LABEL}"
    rf")"
    rf"|\*\*[^*]+\*\*\s*:?"
    rf")\s*$",
    flags=re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Terminal / ANSI / Key Input Helpers (Cross-Platform, Stdlib Only)
# ---------------------------------------------------------------------------

def configure_utf8_streams() -> None:
    """Prevent UnicodeEncodeError on legacy Windows consoles (e.g. cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def enable_ansi_support() -> bool:
    if not sys.stdout.isatty():
        return False
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.windll.kernel32
            kernel32.GetStdHandle.argtypes = [wintypes.DWORD]
            kernel32.GetStdHandle.restype = wintypes.HANDLE
            kernel32.GetConsoleMode.argtypes = [
                wintypes.HANDLE,
                ctypes.POINTER(wintypes.DWORD),
            ]
            kernel32.GetConsoleMode.restype = wintypes.BOOL
            kernel32.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
            kernel32.SetConsoleMode.restype = wintypes.BOOL

            STD_OUTPUT_HANDLE = wintypes.DWORD(-11).value
            ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
            INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value

            handle = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
            if not handle or handle == INVALID_HANDLE_VALUE:
                return False

            mode = wintypes.DWORD()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                if mode.value & ENABLE_VIRTUAL_TERMINAL_PROCESSING:
                    return True
                return bool(
                    kernel32.SetConsoleMode(
                        handle, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING
                    )
                )
        except Exception:
            return False
        return False
    return True


configure_utf8_streams()
USE_ANSI = enable_ansi_support()


class Color:
    RESET = "\033[0m" if USE_ANSI else ""
    BOLD = "\033[1m" if USE_ANSI else ""
    DIM = "\033[2m" if USE_ANSI else ""
    CYAN = "\033[96m" if USE_ANSI else ""
    GREEN = "\033[92m" if USE_ANSI else ""
    YELLOW = "\033[93m" if USE_ANSI else ""
    RED = "\033[91m" if USE_ANSI else ""
    BLUE = "\033[94m" if USE_ANSI else ""
    REVERSE = "\033[7m" if USE_ANSI else ""


def clear_screen() -> None:
    if USE_ANSI:
        sys.stdout.write("\033[2J\033[H")
        sys.stdout.flush()
    else:
        os.system("cls" if os.name == "nt" else "clear")


def char_display_width(ch: str) -> int:
    if not ch or ord(ch) < 32 or ord(ch) == 0x7F:
        return 0
    if unicodedata.category(ch) in ("Mn", "Me", "Cf"):
        return 0
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 2
    return 1


def display_width(text: str) -> int:
    return sum(char_display_width(ch) for ch in text)


def truncate_text(text: str, max_len: int) -> str:
    if max_len <= 0:
        return ""
    if display_width(text) <= max_len:
        return text

    ellipsis = "..." if max_len > 3 else ""
    limit = max_len - len(ellipsis) if ellipsis else max_len
    out: List[str] = []
    cur_w = 0
    for ch in text:
        cw = char_display_width(ch)
        if cw == 0 and not out:
            continue
        if cur_w + cw > limit:
            break
        out.append(ch)
        cur_w += cw
    return "".join(out) + ellipsis


def pad_right(text: str, width: int) -> str:
    dw = display_width(text)
    if dw >= width:
        return text
    return text + (" " * (width - dw))


def read_key() -> str:
    """Read a single key press and normalize arrow keys / enter / esc / tab."""
    if not sys.stdin.isatty():
        raise RuntimeError("Interactive menu requires a TTY terminal.")

    if os.name == "nt":
        import msvcrt

        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):
            code = msvcrt.getwch()
            return {
                "H": "UP",
                "P": "DOWN",
                "K": "LEFT",
                "M": "RIGHT",
                "G": "HOME",
                "O": "END",
                "I": "PGUP",
                "Q": "PGDN",
            }.get(code, "OTHER")
        if ch in ("\r", "\n"):
            return "ENTER"
        if ch == "\t":
            return "TAB"
        if ch == "\x1b":
            return "ESC"
        if ch == "\x03":
            raise KeyboardInterrupt
        if ch.lower() == "q":
            return "QUIT"
        return ch
    else:
        import select
        import termios
        import tty

        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            b = os.read(fd, 1)
            if not b:
                return "OTHER"
            if b == b"\x03":
                raise KeyboardInterrupt
            if b in (b"\r", b"\n"):
                return "ENTER"
            if b == b"\t":
                return "TAB"
            if b == b"\x1b":
                rlist, _, _ = select.select([fd], [], [], 0.05)
                if not rlist:
                    return "ESC"

                b2 = os.read(fd, 1)
                if b2 in (b"[", b"O"):
                    rlist2, _, _ = select.select([fd], [], [], 0.05)
                    if not rlist2:
                        return "OTHER"
                    b3 = os.read(fd, 1)
                    ch3 = b3.decode("latin1")
                    simple = {
                        "A": "UP",
                        "B": "DOWN",
                        "C": "RIGHT",
                        "D": "LEFT",
                        "H": "HOME",
                        "F": "END",
                    }
                    if ch3 in simple:
                        return simple[ch3]

                    # Handle multi-byte CSI sequences like \x1b[5~ (PGUP), \x1b[6~ (PGDN)
                    seq = ch3
                    while seq[-1].isdigit() or seq[-1] == ";":
                        rlist3, _, _ = select.select([fd], [], [], 0.05)
                        if not rlist3:
                            break
                        nxt = os.read(fd, 1).decode("latin1")
                        seq += nxt
                        if len(seq) > 12:
                            break

                    if seq.endswith("~"):
                        code = seq[:-1].split(";")[0]
                        return {
                            "1": "HOME",
                            "4": "END",
                            "5": "PGUP",
                            "6": "PGDN",
                            "7": "HOME",
                            "8": "END",
                        }.get(code, "OTHER")
                    return "OTHER"

                # Non-CSI/SS3 escape sequence (e.g. Alt+key): drain pending bytes and ignore
                while select.select([fd], [], [], 0.0)[0]:
                    os.read(fd, 1)
                return "OTHER"

            b0 = b[0]
            if b0 < 0x80:
                raw_bytes = b
            else:
                if 0xC2 <= b0 <= 0xDF:
                    needed = 1
                elif 0xE0 <= b0 <= 0xEF:
                    needed = 2
                elif 0xF0 <= b0 <= 0xF4:
                    needed = 3
                else:
                    needed = 0
                buf = bytearray(b)
                for _ in range(needed):
                    if not select.select([fd], [], [], 0.05)[0]:
                        break
                    nxt = os.read(fd, 1)
                    if not nxt:
                        break
                    buf.extend(nxt)
                    if not (0x80 <= nxt[0] <= 0xBF):
                        break
                raw_bytes = bytes(buf)

            encoding = getattr(sys.stdin, "encoding", None) or "utf-8"
            ch = raw_bytes.decode(encoding, errors="ignore")
            if ch.lower() == "q":
                return "QUIT"
            return ch or "OTHER"
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def interactive_menu(
    title: str,
    options: List[Tuple[str, str]],
    subtitle: str = "",
    footer_hint: str = "Use ↑/↓ arrows to move, Enter to confirm, Esc/Q to cancel",
    initial_index: int = 0,
) -> Optional[int]:
    """
    Display a custom terminal menu navigated with Up/Down arrow keys and Enter.
    `options` is a list of `(label, description)` tuples.
    Returns selected index, or None if cancelled.
    """
    if not options:
        return None

    idx = max(0, min(initial_index, len(options) - 1))
    scroll_offset = 0

    while True:
        term_size = shutil.get_terminal_size((100, 30))
        term_h = max(12, term_size.lines)
        term_w = max(40, term_size.columns)

        reserved = 9 + (2 if subtitle else 0)
        page_size = max(5, term_h - reserved)

        if idx < scroll_offset:
            scroll_offset = idx
        elif idx >= scroll_offset + page_size:
            scroll_offset = idx - page_size + 1

        clear_screen()
        bar = "=" * min(term_w - 1, 78)
        print(f"{Color.CYAN}{Color.BOLD}{bar}{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}  {truncate_text(title, term_w - 4)}{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}{bar}{Color.RESET}")
        if subtitle:
            print(f"{Color.DIM}  {truncate_text(subtitle, term_w - 4)}{Color.RESET}\n")
        else:
            print()

        visible_end = min(len(options), scroll_offset + page_size)
        if scroll_offset > 0:
            print(f"{Color.DIM}  ▲ ({scroll_offset} more above){Color.RESET}")

        max_line = max(20, term_w - 6)
        for i in range(scroll_offset, visible_end):
            raw_label, raw_desc = options[i]
            label = truncate_text(raw_label, max_line)
            avail_desc = max_line - display_width(label) - 2
            desc_part = (
                f"  {Color.DIM}{truncate_text(raw_desc, avail_desc)}{Color.RESET}"
                if raw_desc and avail_desc > 4
                else ""
            )
            if i == idx:
                print(f"  {Color.GREEN}{Color.BOLD}❯ {label}{Color.RESET}{desc_part}")
            else:
                print(f"    {label}{desc_part}")

        remaining = len(options) - visible_end
        if remaining > 0:
            print(f"{Color.DIM}  ▼ ({remaining} more below){Color.RESET}")

        print(f"\n{Color.DIM}  {truncate_text(footer_hint, term_w - 4)}{Color.RESET}")

        key = read_key()
        if key == "UP":
            idx = (idx - 1) % len(options)
        elif key == "DOWN":
            idx = (idx + 1) % len(options)
        elif key == "HOME":
            idx = 0
        elif key == "END":
            idx = len(options) - 1
        elif key == "PGUP":
            idx = max(0, idx - page_size)
        elif key == "PGDN":
            idx = min(len(options) - 1, idx + page_size)
        elif key == "ENTER":
            return idx
        elif key in ("ESC", "QUIT"):
            return None


def _strip_unescaped_whitespace(text: str) -> str:
    text = text.lstrip()
    while text and text[-1] in (" ", "\t"):
        bs = 0
        idx = len(text) - 2
        while idx >= 0 and text[idx] == "\\":
            bs += 1
            idx -= 1
        if bs % 2 == 1:
            break
        text = text[:-1]
    return text


def _unescape_posix_cli_path(raw: str) -> str:
    return re.sub(r"\\(.)", r"\1", raw)


def prompt_path(prompt_text: str, base_dir: Optional[Path] = None) -> Optional[Path]:
    """Prompt user to type a directory name/path or drag-and-drop a folder."""
    print(f"\n{Color.CYAN}{prompt_text}{Color.RESET}")
    print(
        f"{Color.DIM}(Tip: Enter a folder name or path, drag & drop a folder, or leave empty to cancel){Color.RESET}"
    )
    try:
        raw_input = input("> ")
    except (EOFError, KeyboardInterrupt):
        return None

    raw = _strip_unescaped_whitespace(raw_input)
    if not raw:
        return None

    was_quoted = False
    if (raw.startswith('"') and raw.endswith('"')) or (
        raw.startswith("'") and raw.endswith("'")
    ):
        raw = raw[1:-1].strip()
        was_quoted = True
    if not raw:
        return None

    if not was_quoted and os.name != "nt" and "\\" in raw:
        literal_p = Path(raw).expanduser()
        if not literal_p.is_absolute() and base_dir is not None:
            literal_p = base_dir / literal_p
        if not literal_p.exists():
            raw = _unescape_posix_cli_path(raw)

    p = Path(raw).expanduser()
    if not p.is_absolute() and base_dir is not None:
        p = base_dir / p
    return p.resolve()


def confirm_yes_no(question: str, default_yes: bool = True) -> bool:
    suffix = "[Y/n]" if default_yes else "[y/N]"
    try:
        ans = input(f"{Color.YELLOW}{question} {suffix}:{Color.RESET} ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False
    if not ans:
        return default_yes
    return ans in ("y", "yes")


# ---------------------------------------------------------------------------
# Markdown / Text File Parser
# ---------------------------------------------------------------------------

@dataclass
class FileBlock:
    raw_path: str
    status_hint: str
    code: str
    language: str
    line_no: int
    truncated: bool = False


def strip_dot_slash(path: str) -> str:
    """Strip leading './' prefixes without damaging dotfiles like '.env' or '.gitignore'."""
    p = path.strip()
    while p.startswith("./"):
        p = p[2:]
    return p


def _canonical_block_key(raw_path: str) -> str:
    norm = strip_dot_slash(raw_path.replace("\\", "/"))
    return re.sub(r"/+", "/", norm)


def looks_like_filepath(token: str) -> bool:
    token = token.strip().strip("\"'`")
    if not token or len(token) > 180:
        return False
    if "://" in token:
        return False
    if any(bad in token for bad in ("*", "?", "<", ">", "|", "\n", "\r")):
        return False
    if " " in token:
        return False

    norm = token.replace("\\", "/").strip("/")
    if not norm:
        return False
    parts = norm.split("/")
    if ".." in parts:
        return False
    basename = parts[-1]
    if not basename:
        return False

    if "/" in norm:
        return "." in basename or basename.lower() in KNOWN_EXTENSIONLESS

    if basename.startswith(".") and len(basename) > 1:
        return bool(re.match(r"^\.[A-Za-z0-9_.-]+$", basename))

    if "." in basename:
        # Require extension to start with a letter so version numbers like "1.0" don't match
        return bool(re.match(r"^[A-Za-z0-9_.-]+\.[A-Za-z][A-Za-z0-9]*$", basename))

    return basename.lower() in KNOWN_EXTENSIONLESS


def _score_filepath_candidate(
    cand: str, has_file_keyword: bool
) -> Optional[Tuple[int, int]]:
    """
    Validate and rank a filepath candidate so real paths beat dotted code symbols
    such as `self.root` or `vlc.State`. Returns None if rejected.
    """
    if not looks_like_filepath(cand):
        return None

    norm = cand.replace("\\", "/").strip("/")
    basename = norm.split("/")[-1]
    has_slash = "/" in norm
    is_dotfile = basename.startswith(".") and len(basename) > 1 and (
        basename[1].islower()
        or has_file_keyword
        or basename.lower() in KNOWN_DOTFILES_CI
    )
    is_extless = basename.lower() in KNOWN_EXTENSIONLESS
    stem = basename.rsplit(".", 1)[0] if ("." in basename[1:]) else ""
    ext = "." + basename.rsplit(".", 1)[1] if ("." in basename[1:]) else ""
    known_ext = (
        ext.lower() in KNOWN_FILE_EXTS
        or stem.lower() in KNOWN_EXTENSIONLESS
    )

    # Reject bare dotted code symbols (e.g. `self.root`, `app.zoom`, `vlc.State`)
    # when there is no directory separator and no explicit file/path keyword context.
    if not has_slash and not is_dotfile and not is_extless and not known_ext:
        if not has_file_keyword:
            return None
        # Even with keyword context, mixed-case suffixes like `.State` are likely symbols
        if ext and any(c.isupper() for c in ext[1:]) and not ext[1:].isupper():
            return None

    score = 0
    if has_slash:
        score += 10
    if known_ext or is_dotfile or is_extless:
        score += 5
    if ext and any(c.isupper() for c in ext[1:]) and not ext[1:].isupper():
        score -= 5
    return (score, len(norm))


def _extract_status_hint(text_outside_path: str) -> str:
    lower = text_outside_path.lower()
    if re.search(r"\bnew\s+file\b|\(\s*new\s*\)|\bcreated\b", lower):
        return "NEW"
    if re.search(r"\b(?:updated|modified|replaced)\b", lower):
        return "UPDATED"
    return ""


def extract_filepath_from_line(line: str) -> Tuple[Optional[str], str]:
    """
    Extract a file path and optional status hint (e.g. 'New File', 'Updated')
    from a markdown heading or file marker line.
    """
    stripped = line.strip()
    if not stripped:
        return None, ""

    # Inspect keywords/hints outside backticked code spans so filenames like
    # `created_at.py` or `updated_view.py` don't trigger false status hints.
    non_bt = re.sub(r"`[^`]*`", " ", stripped)
    has_file_keyword = bool(
        re.search(
            r"\b(?:file|filename|path|new|created|updated|modified|replaced|script|module)\b",
            non_bt,
            re.IGNORECASE,
        )
    )

    # 1. Prefer backticked file paths, ranked so paths beat dotted symbols
    bt_candidates: List[Tuple[Tuple[int, int], str]] = []
    for m in re.finditer(r"`([^`]+)`", stripped):
        cand = m.group(1).strip()
        sc = _score_filepath_candidate(cand, has_file_keyword=has_file_keyword)
        if sc is not None:
            bt_candidates.append((sc, cand.replace("\\", "/")))

    if bt_candidates:
        bt_candidates.sort(key=lambda item: item[0], reverse=True)
        return bt_candidates[0][1], _extract_status_hint(non_bt)

    # 2. Fallback for non-backticked headings, bullets, or File:/Path: labels
    cleaned = re.sub(r"^#{1,6}\s*", "", stripped)
    cleaned = re.sub(r"^\*{1,2}(.+?)\*{1,2}$", r"\1", cleaned).strip()
    cleaned = re.sub(r"^(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)](?=\s|[`*_]|$)\s*)", "", cleaned)
    cleaned = re.sub(
        r"^\*{0,2}(?:(?:New|Updated|Modified|Created|Replaced|Added|Edit(?:ed)?)\s+)?(?:File|Filename|Path)\*{0,2}\s*:?\*{0,2}\s*",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"^\d+(?:\.\d+)*[\.\)](?=\s|[`*_]|$)\s*", "", cleaned)
    cleaned_no_paren = re.sub(r"\s*\*{0,2}\([^)]*\)\*{0,3}\s*:?\s*$", "", cleaned).strip()

    plain_candidates: List[Tuple[Tuple[int, int], str]] = []
    for cand in (cleaned_no_paren, *cleaned_no_paren.split()):
        cand = cand.strip("`\"'*:,;")
        sc = _score_filepath_candidate(cand, has_file_keyword=has_file_keyword)
        if sc is not None:
            plain_candidates.append((sc, cand.replace("\\", "/")))

    if not plain_candidates:
        for tok in cleaned.split():
            cand = tok.strip("`\"'*:,;()[]")
            sc = _score_filepath_candidate(cand, has_file_keyword=has_file_keyword)
            if sc is not None:
                plain_candidates.append((sc, cand.replace("\\", "/")))

    if plain_candidates:
        plain_candidates.sort(key=lambda item: item[0], reverse=True)
        chosen = plain_candidates[0][1]
        hint_text = re.sub(re.escape(chosen), " ", non_bt, flags=re.IGNORECASE)
        return chosen, _extract_status_hint(hint_text)

    return None, ""


def _is_incompatible_fence_lang(pending_path: str, fence_lang: str) -> bool:
    """
    Prevent non-file example snippets (e.g. ```bash, ```console, ```output, ```diff)
    appearing under a source-file heading from overwriting that file.
    """
    raw = fence_lang.strip()
    if not raw:
        return False
    lang = raw.split()[0].lower()
    norm = strip_dot_slash(pending_path.replace("\\", "/"))
    name = norm.rsplit("/", 1)[-1].lower()
    ext = ("." + name.rsplit(".", 1)[1]) if ("." in name[1:]) else ""

    if lang in SHELL_FENCE_LANGS:
        return ext not in SHELL_COMPAT_EXTS and name not in {"makefile", "dockerfile", "procfile", "justfile"}
    if lang in OUTPUT_FENCE_LANGS:
        return ext not in OUTPUT_COMPAT_EXTS
    if lang in DIFF_FENCE_LANGS:
        return ext not in DIFF_COMPAT_EXTS
    return False


def _is_status_or_code_label(line: str) -> Tuple[bool, str]:
    """
    Identify standalone headings/bold labels like `**New File:**`, `**Updated:**`,
    `**Full Corrected Code:**`, or `#### Full Corrected Code` that annotate a
    preceding file heading, vs unrelated callout labels like `**Note:**` or
    `**Example:**` which should clear any pending target path.
    """
    cleaned = re.sub(r"^\s*#{1,6}\s*", "", line.strip())
    cleaned = re.sub(r"^\s*(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)]\s+)?", "", cleaned)
    cleaned = cleaned.strip("*_:` \t").lower()
    if cleaned in _STATUS_WORD_MAP:
        return True, _STATUS_WORD_MAP[cleaned]

    words = [w for w in re.split(r"[\s\-_/]+", cleaned) if w]
    if not words:
        return False, ""
    if words[-1] in _CODE_LABEL_NOUNS and all(
        w in _CODE_LABEL_MODIFIERS or w in _CODE_LABEL_NOUNS for w in words
    ):
        hint = ""
        if any(w in {"new", "created", "added"} for w in words):
            hint = "NEW"
        elif any(w in {"updated", "modified", "replaced", "edited"} for w in words):
            hint = "UPDATED"
        return True, hint
    return False, ""


def _strip_outer_emphasis(text: str) -> str:
    """Strip outer asterisk bold/italic wrappers around a label line (preserving trailing ':')."""
    work = text.strip()
    while True:
        m = re.match(r"^(\*{1,2})(.+?)\1(:?)$", work)
        if m and m.group(1) not in m.group(2):
            work = (m.group(2) + m.group(3)).strip()
            continue
        break
    return work


def _extract_marker_words(text: str) -> List[str]:
    """
    Tokenize heading/label text around a filepath into lowercase words while
    ignoring emojis/symbols/punctuation and list numbers (e.g. `1.`, `1.2`, `1️⃣`).
    """
    cleaned_chars: List[str] = []
    for ch in text:
        cat = unicodedata.category(ch)
        if cat in ("Mn", "Me", "Cf") or cat.startswith("S"):
            cleaned_chars.append(" ")
        elif cat.startswith("P") and ch not in (".", "-", "_"):
            cleaned_chars.append(" ")
        else:
            cleaned_chars.append(ch)
    cleaned = "".join(cleaned_chars)

    words: List[str] = []
    for tok in cleaned.split():
        tok = tok.strip(".-_")
        if not tok or _LIST_NUM_RE.fullmatch(tok):
            continue
        low = tok.lower()
        if low in PROSE_HEADING_WORDS or low in PROSE_CONNECTOR_WORDS:
            words.append(low)
        elif "-" in low or "_" in low:
            for sub in re.split(r"[-_]+", low):
                sub = sub.strip(".")
                if sub and not _LIST_NUM_RE.fullmatch(sub):
                    words.append(sub)
        else:
            words.append(low)
    return words


def _is_marker_words_allowed(words: List[str]) -> bool:
    if not words:
        return True
    has_substantive = False
    for w in words:
        if w in PROSE_HEADING_WORDS:
            has_substantive = True
        elif w not in PROSE_CONNECTOR_WORDS:
            return False
    return has_substantive


def _is_prose_marker(line: str, chosen_path: str, is_heading: bool) -> bool:
    """
    Reject `#` headings and bold/bulleted/colon labels that merely reference a filepath in prose
    (e.g. `### Notes on `config.py``, `### Bottleneck (`utils.py`)`,
    `**Slow image processing (`utils.py`)**:`, `**Auto-extend in `utils.py`:**`,
    `**Updated `a.py` & `b.py`:**`, `### `config.py` (example snippet)`)
    rather than declaring a target file block, while allowing numbered markers
    (e.g. `### 1. `config.py``, `**1. `config.py` *(New File)***`, `1. **Updated `config.py`:**`),
    descriptive code titles (e.g. `### Full Corrected Code: `ui/main_window.py``),
    and descriptive titles on `#` headings (e.g. `### `ui/dialogs.py` — Styled Confirm Dialog`).
    """
    if is_heading:
        stripped = re.sub(r"^\s*#{1,6}\s*", "", line).strip()
    else:
        stripped = re.sub(
            r"^\s*(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)](?=\s|[`*_]|$)\s*)",
            "",
            line.strip(),
        )
        stripped = _strip_outer_emphasis(stripped)
        stripped = re.sub(
            r"^(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)](?=\s|[`*_]|$)\s*)",
            "",
            stripped,
        )
        stripped = _strip_outer_emphasis(stripped)

    if not stripped:
        return True

    # Multiple distinct backticked filepaths on a single line indicate comparison/prose
    # (ignore bare dotted code symbols like `tk.Combobox` or `self.root`).
    bt_paths = []
    for m in re.finditer(r"`([^`]+)`", stripped):
        cand = m.group(1).strip()
        if _score_filepath_candidate(cand, has_file_keyword=False) is not None:
            bt_paths.append(_canonical_block_key(cand))
    if len(set(bt_paths)) > 1:
        return True

    # Strip trailing parenthetical note only when the chosen path is outside it
    # (e.g. allow `### `config.py` (Added THEME)` but reject `### Slow (`utils.py`)`
    # and reject `### `config.py` (example snippet)`).
    work = stripped
    m_trail = re.search(r"\s*\*{0,2}\(([^)]*)\)\*{0,3}\s*:?\s*$", work)
    if m_trail:
        paren_inner = m_trail.group(1)
        path_in_paren = (
            chosen_path.lower() in paren_inner.lower()
            or chosen_path.replace("/", "\\").lower() in paren_inner.lower()
        )
        if not path_in_paren:
            paren_words = {
                w.lower()
                for w in re.split(r"[^A-Za-z0-9_]+", paren_inner)
                if w
            }
            if paren_words & SNIPPET_PAREN_WORDS:
                return True
            work = work[: m_trail.start()].strip()

    # Split around the chosen filepath (both / and \ variants) so prose before the path
    # is strictly rejected while separated descriptive titles after `#` headings are allowed.
    alt_path = chosen_path.replace("/", "\\")
    m_path = None
    for p_variant in (chosen_path, alt_path):
        m_path = re.search(
            rf"`\s*{re.escape(p_variant)}\s*`", work, flags=re.IGNORECASE
        )
        if m_path is not None:
            break
    if m_path is None:
        for p_variant in (chosen_path, alt_path):
            m_path = re.search(
                rf"(?<![A-Za-z0-9_./\\-]){re.escape(p_variant)}(?![A-Za-z0-9_./\\-])",
                work,
                flags=re.IGNORECASE,
            )
            if m_path is not None:
                break

    if m_path is None:
        return True

    before_raw = work[: m_path.start()]
    after_raw = work[m_path.end() :]

    before_words = _extract_marker_words(before_raw)
    if not _is_marker_words_allowed(before_words):
        return True

    after_words = _extract_marker_words(after_raw)
    if not after_words:
        return False

    if _is_marker_words_allowed(after_words):
        return False

    # Allow descriptive titles on `#` headings (e.g. `— Styled Confirm Dialog`,
    # `: Confirm Dialog`, `- Helper Functions`), unless they mention snippet/example terms.
    # Non-heading labels with trailing prose are treated as prose summaries/callouts.
    if is_heading:
        after_trimmed = re.sub(r"^[*_`\"'\s]+", "", after_raw)
        has_desc_separator = bool(re.match(r"^(?:—|–|-|:|\||/|\()", after_trimmed))
        if has_desc_separator and not (set(after_words) & SNIPPET_PAREN_WORDS):
            return False

    return True


def _is_valid_file_marker_line(line: str) -> bool:
    is_heading = bool(_HEADING_RE.match(line))
    is_label = bool(_LABEL_RE.match(line))
    if not (is_heading or is_label):
        return False
    fpath, _ = extract_filepath_from_line(line)
    return bool(fpath and not _is_prose_marker(line, fpath, is_heading=is_heading))


def _py_str_prefix(line: str, quote_idx: int) -> Optional[str]:
    k = quote_idx - 1
    while k >= 0 and (line[k].isalnum() or line[k] == "_"):
        k -= 1
    prefix = line[k + 1 : quote_idx].lower()
    return prefix if prefix in VALID_PY_STR_PREFIXES else None


def _advance_py_tquote_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """
    Track Python multiline string and PEP 701 f-string `{...}` state across lines
    so triple-backtick fences embedded inside Python multiline strings/docstrings
    (including Python 3.12+ same-quote nested f-strings) are not treated as closes.
    """
    frames: List[Tuple] = list(state) if state else []
    i = 0
    n = len(line)
    line_continues = False

    while i < n:
        top = frames[-1] if frames else None

        if top is not None and top[0] == "STR":
            _, quote, is_f, is_raw = top
            if line.startswith(quote, i):
                frames.pop()
                i += len(quote)
                continue
            if line[i] == "\\":
                if i + 1 >= n:
                    line_continues = True
                    i = n
                    break
                if is_f and line[i + 1] in ("{", "}"):
                    # In Python f-strings, `\{` / `\}` keep braces active for interpolation.
                    i += 1
                    continue
                if not is_raw and line.startswith("\\N{", i):
                    close_b = line.find("}", i + 3)
                    if close_b != -1:
                        i = close_b + 1
                        continue
                i += 2
                continue
            if is_f:
                if line.startswith("{{", i) or line.startswith("}}", i):
                    i += 2
                    continue
                if line[i] == "{":
                    frames.append(("EXPR", 0, False))
                    i += 1
                    continue
            i += 1
            continue

        if top is not None and top[0] == "EXPR" and top[2]:
            # Format spec after top-level `:` inside f-string `{...}`: quotes are literal.
            outer_is_raw = (
                len(frames) >= 2 and frames[-2][0] == "STR" and bool(frames[-2][3])
            )
            if not outer_is_raw and line.startswith("\\N{", i):
                close_b = line.find("}", i + 3)
                if close_b != -1:
                    i = close_b + 1
                    continue
            if line[i] == "{":
                frames.append(("EXPR", 0, False))
                i += 1
                continue
            if line[i] == "}":
                frames.pop()
                i += 1
                continue
            i += 1
            continue

        # Scanning Python code (either top-level or inside an f-string EXPR)
        ch = line[i]
        if ch == "#":
            break

        if top is not None and top[0] == "EXPR":
            paren_depth = top[1]
            if ch in ("(", "[", "{"):
                frames[-1] = ("EXPR", paren_depth + 1, False)
                i += 1
                continue
            if ch in (")", "]"):
                if paren_depth > 0:
                    frames[-1] = ("EXPR", paren_depth - 1, False)
                i += 1
                continue
            if ch == "}":
                if paren_depth > 0:
                    frames[-1] = ("EXPR", paren_depth - 1, False)
                else:
                    frames.pop()
                i += 1
                continue
            if ch == ":" and paren_depth == 0 and not line.startswith(":=", i):
                frames[-1] = ("EXPR", 0, True)
                i += 1
                continue

        if ch in ('"', "'"):
            if line.startswith('"""', i):
                quote = '"""'
            elif line.startswith("'''", i):
                quote = "'''"
            else:
                quote = ch
            prefix = _py_str_prefix(line, i)
            is_f = prefix is not None and "f" in prefix
            is_raw = prefix is not None and "r" in prefix
            frames.append(("STR", quote, is_f, is_raw))
            i += len(quote)
            continue

        i += 1

    if not line_continues:
        # Single-line quotes cannot span newlines unless inside an EXPR or continued with `\`
        while frames and frames[-1][0] == "STR" and frames[-1][1] in ('"', "'"):
            frames.pop()

    return tuple(frames) if frames else None


def _has_later_outer_close(
    lines: List[str],
    cur_idx: int,
    close_re: re.Pattern,
    fence_open_re: re.Pattern,
    fence_char: str,
    fence_len: int,
    open_indent_len: int,
    embedded_depth: int,
    py_tquote_state: Optional[Tuple[Tuple, ...]],
    is_py_fence: bool,
) -> bool:
    """
    Verify via lookahead whether a candidate closing fence at `cur_idx` is embedded
    inside code (either embedded fenced snippet(s) or a Python triple-quoted string)
    with a real outer closing fence appearing later before any new file section opens.
    """
    depth = max(0, embedded_depth - 1) if embedded_depth > 0 else 0
    tq = py_tquote_state
    saw_file_marker = False

    for j in range(cur_idx + 1, len(lines)):
        ln = lines[j]
        m_close = close_re.match(ln)
        is_close = (
            m_close is not None
            and len(m_close.group(1).expandtabs(4)) <= open_indent_len + 3
        )
        m_open = fence_open_re.match(ln)
        is_tagged_open = False
        if m_open is not None:
            efc = m_open.group(2)[0]
            efl = len(m_open.group(2))
            eflang = m_open.group(3).strip()
            is_tagged_open = (
                efc == fence_char
                and efl >= fence_len
                and bool(eflang)
                and not (efc == "`" and "`" in eflang)
            )

        if tq is not None:
            if is_tagged_open:
                depth += 1
            elif is_close:
                if depth > 0:
                    depth -= 1
                elif saw_file_marker:
                    return False
            elif depth == 0 and _is_valid_file_marker_line(ln):
                saw_file_marker = True

            if is_py_fence:
                prev_tq = tq
                tq = _advance_py_tquote_state(ln, tq)
                if prev_tq is not None and tq is None:
                    # If an unclosed triple-quote from the previous block closed inside a
                    # new file-marked fenced block, cur_idx was the real closing fence.
                    if depth > 0 and saw_file_marker:
                        return False
                    if depth == 0:
                        saw_file_marker = False
            continue

        if is_close:
            if depth == 0:
                return not saw_file_marker
            depth -= 1
            continue

        if is_tagged_open:
            if depth == 0 and saw_file_marker:
                return False
            depth += 1
            continue

        if depth == 0 and _is_valid_file_marker_line(ln):
            saw_file_marker = True
            continue

        if is_py_fence:
            tq = _advance_py_tquote_state(ln, tq)

    return False


def _leading_indent_cols(line: str) -> int:
    cols = 0
    for ch in line:
        if ch == " ":
            cols += 1
        elif ch == "\t":
            cols += 4 - (cols % 4)
        else:
            break
    return cols


def _strip_indent_cols(line: str, cols: int) -> str:
    if cols <= 0 or not line:
        return line
    removed = 0
    i = 0
    while i < len(line) and removed < cols:
        ch = line[i]
        if ch == " ":
            removed += 1
            i += 1
        elif ch == "\t":
            tab_w = 4 - (removed % 4)
            if removed + tab_w <= cols:
                removed += tab_w
                i += 1
            else:
                spaces_left = tab_w - (cols - removed)
                return (" " * spaces_left) + line[i + 1 :]
        else:
            break
    return line[i:]


def _dedent_fence_lines(code_lines: List[str], open_indent_len: int) -> List[str]:
    if open_indent_len <= 0 or not code_lines:
        return code_lines
    non_empty_indents = [_leading_indent_cols(ln) for ln in code_lines if ln.strip()]
    if non_empty_indents and min(non_empty_indents) >= open_indent_len:
        return [_strip_indent_cols(ln, open_indent_len) for ln in code_lines]
    return code_lines


def parse_markdown_raw(doc_path: Path) -> List[FileBlock]:
    """
    Parse all headings / file labels + fenced code blocks from a .md or .txt file
    without deduplicating repeated paths.
    """
    blocks: List[FileBlock] = []
    pending_path: Optional[str] = None
    pending_status: str = ""
    pending_line: int = 0
    pending_from_heading: bool = False
    pending_after_skipped: bool = False
    lines_since_marker: int = 0

    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_lang = ""
    open_indent_len = 0
    skip_current_fence = False
    is_py_fence = False
    embedded_fence_depth = 0
    py_tquote_state: Optional[Tuple[Tuple, ...]] = None
    close_re: Optional[re.Pattern] = None
    code_lines: List[str] = []

    with doc_path.open("r", encoding="utf-8-sig", errors="replace") as fh:
        lines = fh.read().splitlines()

    for i, line in enumerate(lines, start=1):
        if not in_fence:
            m_open = _FENCE_OPEN_RE.match(line)
            if m_open:
                indent_str = m_open.group(1)
                fc = m_open.group(2)[0]
                fl = len(m_open.group(2))
                flang = m_open.group(3).strip()
                # CommonMark: backtick fence info strings cannot contain backticks
                if not (fc == "`" and "`" in flang):
                    open_indent_len = len(indent_str.expandtabs(4))
                    fence_char = fc
                    fence_len = fl
                    fence_lang = flang
                    close_re = re.compile(
                        rf"^([ \t]*){re.escape(fence_char)}{{{fence_len},}}[ \t]*$"
                    )
                    skip_current_fence = bool(
                        pending_path
                        and _is_incompatible_fence_lang(pending_path, fence_lang)
                    )
                    lang_tok = fence_lang.split()[0].lower() if fence_lang else ""
                    is_py_fence = (
                        lang_tok in PYTHON_FENCE_LANGS
                        if lang_tok
                        else bool(
                            pending_path
                            and pending_path.lower().endswith((".py", ".pyw", ".pyi"))
                        )
                    )
                    embedded_fence_depth = 0
                    py_tquote_state = None
                    in_fence = True
                    code_lines = []
                    continue

            is_heading = bool(_HEADING_RE.match(line))
            is_label = bool(_LABEL_RE.match(line))
            if is_heading or is_label:
                fpath, fstatus = extract_filepath_from_line(line)
                if fpath and _is_prose_marker(line, fpath, is_heading=is_heading):
                    fpath, fstatus = None, ""

                if fpath:
                    pending_path = fpath
                    pending_status = fstatus
                    pending_line = i
                    pending_from_heading = is_heading
                    pending_after_skipped = False
                    lines_since_marker = 0
                else:
                    keep_pending, hint = _is_status_or_code_label(line)
                    if keep_pending and pending_path:
                        if hint and not pending_status:
                            pending_status = hint
                        lines_since_marker = 0
                    else:
                        # Standalone headings/bold labels without a valid filepath (e.g.
                        # **Note:**, **Example:**, ### Root Cause, or rejected prose callouts)
                        # must not bind subsequent fences.
                        pending_path = None
                        pending_status = ""
                        pending_from_heading = False
                        pending_after_skipped = False
                        lines_since_marker = 0
            else:
                if line.strip() and pending_path:
                    lines_since_marker += 1
                    max_lines = (
                        2
                        if pending_after_skipped
                        else (30 if pending_from_heading else 12)
                    )
                    if lines_since_marker > max_lines:
                        pending_path = None
                        pending_status = ""
                        pending_from_heading = False
                        pending_after_skipped = False
                        lines_since_marker = 0
        else:
            m_close = close_re.match(line) if close_re is not None else None
            if (
                m_close is not None
                and len(m_close.group(1).expandtabs(4)) <= open_indent_len + 3
            ):
                if (
                    not skip_current_fence
                    and (embedded_fence_depth > 0 or py_tquote_state is not None)
                    and _has_later_outer_close(
                        lines=lines,
                        cur_idx=i - 1,
                        close_re=close_re,
                        fence_open_re=_FENCE_OPEN_RE,
                        fence_char=fence_char,
                        fence_len=fence_len,
                        open_indent_len=open_indent_len,
                        embedded_depth=embedded_fence_depth,
                        py_tquote_state=py_tquote_state,
                        is_py_fence=is_py_fence,
                    )
                ):
                    if embedded_fence_depth > 0:
                        embedded_fence_depth -= 1
                    code_lines.append(line)
                    continue

                in_fence = False
                embedded_fence_depth = 0
                py_tquote_state = None
                if pending_path and not skip_current_fence:
                    dedented = _dedent_fence_lines(code_lines, open_indent_len)
                    code_text = ("\n".join(dedented) + "\n") if dedented else ""
                    blocks.append(
                        FileBlock(
                            raw_path=pending_path,
                            status_hint=pending_status,
                            code=code_text,
                            language=fence_lang,
                            line_no=pending_line,
                            truncated=False,
                        )
                    )
                    pending_path = None
                    pending_status = ""
                    pending_from_heading = False
                    pending_after_skipped = False
                    lines_since_marker = 0
                elif pending_path and skip_current_fence:
                    # Do not let a heading with only an incompatible snippet stay sticky indefinitely.
                    pending_from_heading = False
                    pending_after_skipped = True
                    lines_since_marker = 0
                skip_current_fence = False
            elif not skip_current_fence:
                m_emb_open = _FENCE_OPEN_RE.match(line)
                if m_emb_open is not None:
                    efc = m_emb_open.group(2)[0]
                    efl = len(m_emb_open.group(2))
                    eflang = m_emb_open.group(3).strip()
                    if (
                        efc == fence_char
                        and efl >= fence_len
                        and eflang
                        and not (efc == "`" and "`" in eflang)
                    ):
                        embedded_fence_depth += 1
                if is_py_fence:
                    py_tquote_state = _advance_py_tquote_state(line, py_tquote_state)
                code_lines.append(line)

    # Flush unclosed trailing fence if the file appears truncated at EOF
    if (
        in_fence
        and pending_path
        and not skip_current_fence
        and any(ln.strip() for ln in code_lines)
    ):
        dedented = _dedent_fence_lines(code_lines, open_indent_len)
        code_text = ("\n".join(dedented) + "\n") if dedented else ""
        blocks.append(
            FileBlock(
                raw_path=pending_path,
                status_hint=pending_status,
                code=code_text,
                language=fence_lang,
                line_no=pending_line,
                truncated=True,
            )
        )

    return blocks


def dedupe_blocks(
    blocks: List[FileBlock], keep: str = "last"
) -> Tuple[List[FileBlock], List[Tuple[str, List[int]]]]:
    """
    Deduplicate FileBlocks sharing the same normalized path using `keep` ('last' or 'first').
    Returns `(deduped_blocks, duplicate_entries)` where `duplicate_entries` lists
    `(canonical_path, [line_numbers])` for any path appearing multiple times.
    """
    deduped: Dict[str, FileBlock] = {}
    order: List[str] = []
    seen_lines: Dict[str, List[int]] = {}
    for b in blocks:
        key = _canonical_block_key(b.raw_path)
        seen_lines.setdefault(key, []).append(b.line_no)
        if key not in deduped:
            order.append(key)
            deduped[key] = b
        elif keep == "last":
            deduped[key] = b

    duplicates = [(k, seen_lines[k]) for k in order if len(seen_lines[k]) > 1]
    return [deduped[k] for k in order], duplicates


def parse_markdown_files(
    doc_path: Path, keep: str = "last"
) -> Tuple[List[FileBlock], List[Tuple[str, List[int]]]]:
    """
    Parse headings / file labels + fenced code blocks from a .md or .txt file.
    Returns `(deduped_blocks, duplicate_entries)`.
    """
    return dedupe_blocks(parse_markdown_raw(doc_path), keep=keep)


# ---------------------------------------------------------------------------
# Project Structure Scanning & Smart Path Resolution
# ---------------------------------------------------------------------------

@dataclass
class PlannedChange:
    block: FileBlock
    target_path: Path
    rel_target: str
    action: str  # "REPLACE" or "CREATE"
    reason: str
    ambiguous_matches: Tuple[str, ...] = ()


def scan_project_tree(root: Path) -> Tuple[List[Path], List[Path]]:
    """Return (relative_file_paths, relative_dir_paths) under `root`."""
    files: List[Path] = []
    dirs: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in sorted(dirnames) if d not in IGNORED_DIRS]
        rel_dir = Path(dirpath).relative_to(root)
        if str(rel_dir) != ".":
            dirs.append(rel_dir)
        for fname in sorted(filenames):
            files.append(rel_dir / fname if str(rel_dir) != "." else Path(fname))
    return files, dirs


def _clean_rel_parts(raw_path: str) -> str:
    p = strip_dot_slash(raw_path.replace("\\", "/")).lstrip("/")
    parts = [part for part in p.split("/") if part not in ("", ".")]
    if ".." in parts:
        raise ValueError(f"Unsafe relative path with '..': {raw_path}")
    return "/".join(parts)


def _should_strip_wrapper_prefix(blocks: List[FileBlock], project_root: Path) -> bool:
    """
    Strip `<project_root.name>/` globally only when multiple blocks uniformly
    use it as a wrapper prefix and `<project_root>/<project_root.name>` is not an
    actual project subdirectory.
    """
    root_name = project_root.name
    if not root_name or (project_root / root_name).is_dir():
        return False

    cleaned: List[str] = []
    for b in blocks:
        try:
            cp = _clean_rel_parts(b.raw_path)
            if cp:
                cleaned.append(cp)
        except ValueError:
            continue

    return len(cleaned) >= 2 and all(cp.startswith(root_name + "/") for cp in cleaned)


def normalize_rel_path(
    raw_path: str, project_root: Path, allow_wrapper_strip: bool = False
) -> str:
    p = _clean_rel_parts(raw_path)
    root_name = project_root.name
    if root_name and p.startswith(root_name + "/"):
        remainder = p[len(root_name) + 1 :]
        if remainder and not (project_root / p).exists():
            if allow_wrapper_strip or (project_root / remainder).exists():
                p = remainder
    return p


def detect_dominant_subroot(
    blocks: List[FileBlock],
    existing_files: List[Path],
    project_root: Path,
    allow_wrapper_strip: bool = False,
) -> str:
    prefix_counts: Counter = Counter()
    existing_posix = [f.as_posix() for f in existing_files]

    for b in blocks:
        try:
            norm = normalize_rel_path(
                b.raw_path, project_root, allow_wrapper_strip=allow_wrapper_strip
            )
        except ValueError:
            continue
        if not norm:
            continue
        if (project_root / norm).is_file():
            prefix_counts[""] += 1
            continue
        matches = [ef for ef in existing_posix if ef == norm or ef.endswith("/" + norm)]
        if len(matches) == 1:
            matched = matches[0]
            if matched == norm:
                prefix_counts[""] += 1
            else:
                prefix = matched[: len(matched) - len(norm) - 1]
                prefix_counts[prefix] += 1

    if not prefix_counts:
        return ""
    most_common = prefix_counts.most_common(2)
    best_prefix, best_count = most_common[0]
    if best_prefix and best_count >= 2:
        if len(most_common) == 1 or best_count > most_common[1][1]:
            return best_prefix
    return ""


def _safe_target(project_root: Path, rel_path: str) -> Path:
    root_resolved = project_root.resolve()
    target = (root_resolved / rel_path).resolve()
    target.relative_to(root_resolved)  # Raises ValueError if outside project_root
    return target


def _extract_subroot_from_match(matched_rel: str, suffix: str) -> str:
    if matched_rel == suffix:
        return ""
    if matched_rel.endswith("/" + suffix):
        return matched_rel[: len(matched_rel) - len(suffix) - 1]
    return ""


def _collect_subroot_options(
    norm_entries: List[str],
    existing_posix: List[str],
    existing_dir_posix: List[str],
    project_root: Path,
    dominant_prefix: str,
) -> List[Tuple[str, int, int]]:
    """
    Identify competing project subroots whenever blocks match multiple files or
    parent directories and cannot be disambiguated by a single dominant prefix.
    Returns `[(subroot_prefix, matched_files, matched_dirs), ...]` sorted best-first.
    """
    existing_set = set(existing_posix)
    existing_dir_set = set(existing_dir_posix)
    candidate_subroots: Set[str] = set()

    for norm in norm_entries:
        if (project_root / norm).is_file():
            continue
        matches = [ef for ef in existing_posix if ef == norm or ef.endswith("/" + norm)]
        if len(matches) > 1 and not (
            dominant_prefix and f"{dominant_prefix}/{norm}" in matches
        ):
            for m in matches:
                sr = _extract_subroot_from_match(m, norm)
                if sr:
                    candidate_subroots.add(sr)
            continue

        if not matches:
            norm_parent = Path(norm).parent.as_posix()
            if norm_parent != "." and not (project_root / norm_parent).is_dir():
                if dominant_prefix and (
                    (project_root / dominant_prefix / norm_parent).is_dir()
                ):
                    continue
                dir_matches = [
                    ed
                    for ed in existing_dir_posix
                    if ed == norm_parent or ed.endswith("/" + norm_parent)
                ]
                if len(dir_matches) > 1:
                    for ed in dir_matches:
                        sr = _extract_subroot_from_match(ed, norm_parent)
                        if sr:
                            candidate_subroots.add(sr)
                elif not dir_matches and "/" in norm_parent:
                    top_seg = norm_parent.split("/")[0]
                    top_matches = [
                        ed
                        for ed in existing_dir_posix
                        if ed == top_seg or ed.endswith("/" + top_seg)
                    ]
                    if len(top_matches) > 1:
                        for ed in top_matches:
                            sr = _extract_subroot_from_match(ed, top_seg)
                            if sr:
                                candidate_subroots.add(sr)

    if not candidate_subroots:
        return []

    scored: List[Tuple[str, int, int]] = []
    for sr in candidate_subroots:
        file_hits = 0
        dir_hits = 0
        for norm in norm_entries:
            prefixed_file = f"{sr}/{norm}"
            if prefixed_file in existing_set:
                file_hits += 1
            norm_parent = Path(norm).parent.as_posix()
            prefixed_dir = sr if norm_parent == "." else f"{sr}/{norm_parent}"
            if prefixed_dir in existing_dir_set:
                dir_hits += 1
        if file_hits > 0 or dir_hits > 0:
            scored.append((sr, file_hits, dir_hits))

    scored.sort(key=lambda item: (-item[1], -item[2], len(item[0]), item[0]))
    return scored


def _format_ambiguous_reason(matches: List[str]) -> str:
    dirs = []
    for m in matches:
        d = (m.rsplit("/", 1)[0] + "/") if "/" in m else "./"
        if d not in dirs:
            dirs.append(d)
    preview = ", ".join(dirs[:3])
    if len(dirs) > 3:
        preview += f" +{len(dirs) - 3}"
    return f"Ambiguous ({len(matches)} matches: {preview})"


def resolve_changes(
    blocks: List[FileBlock],
    project_root: Path,
    use_smart_mapping: bool = True,
    keep_duplicates: str = "last",
    forced_subroot: Optional[str] = None,
) -> Tuple[
    List[PlannedChange],
    str,
    List[Tuple[str, List[str]]],
    List[Tuple[str, int, int]],
]:
    existing_files, existing_dirs = scan_project_tree(project_root)
    existing_posix = [f.as_posix() for f in existing_files]
    existing_dir_posix = [d.as_posix() for d in existing_dirs]

    allow_wrapper_strip = _should_strip_wrapper_prefix(blocks, project_root)
    dominant_prefix = (
        detect_dominant_subroot(
            blocks,
            existing_files,
            project_root,
            allow_wrapper_strip=allow_wrapper_strip,
        )
        if use_smart_mapping
        else ""
    )

    prepared: List[Tuple[FileBlock, str, Path]] = []
    for b in blocks:
        try:
            norm = normalize_rel_path(
                b.raw_path, project_root, allow_wrapper_strip=allow_wrapper_strip
            )
        except ValueError:
            continue
        if not norm or norm == ".":
            continue
        try:
            direct_target = _safe_target(project_root, norm)
        except ValueError:
            continue
        prepared.append((b, norm, direct_target))

    subroot_options: List[Tuple[str, int, int]] = (
        _collect_subroot_options(
            [norm for _, norm, _ in prepared],
            existing_posix,
            existing_dir_posix,
            project_root,
            dominant_prefix,
        )
        if use_smart_mapping
        else []
    )

    clean_forced = forced_subroot.strip("/") if forced_subroot else ""

    plans: List[PlannedChange] = []
    for b, norm, direct_target in prepared:
        if use_smart_mapping and clean_forced:
            prefixed = f"{clean_forced}/{norm}"
            nested_dup_root = project_root / clean_forced / clean_forced
            prefixed_parent = Path(prefixed).parent.as_posix()
            if (
                norm.startswith(clean_forced + "/")
                and not (project_root / prefixed).is_file()
                and not (
                    prefixed_parent != "."
                    and (project_root / prefixed_parent).is_dir()
                )
                and not nested_dup_root.is_dir()
            ):
                candidate_rel = norm
            else:
                candidate_rel = prefixed
            try:
                target_path = _safe_target(project_root, candidate_rel)
            except ValueError:
                continue
            action = "REPLACE" if target_path.is_file() else "CREATE"
            reason = (
                f"Selected subtree ({clean_forced}/)"
                if action == "REPLACE"
                else f"New file in subtree ({clean_forced}/)"
            )
            plans.append(
                PlannedChange(
                    block=b,
                    target_path=target_path,
                    rel_target=candidate_rel,
                    action=action,
                    reason=reason,
                )
            )
            continue

        if direct_target.is_file():
            plans.append(
                PlannedChange(
                    block=b,
                    target_path=direct_target,
                    rel_target=norm,
                    action="REPLACE",
                    reason="Exact path match",
                )
            )
            continue

        if use_smart_mapping:
            matches = [ef for ef in existing_posix if ef == norm or ef.endswith("/" + norm)]
            if len(matches) == 1:
                matched_rel = matches[0]
                plans.append(
                    PlannedChange(
                        block=b,
                        target_path=_safe_target(project_root, matched_rel),
                        rel_target=matched_rel,
                        action="REPLACE",
                        reason=f"Matched existing ({matched_rel})",
                    )
                )
                continue

            if len(matches) > 1:
                if dominant_prefix and f"{dominant_prefix}/{norm}" in matches:
                    matched_rel = f"{dominant_prefix}/{norm}"
                    plans.append(
                        PlannedChange(
                            block=b,
                            target_path=_safe_target(project_root, matched_rel),
                            rel_target=matched_rel,
                            action="REPLACE",
                            reason=f"Mapped to package root ({dominant_prefix}/)",
                        )
                    )
                    continue

                plans.append(
                    PlannedChange(
                        block=b,
                        target_path=direct_target,
                        rel_target=norm,
                        action="CREATE",
                        reason=_format_ambiguous_reason(matches),
                        ambiguous_matches=tuple(matches),
                    )
                )
                continue

            norm_parent = Path(norm).parent.as_posix()
            if dominant_prefix:
                dom_parent_ok = (
                    norm_parent == "."
                    or (project_root / dominant_prefix / norm_parent).is_dir()
                )
                if dom_parent_ok:
                    candidate_rel = f"{dominant_prefix}/{norm}"
                    candidate_path = _safe_target(project_root, candidate_rel)
                    action = "REPLACE" if candidate_path.is_file() else "CREATE"
                    plans.append(
                        PlannedChange(
                            block=b,
                            target_path=candidate_path,
                            rel_target=candidate_rel,
                            action=action,
                            reason=f"Mapped to package root ({dominant_prefix}/)",
                        )
                    )
                    continue

            if norm_parent != ".":
                if (project_root / norm_parent).is_dir():
                    plans.append(
                        PlannedChange(
                            block=b,
                            target_path=direct_target,
                            rel_target=norm,
                            action="CREATE",
                            reason=f"Matched existing dir ({norm_parent}/)",
                        )
                    )
                    continue

                dir_matches = [
                    ed
                    for ed in existing_dir_posix
                    if ed == norm_parent or ed.endswith("/" + norm_parent)
                ]
                if not dir_matches and "/" in norm_parent:
                    top_seg = norm_parent.split("/")[0]
                    top_matches = [
                        ed
                        for ed in existing_dir_posix
                        if ed == top_seg or ed.endswith("/" + top_seg)
                    ]
                    if len(top_matches) == 1:
                        base_sub = top_matches[0][: -len(top_seg)].rstrip("/")
                        candidate_rel = f"{base_sub}/{norm}" if base_sub else norm
                        plans.append(
                            PlannedChange(
                                block=b,
                                target_path=_safe_target(project_root, candidate_rel),
                                rel_target=candidate_rel,
                                action="CREATE",
                                reason=f"Matched parent tree ({top_matches[0]}/)",
                            )
                        )
                        continue
                    if len(top_matches) > 1 and not dominant_prefix:
                        amb_dirs = [f"{ed}/..." for ed in top_matches]
                        plans.append(
                            PlannedChange(
                                block=b,
                                target_path=direct_target,
                                rel_target=norm,
                                action="CREATE",
                                reason=_format_ambiguous_reason(amb_dirs),
                                ambiguous_matches=tuple(amb_dirs),
                            )
                        )
                        continue
                elif len(dir_matches) == 1:
                    prefix = dir_matches[0][: len(dir_matches[0]) - len(norm_parent)].rstrip("/")
                    candidate_rel = f"{prefix}/{norm}" if prefix else norm
                    plans.append(
                        PlannedChange(
                            block=b,
                            target_path=_safe_target(project_root, candidate_rel),
                            rel_target=candidate_rel,
                            action="CREATE",
                            reason=f"Matched existing dir ({dir_matches[0]}/)",
                        )
                    )
                    continue
                elif len(dir_matches) > 1 and not dominant_prefix:
                    amb_dirs = [f"{ed}/" for ed in dir_matches]
                    plans.append(
                        PlannedChange(
                            block=b,
                            target_path=direct_target,
                            rel_target=norm,
                            action="CREATE",
                            reason=_format_ambiguous_reason(amb_dirs),
                            ambiguous_matches=tuple(amb_dirs),
                        )
                    )
                    continue

            if dominant_prefix:
                candidate_rel = f"{dominant_prefix}/{norm}"
                candidate_path = _safe_target(project_root, candidate_rel)
                action = "REPLACE" if candidate_path.is_file() else "CREATE"
                plans.append(
                    PlannedChange(
                        block=b,
                        target_path=candidate_path,
                        rel_target=candidate_rel,
                        action=action,
                        reason=f"Mapped to package root ({dominant_prefix}/)",
                    )
                )
                continue

        plans.append(
            PlannedChange(
                block=b,
                target_path=direct_target,
                rel_target=norm,
                action="CREATE",
                reason="New file at root",
            )
        )

    # Deduplicate by resolved target_path using `keep_duplicates` ('last' or 'first')
    # while surfacing any collisions to the user.
    deduped_plans: Dict[Path, PlannedChange] = {}
    plan_order: List[Path] = []
    target_sources: Dict[Path, List[str]] = {}
    for p in plans:
        key = p.target_path.resolve()
        target_sources.setdefault(key, []).append(p.block.raw_path)
        if key not in deduped_plans:
            plan_order.append(key)
            deduped_plans[key] = p
        elif keep_duplicates == "last":
            deduped_plans[key] = p

    collisions = [
        (deduped_plans[k].rel_target, target_sources[k])
        for k in plan_order
        if len(target_sources[k]) > 1
    ]
    return (
        [deduped_plans[k] for k in plan_order],
        (clean_forced if (use_smart_mapping and clean_forced) else dominant_prefix),
        collisions,
        subroot_options,
    )


# ---------------------------------------------------------------------------
# File Application & Backup
# ---------------------------------------------------------------------------

def _detect_bytes_newline(data: bytes) -> Optional[str]:
    crlf = data.count(b"\r\n")
    lf = data.count(b"\n") - crlf
    if crlf > lf:
        return "\r\n"
    if lf > 0:
        return "\n"
    cr = data.count(b"\r") - crlf
    if cr > 0:
        return "\r"
    return None


def _infer_project_default_newline(
    plans: List[PlannedChange], project_root: Path
) -> str:
    crlf_votes = 0
    lf_votes = 0
    checked = 0

    def _vote(path: Path) -> None:
        nonlocal crlf_votes, lf_votes, checked
        try:
            data = path.read_bytes()[:65536]
        except OSError:
            return
        nl = _detect_bytes_newline(data)
        if nl == "\r\n":
            crlf_votes += 1
            checked += 1
        elif nl == "\n":
            lf_votes += 1
            checked += 1

    for p in plans:
        if p.target_path.is_file() and p.target_path.suffix.lower() not in {".bat", ".cmd"}:
            _vote(p.target_path)
            if checked >= 10:
                break

    if checked == 0 and project_root.is_dir():
        for dirpath, dirnames, filenames in os.walk(project_root):
            dirnames[:] = [d for d in sorted(dirnames) if d not in IGNORED_DIRS]
            for fname in sorted(filenames):
                fp = Path(dirpath) / fname
                if (
                    fp.suffix.lower() in KNOWN_FILE_EXTS
                    and fp.suffix.lower() not in {".bat", ".cmd"}
                ):
                    _vote(fp)
                    if checked >= 10:
                        break
            if checked >= 10:
                break

    if crlf_votes > lf_votes:
        return "\r\n"
    return "\n"


def _detect_target_write_format(
    target_path: Path, default_newline: str
) -> Tuple[str, str]:
    """
    Preserve an existing file's line endings (`\r\n`, `\n`, `\r`) and UTF-8 BOM
    when present; for newly created files, follow the inferred project style
    (or CRLF for Windows `.bat`/`.cmd` scripts).
    """
    if target_path.is_file():
        try:
            data = target_path.read_bytes()
            enc = "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"
            nl = _detect_bytes_newline(data)
            if nl is not None:
                return enc, nl
            if target_path.suffix.lower() in {".bat", ".cmd"}:
                return enc, "\r\n"
            return enc, default_newline
        except OSError:
            pass
    if target_path.suffix.lower() in {".bat", ".cmd"}:
        return "utf-8", "\r\n"
    return "utf-8", default_newline


def apply_changes(
    plans: List[PlannedChange], project_root: Path, create_backup: bool = True
) -> Tuple[int, int, Optional[Path], List[str]]:
    replaced = 0
    created = 0
    errors: List[str] = []

    default_newline = _infer_project_default_newline(plans, project_root)

    backup_dir: Optional[Path] = None
    if create_backup and any(
        p.action == "REPLACE" or p.target_path.is_file() for p in plans
    ):
        backups_root = project_root / ".apply_backups"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix_num = 0
        while True:
            folder_name = stamp if suffix_num == 0 else f"{stamp}_{suffix_num:02d}"
            candidate = backups_root / folder_name
            try:
                candidate.mkdir(parents=True, exist_ok=False)
                backup_dir = candidate
                break
            except FileExistsError:
                suffix_num += 1

    for p in plans:
        try:
            is_existing = p.target_path.is_file()
            write_enc, write_nl = _detect_target_write_format(
                p.target_path, default_newline
            )
            if is_existing:
                if backup_dir is not None:
                    bak_dest = backup_dir / p.rel_target
                    bak_dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p.target_path, bak_dest)
                with p.target_path.open("w", encoding=write_enc, newline=write_nl) as f:
                    f.write(p.block.code)
                replaced += 1
            else:
                p.target_path.parent.mkdir(parents=True, exist_ok=True)
                with p.target_path.open("w", encoding=write_enc, newline=write_nl) as f:
                    f.write(p.block.code)
                created += 1
        except Exception as exc:
            errors.append(f"{p.rel_target}: {exc}")

    return replaced, created, backup_dir, errors


# ---------------------------------------------------------------------------
# Discovery & Interactive Flow
# ---------------------------------------------------------------------------

def find_markdown_and_txt_files(cwd: Path) -> List[Path]:
    return [
        p
        for p in sorted(cwd.iterdir(), key=lambda x: x.name.lower())
        if p.is_file() and p.suffix.lower() in TEXT_DOC_EXTS
    ]


def find_candidate_project_dirs(cwd: Path) -> List[Path]:
    return [
        p
        for p in sorted(cwd.iterdir(), key=lambda x: x.name.lower())
        if p.is_dir() and p.name not in IGNORED_DIRS and not p.name.startswith(".")
    ]


def count_py_files_fast(root: Path) -> int:
    count = 0
    for _, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS and not d.startswith(".")]
        count += sum(1 for f in filenames if f.endswith(".py"))
    return count


def _format_size(size_bytes: int) -> str:
    if size_bytes >= 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / 1024.0:.1f} KB"


def choose_markdown_file(
    cwd: Path,
) -> Optional[Tuple[Path, List[FileBlock]]]:
    docs = find_markdown_and_txt_files(cwd)
    if not docs:
        clear_screen()
        print(f"{Color.RED}No .md or .txt files found in:{Color.RESET} {cwd}")
        return None

    raw_cache: List[Optional[List[FileBlock]]] = []
    options: List[Tuple[str, str]] = []
    for p in docs:
        size_bytes = p.stat().st_size
        size_str = _format_size(size_bytes)
        if size_bytes <= MAX_EAGER_PARSE_BYTES:
            raw_blocks = parse_markdown_raw(p)
            deduped, duplicates = dedupe_blocks(raw_blocks, keep="last")
            raw_cache.append(raw_blocks)
            dup_txt = f", {len(duplicates)} duplicate(s)" if duplicates else ""
            trunc_txt = ", truncated EOF!" if any(b.truncated for b in raw_blocks) else ""
            desc = f"({size_str}, {len(deduped)} code file(s) detected{dup_txt}{trunc_txt})"
        else:
            raw_cache.append(None)
            desc = f"({size_str}, large file — press Enter to scan)"
        options.append((p.name, desc))

    choice = interactive_menu(
        title="Select Markdown / Text File to Apply",
        subtitle=f"Directory: {cwd}",
        options=options,
    )
    if choice is None:
        return None

    cached = raw_cache[choice]
    if cached is None:
        clear_screen()
        print(f"{Color.DIM}Scanning {docs[choice].name}...{Color.RESET}")
        raw_blocks = parse_markdown_raw(docs[choice])
    else:
        raw_blocks = cached
    return docs[choice], raw_blocks


def choose_project_root(cwd: Path, cli_root: Optional[Path]) -> Optional[Path]:
    cli_warning = ""
    if cli_root is not None:
        if cli_root.is_dir():
            return cli_root
        cli_warning = f"CLI path not found: {cli_root}"

    while True:
        candidates = find_candidate_project_dirs(cwd)
        options: List[Tuple[str, str]] = []
        actions: List[Tuple[str, Optional[Path]]] = []

        for d in candidates:
            file_count = count_py_files_fast(d)
            hint = f"({file_count} .py files)" if file_count else "(directory)"
            options.append((f"{d.name}/", hint))
            actions.append(("DIR", d))

        options.append((".", "(current working directory)"))
        actions.append(("DIR", cwd))

        options.append(("+ Create new directory...", "(create a new project folder)"))
        actions.append(("CREATE_NEW", None))

        options.append(("Enter / Paste custom project root path...", "(existing or new path)"))
        actions.append(("CUSTOM_PATH", None))

        subtitle = f"Current directory: {cwd}"
        if cli_warning:
            subtitle = f"{cli_warning}  |  {subtitle}"

        choice = interactive_menu(
            title="Select Target Project Root Directory",
            subtitle=subtitle,
            options=options,
        )
        if choice is None:
            return None

        kind, picked = actions[choice]
        if kind == "DIR" and picked is not None:
            return picked

        if kind == "CREATE_NEW":
            while True:
                new_dir = prompt_path(
                    f"Enter new directory name or path (relative names go in {cwd}):",
                    base_dir=cwd,
                )
                if new_dir is None:
                    break
                if new_dir.exists():
                    if new_dir.is_dir():
                        if confirm_yes_no(f"Directory '{new_dir}' already exists. Use it?"):
                            return new_dir
                        continue
                    print(f"{Color.RED}A file already exists with that name:{Color.RESET} {new_dir}")
                    continue
                try:
                    new_dir.mkdir(parents=True, exist_ok=True)
                    print(f"{Color.GREEN}Created directory:{Color.RESET} {new_dir}")
                    return new_dir
                except OSError as exc:
                    print(f"{Color.RED}Could not create directory '{new_dir}':{Color.RESET} {exc}")

        if kind == "CUSTOM_PATH":
            while True:
                custom = prompt_path(
                    "Enter the project root directory path:",
                    base_dir=cwd,
                )
                if custom is None:
                    break
                if custom.is_dir():
                    return custom
                if custom.exists():
                    print(f"{Color.RED}That path is a file, not a directory:{Color.RESET} {custom}")
                    continue
                if confirm_yes_no(f"Directory '{custom}' does not exist. Create it?"):
                    try:
                        custom.mkdir(parents=True, exist_ok=True)
                        print(f"{Color.GREEN}Created directory:{Color.RESET} {custom}")
                        return custom
                    except OSError as exc:
                        print(f"{Color.RED}Could not create directory '{custom}':{Color.RESET} {exc}")


def choose_subroot_menu(
    project_root: Path,
    subroot_options: List[Tuple[str, int, int]],
    total_blocks: int,
    current_subroot: Optional[str] = None,
) -> Optional[str]:
    """
    Prompt user to select a target subtree when multiple matching duplicate trees
    exist under `project_root`. Returns selected subtree string, `""` for root,
    or `None` if cancelled.
    """
    options: List[Tuple[str, str]] = []
    values: List[str] = []
    initial_index = 0

    for idx, (sr, file_hits, dir_hits) in enumerate(subroot_options):
        parts = []
        if file_hits:
            parts.append(f"{file_hits}/{total_blocks} file(s)")
        if dir_hits and dir_hits > file_hits:
            parts.append(f"{dir_hits}/{total_blocks} dir(s)")
        desc = f"(matches {', '.join(parts)})"
        options.append((f"Target subtree: {sr}/", desc))
        values.append(sr)
        if current_subroot == sr:
            initial_index = idx

    options.append(
        (
            "Keep selected root as-is",
            "(do not target a subfolder; resolve at selected root)",
        )
    )
    values.append("")
    if current_subroot == "":
        initial_index = len(values) - 1

    choice = interactive_menu(
        title="Multiple Matching Project Trees Detected",
        subtitle=f"Root: {project_root}  |  Choose which subtree to update",
        options=options,
        footer_hint="↑/↓ to choose subtree, Enter to confirm, Esc/Q to change root",
        initial_index=initial_index,
    )
    if choice is None:
        return None
    return values[choice]


def _hint_mismatch_note(p: PlannedChange) -> str:
    hint = p.block.status_hint
    if hint == "NEW" and p.action == "REPLACE":
        return "md: NEW, exists"
    if hint == "UPDATED" and p.action == "CREATE":
        return "md: UPDATED, not found"
    return ""


def inspect_planned_file_screen(plan: PlannedChange) -> None:
    """Display a scrollable code or unified-diff preview for a single planned file."""
    has_existing = plan.target_path.is_file()
    view_mode = "diff" if has_existing else "code"
    scroll_offset = 0

    new_lines = plan.block.code.splitlines()
    diff_lines: List[str] = []
    if has_existing:
        try:
            old_text = plan.target_path.read_text(encoding="utf-8-sig", errors="replace")
            old_lines = old_text.splitlines()
            diff_lines = list(
                difflib.unified_diff(
                    old_lines,
                    new_lines,
                    fromfile=f"a/{plan.rel_target} (disk)",
                    tofile=f"b/{plan.rel_target} (markdown)",
                    lineterm="",
                )
            )
            if not diff_lines:
                diff_lines = ["(No changes — file content on disk is identical to markdown block.)"]
        except Exception as exc:
            diff_lines = [f"(Could not read existing file for diff: {exc})"]

    while True:
        term_size = shutil.get_terminal_size((100, 30))
        term_h = max(14, term_size.lines)
        term_w = max(50, term_size.columns)

        active_lines = diff_lines if (view_mode == "diff" and has_existing) else new_lines
        reserved = 10 + (1 if plan.block.truncated else 0)
        page_size = max(4, term_h - reserved)
        max_scroll = max(0, len(active_lines) - page_size)
        scroll_offset = max(0, min(scroll_offset, max_scroll))

        clear_screen()
        bar = "=" * min(term_w - 1, 86)
        mode_lbl = "UNIFIED DIFF" if (view_mode == "diff" and has_existing) else "PROPOSED CODE"
        prefix = f"  INSPECT [{plan.action}]: "
        suffix = f" ({mode_lbl})"
        avail_target = max(8, term_w - 1 - display_width(prefix) - display_width(suffix))
        header_line = truncate_text(
            f"{prefix}{truncate_text(plan.rel_target, avail_target)}{suffix}",
            term_w - 1,
        )
        source_info = truncate_text(
            f"  Source Marker : Line {plan.block.line_no} ({plan.block.raw_path})  |  "
            f"{len(new_lines)} line(s)  |  {plan.reason}",
            term_w - 1,
        )

        print(f"{Color.CYAN}{Color.BOLD}{bar}{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}{header_line}{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}{bar}{Color.RESET}")
        print(source_info)
        if plan.block.truncated:
            print(
                f"  {Color.RED}{truncate_text('Truncated EOF : Unclosed fence at end of markdown file', term_w - 3)}{Color.RESET}"
            )
        print()

        if not active_lines:
            print(f"  {Color.DIM}(Empty file — 0 lines){Color.RESET}")
        else:
            visible_end = min(len(active_lines), scroll_offset + page_size)
            if scroll_offset > 0:
                print(f"{Color.DIM}  ▲ ({scroll_offset} more lines above){Color.RESET}")

            num_w = max(3, len(str(len(active_lines))))
            for idx in range(scroll_offset, visible_end):
                raw_ln = active_lines[idx].expandtabs(4)
                disp = truncate_text(raw_ln, max(16, term_w - (num_w + 5)))
                if view_mode == "diff" and has_existing:
                    if raw_ln.startswith("+++") or raw_ln.startswith("---"):
                        col = Color.BOLD
                    elif raw_ln.startswith("@@"):
                        col = Color.CYAN
                    elif raw_ln.startswith("+"):
                        col = Color.GREEN
                    elif raw_ln.startswith("-"):
                        col = Color.RED
                    else:
                        col = ""
                    print(f"  {Color.DIM}{idx + 1:{num_w}d}{Color.RESET} {col}{disp}{Color.RESET}")
                else:
                    print(f"  {Color.DIM}{idx + 1:{num_w}d} |{Color.RESET} {disp}")

            remaining = len(active_lines) - visible_end
            if remaining > 0:
                print(f"{Color.DIM}  ▼ ({remaining} more lines below){Color.RESET}")

        toggle_hint = "Tab/D: toggle Diff/Code, " if has_existing else ""
        footer_txt = f"  ↑/↓/PgUp/PgDn to scroll, {toggle_hint}Enter/Esc/Q to return"
        print(f"\n{Color.DIM}{truncate_text(footer_txt, term_w - 1)}{Color.RESET}")

        key = read_key()
        if key in ("ENTER", "ESC", "QUIT"):
            return
        if has_existing and (key == "TAB" or key.lower() == "d"):
            view_mode = "code" if view_mode == "diff" else "diff"
            scroll_offset = 0
        elif key == "UP":
            scroll_offset = max(0, scroll_offset - 1)
        elif key == "DOWN":
            scroll_offset = min(max_scroll, scroll_offset + 1)
        elif key == "PGUP":
            scroll_offset = max(0, scroll_offset - page_size)
        elif key == "PGDN":
            scroll_offset = min(max_scroll, scroll_offset + page_size)
        elif key == "HOME":
            scroll_offset = 0
        elif key == "END":
            scroll_offset = max_scroll


def inspect_plan_menu(plans: List[PlannedChange]) -> None:
    """Let the user pick any planned file to view its code or diff."""
    idx = 0
    while True:
        options: List[Tuple[str, str]] = []
        for p in plans:
            lines_cnt = len(p.block.code.splitlines())
            tag = "[REPLACE]" if p.action == "REPLACE" else "[CREATE ]"
            trunc_txt = " ⚠ TRUNCATED" if p.block.truncated else ""
            options.append((f"{tag} {p.rel_target}", f"({lines_cnt} lines, {p.reason}{trunc_txt})"))

        picked = interactive_menu(
            title="Inspect Planned File (Code / Diff)",
            subtitle="Choose a file to inspect before applying changes",
            options=options,
            footer_hint="↑/↓ to choose, Enter to inspect file, Esc/Q to go back",
            initial_index=idx,
        )
        if picked is None:
            return
        idx = picked
        inspect_planned_file_screen(plans[picked])


def preview_plan_screen(
    doc_path: Path,
    project_root: Path,
    plans: List[PlannedChange],
    use_smart: bool,
    dominant_prefix: str,
    duplicates: List[Tuple[str, List[int]]],
    collisions: List[Tuple[str, List[str]]],
    keep_duplicates: str = "last",
    subroot_options: Optional[List[Tuple[str, int, int]]] = None,
    forced_subroot: Optional[str] = None,
) -> str:
    """
    Display a scrollable preview of the execution plan.
    Returns 'proceed' on Enter, 'inspect' on V, 'select_subroot' on T, or 'back' on Esc/Q.
    """
    scroll_offset = 0
    n_replace = sum(1 for p in plans if p.action == "REPLACE")
    n_create = sum(1 for p in plans if p.action == "CREATE")
    n_mismatch = sum(1 for p in plans if _hint_mismatch_note(p))
    n_truncated = sum(1 for p in plans if p.block.truncated)
    n_ambiguous = sum(1 for p in plans if p.ambiguous_matches)
    has_dup_warning = bool(duplicates or collisions)
    can_pick_subroot = bool(use_smart and (subroot_options or forced_subroot))

    line_counts = [len(p.block.code.splitlines()) for p in plans]
    index_w = max(2, len(str(len(plans))))
    lines_w = max(4, max((len(str(c)) for c in line_counts), default=4))
    max_rel_len = max((display_width(p.rel_target) for p in plans), default=16)

    dup_summary_parts: List[str] = []
    if duplicates:
        sample = ", ".join(
            f"{path} (L{'/'.join(str(ln) for ln in lns)})"
            for path, lns in duplicates[:3]
        )
        if len(duplicates) > 3:
            sample += f" +{len(duplicates) - 3} more"
        dup_summary_parts.append(
            f"{len(duplicates)} duplicate block(s) [kept {keep_duplicates}]: {sample}"
        )
    if collisions:
        sample = ", ".join(f"{tgt} <- {' & '.join(srcs)}" for tgt, srcs in collisions[:2])
        if len(collisions) > 2:
            sample += f" +{len(collisions) - 2} more"
        dup_summary_parts.append(
            f"{len(collisions)} target collision(s) [kept {keep_duplicates}]: {sample}"
        )
    dup_warning_text = "; ".join(dup_summary_parts)

    ambiguous_msg = ""
    if n_ambiguous:
        trees = ", ".join(f"{sr}/" for sr, _, _ in (subroot_options or [])[:3])
        if subroot_options and len(subroot_options) > 3:
            trees += f" +{len(subroot_options) - 3} more"
        tree_hint = f" ({trees})" if trees else ""
        ambiguous_msg = (
            f"{n_ambiguous} file(s) match multiple subtrees{tree_hint} — press T to choose target subtree"
        )

    while True:
        term_size = shutil.get_terminal_size((100, 30))
        term_h = max(16, term_size.lines)
        term_w = max(50, term_size.columns)

        reserved = (
            14
            + (1 if n_mismatch else 0)
            + (1 if has_dup_warning else 0)
            + (1 if n_truncated else 0)
            + (1 if n_ambiguous else 0)
        )
        page_size = max(4, term_h - reserved)
        max_scroll = max(0, len(plans) - page_size)
        scroll_offset = max(0, min(scroll_offset, max_scroll))

        clear_screen()
        bar = "=" * min(term_w - 1, 86)
        print(f"{Color.CYAN}{Color.BOLD}{bar}{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}  PREVIEW EXECUTION PLAN{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}{bar}{Color.RESET}")
        print(f"  Markdown File : {Color.BOLD}{truncate_text(doc_path.name, term_w - 20)}{Color.RESET}")
        print(f"  Project Root  : {Color.BOLD}{truncate_text(str(project_root), term_w - 20)}{Color.RESET}")

        mode_label = "Smart Tree Match" if use_smart else "Strict Relative Paths"
        if use_smart and forced_subroot:
            mode_label += f" (selected subtree: {forced_subroot}/)"
        elif use_smart and dominant_prefix:
            mode_label += f" (detected package root: {dominant_prefix}/)"
        print(f"  Path Mapping  : {Color.YELLOW}{truncate_text(mode_label, term_w - 20)}{Color.RESET}")
        print(
            f"  Summary       : {Color.YELLOW}{n_replace} replace{Color.RESET}, "
            f"{Color.GREEN}{n_create} new file(s){Color.RESET}, "
            f"{len(plans)} total"
        )
        if n_mismatch:
            note_msg = f"{n_mismatch} file(s) differ from markdown NEW/UPDATED hint (verify Project Root)"
            print(f"  {Color.YELLOW}Note          : {truncate_text(note_msg, term_w - 20)}{Color.RESET}")
        if n_ambiguous:
            print(f"  {Color.YELLOW}Ambiguous     : {truncate_text(ambiguous_msg, term_w - 20)}{Color.RESET}")
        if has_dup_warning:
            print(f"  {Color.YELLOW}Warning       : {truncate_text(dup_warning_text, term_w - 20)}{Color.RESET}")
        if n_truncated:
            trunc_msg = "Code block had an unclosed fence at EOF (possible truncated markdown)"
            print(f"  {Color.RED}Truncated EOF : {truncate_text(trunc_msg, term_w - 20)}{Color.RESET}")
        print()

        visible_end = min(len(plans), scroll_offset + page_size)
        if scroll_offset > 0:
            print(f"{Color.DIM}  ▲ ({scroll_offset} more above){Color.RESET}")

        target_col_w = min(max(36, max_rel_len), max(16, term_w - (34 + index_w + lines_w)))
        for idx in range(scroll_offset, visible_end):
            p = plans[idx]
            lines_cnt = line_counts[idx]
            unit_lbl = "line " if lines_cnt == 1 else "lines"
            if p.action == "REPLACE":
                badge = f"{Color.YELLOW}[REPLACE]{Color.RESET}"
            else:
                badge = f"{Color.GREEN}[CREATE ]{Color.RESET}"

            rel_disp = pad_right(truncate_text(p.rel_target, target_col_w), target_col_w)
            extras: List[str] = []
            if strip_dot_slash(p.block.raw_path) != p.rel_target:
                extras.append(f"from {p.block.raw_path}")
            if lines_cnt == 0:
                extras.append("empty")
            if p.ambiguous_matches:
                extras.append(f"⚠ {p.reason}")
            mismatch = _hint_mismatch_note(p)
            if mismatch:
                extras.append(f"⚠ {mismatch}")
            if p.block.truncated:
                extras.append("⚠ unclosed fence at EOF")

            extra_txt = ""
            if extras:
                raw_extra = " (" + "; ".join(extras) + ")"
                avail = term_w - (23 + index_w + lines_w + target_col_w)
                if avail > 8:
                    hl = (
                        Color.RED
                        if p.block.truncated
                        else (Color.YELLOW if (mismatch or p.ambiguous_matches) else Color.DIM)
                    )
                    extra_txt = f" {hl}{truncate_text(raw_extra, avail)}{Color.RESET}"

            print(
                f"  {idx + 1:{index_w}d}. {badge} {rel_disp} "
                f"{Color.DIM}{lines_cnt:{lines_w}d} {unit_lbl}{Color.RESET}{extra_txt}"
            )

        remaining = len(plans) - visible_end
        if remaining > 0:
            print(f"{Color.DIM}  ▼ ({remaining} more below){Color.RESET}")

        scroll_hint = "↑/↓/PgUp/PgDn scroll, " if len(plans) > page_size else ""
        subroot_hint = "T: target subtree, " if can_pick_subroot else ""
        footer_txt = f"  {scroll_hint}{subroot_hint}V: inspect file/diff, Enter: proceed, Esc/Q: back"
        print(f"\n{Color.DIM}{truncate_text(footer_txt, term_w - 1)}{Color.RESET}")

        key = read_key()
        if key == "ENTER":
            return "proceed"
        if key in ("ESC", "QUIT"):
            return "back"
        if key.lower() == "v":
            return "inspect"
        if can_pick_subroot and key.lower() == "t":
            return "select_subroot"
        if key == "UP":
            scroll_offset = max(0, scroll_offset - 1)
        elif key == "DOWN":
            scroll_offset = min(max_scroll, scroll_offset + 1)
        elif key == "PGUP":
            scroll_offset = max(0, scroll_offset - page_size)
        elif key == "PGDN":
            scroll_offset = min(max_scroll, scroll_offset + page_size)
        elif key == "HOME":
            scroll_offset = 0
        elif key == "END":
            scroll_offset = max_scroll


def wait_for_enter_or_cancel() -> bool:
    """Wait for Enter (True) or Esc/Q (False), ignoring arrow keys."""
    while True:
        k = read_key()
        if k == "ENTER":
            return True
        if k in ("ESC", "QUIT"):
            return False


def main() -> None:
    cwd = Path.cwd()
    cli_root = Path(sys.argv[1]).expanduser().resolve() if len(sys.argv) > 1 else None

    try:
        while True:
            picked = choose_markdown_file(cwd)
            if picked is None:
                print(f"\n{Color.DIM}Exited.{Color.RESET}")
                return
            doc_path, raw_blocks = picked

            if not raw_blocks:
                clear_screen()
                print(f"{Color.RED}No file code blocks were detected in {doc_path.name}.{Color.RESET}")
                print(f"{Color.DIM}Press Enter to choose another file, or Esc/Q to quit.{Color.RESET}")
                if not wait_for_enter_or_cancel():
                    return
                continue

            project_root = choose_project_root(cwd, cli_root)
            cli_root = None
            if project_root is None:
                continue

            use_smart = True
            keep_duplicates = "last"
            forced_subroot: Optional[str] = None
            while True:
                blocks, duplicates = dedupe_blocks(raw_blocks, keep=keep_duplicates)
                plans, dominant_prefix, collisions, subroot_options = resolve_changes(
                    blocks,
                    project_root,
                    use_smart_mapping=use_smart,
                    keep_duplicates=keep_duplicates,
                    forced_subroot=forced_subroot,
                )
                if use_smart and forced_subroot is None and subroot_options:
                    picked_sub = choose_subroot_menu(
                        project_root,
                        subroot_options,
                        len(blocks),
                        current_subroot=forced_subroot,
                    )
                    if picked_sub is None:
                        new_root = choose_project_root(cwd, None)
                        if new_root is None:
                            break
                        project_root = new_root
                        forced_subroot = None
                        continue
                    forced_subroot = picked_sub
                    continue

                preview_action = preview_plan_screen(
                    doc_path,
                    project_root,
                    plans,
                    use_smart,
                    dominant_prefix,
                    duplicates,
                    collisions,
                    keep_duplicates=keep_duplicates,
                    subroot_options=subroot_options,
                    forced_subroot=forced_subroot,
                )
                if preview_action == "back":
                    break
                if preview_action == "inspect":
                    inspect_plan_menu(plans)
                    continue
                if preview_action == "select_subroot":
                    picked_sub = choose_subroot_menu(
                        project_root,
                        subroot_options,
                        len(blocks),
                        current_subroot=forced_subroot,
                    )
                    if picked_sub is not None:
                        forced_subroot = picked_sub
                    continue

                has_dups_or_collisions = bool(duplicates or collisions)
                has_truncated = any(p.block.truncated for p in plans)
                has_ambiguous = any(p.ambiguous_matches for p in plans)
                subtitle_parts = [
                    f"Root: {project_root}",
                    f"{sum(1 for p in plans if p.action == 'REPLACE')} replace, "
                    f"{sum(1 for p in plans if p.action == 'CREATE')} create",
                ]
                if forced_subroot:
                    subtitle_parts.append(f"Subtree: {forced_subroot}/")
                if has_ambiguous:
                    subtitle_parts.append("⚠ ambiguous tree matches")
                if has_truncated:
                    subtitle_parts.append("⚠ contains truncated EOF block")

                menu_items: List[Tuple[str, str, str]] = [
                    (
                        "apply_backup",
                        "Apply changes (with automatic backup)",
                        "Saves overwritten files to .apply_backups/",
                    ),
                    (
                        "apply_direct",
                        "Apply changes (overwrite directly, no backup)",
                        "Writes files immediately",
                    ),
                    (
                        "inspect_files",
                        "Inspect a planned file (code / unified diff)",
                        "Preview exact content or diff before writing",
                    ),
                    (
                        "toggle_smart",
                        f"Toggle path mode (currently: {'Smart Match' if use_smart else 'Strict Root'})",
                        "Switch between matching existing tree vs exact markdown paths",
                    ),
                ]
                if use_smart and (subroot_options or forced_subroot):
                    cur_sub_lbl = f"{forced_subroot}/" if forced_subroot else "root / auto"
                    menu_items.append(
                        (
                            "select_subroot",
                            f"Select target subtree (currently: {cur_sub_lbl})",
                            "Disambiguate duplicate project trees under the selected root",
                        )
                    )
                if has_dups_or_collisions:
                    menu_items.append(
                        (
                            "toggle_dups",
                            f"Duplicate/collision strategy (currently: Keep {keep_duplicates.title()})",
                            "Switch between keeping the last vs first occurrence",
                        )
                    )
                menu_items.extend(
                    [
                        ("view_plan", "View full file plan again", "Inspect target paths"),
                        ("change_root", "Change project root directory", "Pick or create a different folder"),
                        ("back_files", "Back to file selection", "Choose another .md / .txt file"),
                    ]
                )

                action_idx = interactive_menu(
                    title=f"Confirm Changes for {doc_path.name}",
                    subtitle="  |  ".join(subtitle_parts),
                    options=[(lbl, desc) for _, lbl, desc in menu_items],
                )

                if action_idx is None:
                    break
                chosen_action = menu_items[action_idx][0]

                if chosen_action == "back_files":
                    break
                elif chosen_action == "view_plan":
                    continue
                elif chosen_action == "inspect_files":
                    inspect_plan_menu(plans)
                    continue
                elif chosen_action == "toggle_smart":
                    use_smart = not use_smart
                    forced_subroot = None
                    continue
                elif chosen_action == "select_subroot":
                    picked_sub = choose_subroot_menu(
                        project_root,
                        subroot_options,
                        len(blocks),
                        current_subroot=forced_subroot,
                    )
                    if picked_sub is not None:
                        forced_subroot = picked_sub
                    continue
                elif chosen_action == "toggle_dups":
                    keep_duplicates = "first" if keep_duplicates == "last" else "last"
                    continue
                elif chosen_action == "change_root":
                    new_root = choose_project_root(cwd, None)
                    if new_root is not None:
                        project_root = new_root
                        forced_subroot = None
                    continue
                elif chosen_action in ("apply_backup", "apply_direct"):
                    create_backup = chosen_action == "apply_backup"
                    replaced, created, backup_dir, errors = apply_changes(
                        plans, project_root, create_backup=create_backup
                    )
                    clear_screen()
                    print(f"{Color.GREEN}{Color.BOLD}Done!{Color.RESET}\n")
                    print(f"  Files replaced : {Color.YELLOW}{replaced}{Color.RESET}")
                    print(f"  Files created  : {Color.GREEN}{created}{Color.RESET}")
                    if backup_dir is not None:
                        print(f"  Backup folder  : {Color.CYAN}{backup_dir}{Color.RESET}")
                    if errors:
                        print(f"\n{Color.RED}Errors ({len(errors)}):{Color.RESET}")
                        for err in errors:
                            print(f"  - {err}")
                    else:
                        print(f"\n{Color.GREEN}All {replaced + created} file(s) written cleanly.{Color.RESET}")
                    print(f"\n{Color.DIM}Press Enter or Esc/Q to exit.{Color.RESET}")
                    wait_for_enter_or_cancel()
                    return
    except KeyboardInterrupt:
        print(f"\n{Color.DIM}Cancelled.{Color.RESET}")
    except RuntimeError as exc:
        print(f"\n{Color.RED}{exc}{Color.RESET}")


if __name__ == "__main__":
    main()
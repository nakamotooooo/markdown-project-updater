#!/usr/bin/env python3
"""
PatchDeck — Dark-Theme Tkinter GUI for Markdown-to-Project Updates
Supports Python, JavaScript/TypeScript (Next.js/SvelteKit/Astro/Vue/monorepos),
LaTeX/BibTeX, Rust, Go, C/C++, C#/.NET, Java/Kotlin, Ruby, PHP, Swift, Dart,
SQL, HTML/CSS, IaC, and more.

Optional for full cross-platform drag-hover dotted drop zone:
    pip install tkinterdnd2
(On Windows, native WM_DROPFILES drop also works with stdlib only.)
"""

from __future__ import annotations

import argparse
import ast
import configparser
import difflib
import json
import math
import os
import queue
import re
import shutil
import sys
import tempfile
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tkinter import ttk
from typing import Callable, Dict, List, Optional, Set, Tuple

try:
    import tomllib  # Python 3.11+
except ImportError:
    tomllib = None  # type: ignore[assignment]

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD  # type: ignore[import-not-found]
    HAS_TKDND = True
except Exception:
    DND_FILES = None
    TkinterDnD = None
    HAS_TKDND = False


# ---------------------------------------------------------------------------
# Theme Palette (Obsidian Dark + Cool Cyan + VS Code Git Diff)
# ---------------------------------------------------------------------------

class Theme:
    BG_DEEP = "#0b0e14"
    BG_SIDEBAR = "#111620"
    BG_CARD = "#161d2b"
    BG_ELEVATED = "#1b2333"
    BG_HOVER = "#1a2335"
    BG_BTN_HOVER = "#232e42"
    BG_SELECTED = "#1d2f4a"
    BG_EDITOR = "#0e131b"
    BG_GUTTER = "#111620"
    BG_INPUT = "#0f141e"

    BORDER = "#242e42"
    BORDER_BRIGHT = "#364561"

    ACCENT = "#38bdf8"
    ACCENT_HOVER = "#7dd3fc"
    ACCENT_DARK = "#0c4a6e"
    ACCENT_BTN = "#0284c7"
    ACCENT_BTN_HOVER = "#0ea5e9"

    GREEN_BTN = "#15803d"
    GREEN_BTN_HOVER = "#16a34a"
    TEAL = "#2dd4bf"

    CLEAR_HOVER_BG = "#321a20"
    CLEAR_HOVER_BORDER = "#b91c1c"
    CLEAR_FG = "#fca5a5"

    TEXT = "#e6edf3"
    TEXT_SEC = "#94a3b8"
    TEXT_MUTED = "#64748b"

    # VS Code Git Diff Colors
    DIFF_ADD_BG = "#12291f"
    DIFF_ADD_WORD = "#1f5a3a"
    DIFF_ADD_FG = "#3fb950"
    DIFF_ADD_GUTTER = "#10241b"

    DIFF_DEL_BG = "#2e1519"
    DIFF_DEL_WORD = "#69242e"
    DIFF_DEL_FG = "#f85149"
    DIFF_DEL_GUTTER = "#261216"

    DIFF_PHANTOM_BG = "#131822"
    DIFF_FOLD_BG = "#161e2e"
    DIFF_FOLD_FG = "#7c8ea6"

    SEL_BG = "#264f78"
    SEL_FG = "#ffffff"

    BADGE_MOD = "#f59e0b"
    BADGE_NEW = "#4ade80"
    BADGE_SAME = "#64748b"
    BADGE_APPLIED = "#2dd4bf"
    FOLDER_COLOR = "#60a5fa"

    WARN_BG = "#2a1f0f"
    WARN_FG = "#fbbf24"
    WARN_BORDER = "#b45309"

    ERR_BG = "#2d1418"
    ERR_FG = "#f87171"
    ERR_BORDER = "#b91c1c"

    OK_BG = "#0f271e"
    OK_FG = "#4ade80"
    OK_BORDER = "#15803d"

    SYN_KW = "#c792ea"
    SYN_STR = "#a5d6a7"
    SYN_COM = "#5f718c"
    SYN_NUM = "#f78c6c"
    SYN_FN = "#7dd3fc"
    SYN_TYPE = "#ffcb6b"
    SYN_ATTR = "#82aaff"


# ---------------------------------------------------------------------------
# Ecosystem / Filesystem / Parser Constants
# ---------------------------------------------------------------------------

IGNORED_DIRS = {
    ".git", ".hg", ".svn",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tox", ".nox", ".hypothesis", ".ipynb_checkpoints", ".eggs", ".uv_cache",
    "venv", ".venv", "node_modules",
    ".next", ".nuxt", ".svelte-kit", ".astro", ".turbo", ".parcel-cache",
    ".pnpm-store", ".yarn", ".angular", ".vite", ".vercel", ".netlify",
    ".gradle", ".idea", ".dart_tool", ".terraform",
    "build", "dist", "__MACOSX", ".apply_backups",
}

_JVM_RUST_MARKERS = (
    "Cargo.toml", "pom.xml", "build.sbt", "build.gradle", "build.gradle.kts",
)

KNOWN_EXTENSIONLESS = {
    "makefile", "gnumakefile", "dockerfile", "containerfile", "procfile",
    "caddyfile", "jenkinsfile", "vagrantfile", "gemfile", "rakefile",
    "brewfile", "podfile", "fastfile", "justfile", "taskfile", "earthfile",
    "snakefile", "sconstruct", "sconscript", "conanfile", "cmakelists",
    "berksfile", "capfile", "guardfile", "thorfile", "pupfile", "pipfile",
    "tiltfile", "latexmkrc", "codeowners", "build", "workspace",
    "license", "licence", "readme", "changelog", "changes", "authors",
    "contributors", "maintainers", "acknowledgments", "citation", "copying",
    "install", "news", "patents", "security", "notice", "todo", "faq", "manifest",
}

_COMMENT_EXTLESS_ALLOWED = {
    "makefile", "gnumakefile", "dockerfile", "containerfile", "procfile",
    "caddyfile", "jenkinsfile", "vagrantfile", "gemfile", "rakefile",
    "brewfile", "podfile", "fastfile", "justfile", "taskfile", "earthfile",
    "snakefile", "sconstruct", "sconscript", "conanfile", "cmakelists",
    "berksfile", "capfile", "guardfile", "thorfile", "pupfile", "pipfile",
    "tiltfile", "latexmkrc", "codeowners",
}

KNOWN_DOTFILES_CI = {
    ".ds_store", ".xresources", ".xdefaults", ".xauthority", ".rprofile",
    ".renviron", ".rbuildignore", ".brewfile", ".ctags", ".latexmkrc",
    ".chktexrc", ".indentconfig.yaml", ".gitignore", ".gitattributes",
    ".gitmodules", ".editorconfig", ".dockerignore", ".env", ".npmrc",
    ".nvmrc", ".yarnrc", ".browserslistrc", ".babelrc", ".eslintrc",
    ".prettierrc", ".stylelintrc", ".swcrc", ".pylintrc", ".flake8",
    ".coveragerc", ".htaccess", ".htpasswd", ".clang-format", ".clang-tidy",
    ".rubocop.yml", ".golangci.yml",
}

KNOWN_FILE_EXTS = {
    ".py", ".pyw", ".pyi", ".pyx", ".pxd", ".pxi", ".pyt", ".mojo", ".hy", ".sage", ".ipynb", ".mplstyle", ".rpy",
    ".js", ".jsx", ".mjs", ".cjs", ".es6", ".ts", ".tsx", ".mts", ".cts", ".coffee", ".litcoffee",
    ".html", ".htm", ".xhtml", ".css", ".scss", ".sass", ".less", ".styl", ".stylus", ".postcss", ".pcss", ".webmanifest",
    ".vue", ".svelte", ".astro", ".mdx", ".marko", ".eta", ".edge", ".latte",
    ".jinja", ".jinja2", ".j2", ".njk", ".nunjucks", ".hbs", ".handlebars", ".mustache",
    ".ejs", ".pug", ".jade", ".haml", ".slim", ".liquid", ".twig", ".tpl", ".tmpl", ".eex", ".heex", ".leex",
    ".json", ".jsonc", ".json5", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf", ".cnf", ".config", ".env",
    ".properties", ".in", ".ac", ".am", ".m4", ".csv", ".tsv", ".psv", ".ndjson", ".jsonl",
    ".xml", ".xslt", ".xsl", ".xsd", ".dtd", ".rng", ".wsdl", ".svg", ".mathml", ".rss", ".atom", ".ics", ".vcf",
    ".md", ".markdown", ".mkd", ".txt", ".rst", ".adoc", ".asciidoc", ".org", ".wiki",
    ".tex", ".ltx", ".bib", ".bst", ".bbx", ".cbx", ".dbx", ".lbx", ".cls", ".sty", ".dtx", ".ins",
    ".clo", ".fd", ".ldf", ".lco", ".mkiv", ".mkxl", ".tikz", ".pgf", ".texi", ".txi", ".texinfo",
    ".xmpdata", ".rnw", ".snw", ".qmd", ".rmd", ".typ", ".asy", ".mp", ".gp", ".gnuplot",
    ".ris", ".enw", ".csl", ".ist", ".man", ".me", ".ms",
    ".sql", ".psql", ".plsql", ".tsql", ".mysql", ".cql", ".cypher",
    ".graphql", ".gql", ".graphqls", ".proto", ".prisma", ".avsc", ".thrift", ".capnp", ".fbs",
    ".smithy", ".tsp", ".openapi", ".asyncapi", ".raml", ".rest", ".http",
    ".sh", ".bash", ".zsh", ".fish", ".csh", ".tcsh", ".ksh", ".ash", ".dash",
    ".bat", ".cmd", ".ps1", ".psm1", ".psd1", ".awk", ".sed", ".jq", ".yq", ".vbs", ".tcl", ".tk",
    ".c", ".h", ".i", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx", ".tpp", ".ipp", ".inl",
    ".ixx", ".cppm", ".cu", ".cuh", ".cl", ".modulemap", ".pch",
    ".swift", ".m", ".mm", ".plist", ".xcconfig", ".entitlements", ".pbxproj", ".podspec", ".storyboard", ".xib", ".xcstrings",
    ".cs", ".csx", ".fs", ".fsx", ".fsi", ".vb", ".razor", ".cshtml", ".vbhtml",
    ".csproj", ".vbproj", ".fsproj", ".sln", ".slnx", ".props", ".targets", ".nuspec", ".resx", ".xaml", ".axaml", ".appxmanifest", ".pubxml",
    ".java", ".kt", ".kts", ".scala", ".sc", ".sbt", ".groovy", ".gvy", ".gradle",
    ".clj", ".cljs", ".cljc", ".edn", ".fxml", ".jflex", ".jj",
    ".go", ".mod", ".sum", ".work", ".gowork", ".rs",
    ".zig", ".zon", ".nim", ".nims", ".nimble", ".cr", ".ecr", ".jl",
    ".v", ".sv", ".svh", ".vh", ".vhd", ".vhdl", ".xdc", ".sdc",
    ".asm", ".s", ".nasm", ".inc", ".ld", ".lds", ".wasm", ".wat",
    ".rb", ".erb", ".rake", ".ru", ".gemspec", ".builder", ".jbuilder", ".rbi", ".rbs", ".thor",
    ".php", ".phtml", ".php3", ".php4", ".php5", ".phps",
    ".r", ".stan", ".bug", ".jags", ".sas", ".sps", ".do", ".ado",
    ".lua", ".luau", ".teal", ".fnl", ".rockspec", ".pl", ".pm", ".pod", ".t", ".psgi", ".raku", ".rakumod", ".p6",
    ".dart", ".arb", ".ex", ".exs", ".erl", ".hrl", ".app",
    ".hs", ".lhs", ".cabal", ".ml", ".mli", ".opam", ".dune",
    ".re", ".rei", ".res", ".resi", ".elm", ".purs", ".gleam", ".roc",
    ".gd", ".tscn", ".tres", ".gdshader", ".unity", ".meta",
    ".glsl", ".hlsl", ".wgsl", ".metal", ".frag", ".vert", ".geom", ".tesc", ".tese", ".comp", ".cg", ".fx", ".shader", ".usf", ".ush",
    ".tf", ".tfvars", ".tofu", ".hcl", ".nomad", ".pkr", ".nix", ".bzl", ".bazel", ".star",
    ".cmake", ".meson", ".ninja", ".just", ".cue", ".dhall", ".jsonnet", ".libsonnet", ".rego", ".cedar", ".sol", ".move", ".cairo",
    ".service", ".socket", ".timer", ".target", ".mount", ".unit", ".desktop", ".reg", ".inf",
    ".pro", ".pri", ".qrc", ".rc", ".def", ".map", ".d", ".spec", ".ebuild", ".pkgbuild",
    ".iss", ".nsi", ".nsh", ".wxs", ".wxi", ".policy", ".rules", ".nginx", ".apache", ".vcl", ".zone",
    ".lock", ".log", ".out", ".err", ".diff", ".patch", ".ui", ".qss", ".sha256", ".asc", ".sig",
    ".vimrc", ".el", ".lisp", ".scm", ".rkt",
}

_COMPOUND_SUFFIX_EXTS = {
    "example", "sample", "template", "tmpl", "dist", "bak", "old", "new",
    "default", "local", "dev", "prod", "staging", "test", "override",
}

TEXT_DOC_EXTS = {".md", ".markdown", ".txt"}

SHELL_FENCE_LANGS = {
    "bash", "sh", "zsh", "fish", "shell", "shellscript", "console", "terminal",
    "ksh", "ash", "dash", "csh", "tcsh",
    "powershell", "ps1", "pwsh", "posh", "bat", "cmd", "dos", "dosbatch", "batch",
}
_STRICT_SHELL_LANGS = SHELL_FENCE_LANGS
SHELL_COMPAT_EXTS = {
    ".sh", ".bash", ".zsh", ".fish", ".ksh", ".ash", ".dash", ".csh", ".tcsh",
    ".bat", ".cmd", ".ps1", ".psm1", ".psd1", ".env", ".md", ".markdown", ".txt", "",
}
_SHELL_COMPAT_EXTLESS = {
    "makefile", "gnumakefile", "dockerfile", "containerfile",
    "procfile", "justfile", "taskfile", "earthfile",
}
OUTPUT_FENCE_LANGS = {
    "output", "stdout", "stderr", "tty", "tree", "ascii", "trace", "traceback",
    "stacktrace", "result", "results", "errors", "directory", "structure",
    "filestructure", "project-structure", "plaintext-tree",
}
OUTPUT_COMPAT_EXTS = {".txt", ".log", ".md", ".markdown", ".out", ".err"}
DIFF_FENCE_LANGS = {"diff", "patch", "udiff", "gitdiff"}
DIFF_COMPAT_EXTS = {".diff", ".patch", ".md", ".markdown", ".txt"}

_LANG_ALIASES = {
    "py": "python", "py3": "python", "python3": "python", "pyw": "python", "pyi": "python", "pyx": "python",
    "js": "javascript", "mjs": "javascript", "cjs": "javascript", "node": "javascript",
    "ts": "typescript", "mts": "typescript", "cts": "typescript",
    "tex": "latex", "ltx": "latex", "latex2e": "latex", "pdflatex": "latex", "xelatex": "latex", "lualatex": "latex",
    "bib": "bibtex", "biblatex": "bibtex",
    "c++": "cpp", "cc": "cpp", "cxx": "cpp", "hpp": "cpp", "objc": "cpp", "obj-c": "cpp",
    "cs": "csharp", "c#": "csharp", "fs": "fsharp", "f#": "fsharp",
    "rs": "rust", "golang": "go", "rb": "ruby", "kt": "kotlin", "kts": "kotlin",
    "yml": "yaml", "md": "markdown", "htm": "html", "xhtml": "html", "svg": "xml",
    "psql": "sql", "postgres": "sql", "postgresql": "sql", "mysql": "sql", "plsql": "sql", "tsql": "sql",
    "dosbatch": "bat", "batch": "bat", "dos": "bat", "pwsh": "powershell", "ps1": "powershell", "posh": "powershell",
    "shellscript": "bash", "sh": "sh", "makefile": "makefile", "make": "makefile", "mk": "makefile",
    "docker": "dockerfile", "tf": "terraform", "hcl": "terraform", "styl": "stylus",
    "plaintext": "text", "txt": "text", "none": "text", "sveltekit": "svelte",
}

_COMMENT_PATH_COMPAT_EXTS: Dict[str, Set[str]] = {
    "python": {".py", ".pyw", ".pyi", ".pyx", ".pxd", ".pxi", ".sage", ".mojo", ".hy", ".rpy"},
    "javascript": {".js", ".jsx", ".mjs", ".cjs", ".es6", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte", ".astro"},
    "jsx": {".jsx", ".js", ".tsx", ".ts", ".mjs", ".cjs"},
    "typescript": {".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro"},
    "tsx": {".tsx", ".ts", ".jsx", ".js"},
    "latex": {".tex", ".ltx", ".sty", ".cls", ".dtx", ".ins", ".clo", ".fd", ".ldf", ".lco", ".bib", ".bst", ".bbx", ".cbx", ".dbx", ".lbx", ".rnw", ".snw", ".tikz", ".pgf", ".texi"},
    "bibtex": {".bib", ".bst", ".bbx", ".cbx", ".dbx", ".lbx"},
    "css": {".css", ".scss", ".sass", ".less", ".styl", ".stylus", ".pcss", ".postcss", ".qss"},
    "scss": {".scss", ".css", ".sass", ".less", ".pcss", ".postcss"},
    "sass": {".sass", ".scss", ".css"},
    "less": {".less", ".css", ".scss"},
    "html": {".html", ".htm", ".xhtml", ".svg", ".xml", ".vue", ".svelte", ".astro", ".php", ".erb", ".ejs", ".hbs", ".handlebars", ".njk", ".twig", ".liquid", ".jinja", ".jinja2", ".j2", ".cshtml", ".razor", ".marko"},
    "xml": {".xml", ".xsd", ".xsl", ".xslt", ".svg", ".dtd", ".plist", ".csproj", ".vbproj", ".fsproj", ".props", ".targets", ".nuspec", ".resx", ".xaml", ".axaml", ".fxml", ".ui", ".qrc"},
    "vue": {".vue"}, "svelte": {".svelte"}, "astro": {".astro"},
    "sql": {".sql", ".psql", ".plsql", ".tsql", ".mysql", ".cql", ".cypher"},
    "rust": {".rs"}, "go": {".go", ".mod", ".work"},
    "c": {".c", ".h", ".i", ".inc", ".cl"},
    "cpp": {".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx", ".tpp", ".ipp", ".inl", ".ixx", ".cppm", ".cu", ".cuh", ".m", ".mm"},
    "csharp": {".cs", ".csx", ".razor"},
    "java": {".java", ".gradle", ".groovy"},
    "kotlin": {".kt", ".kts"},
    "scala": {".scala", ".sc", ".sbt"},
    "ruby": {".rb", ".rake", ".ru", ".gemspec", ".erb", ".rbi", ".rbs", ".thor", ".builder", ".jbuilder"},
    "php": {".php", ".phtml", ".php3", ".php4", ".php5", ".phps", ".inc"},
    "swift": {".swift"}, "dart": {".dart"}, "lua": {".lua", ".luau", ".rockspec"},
    "r": {".r", ".rmd", ".rnw", ".qmd"}, "julia": {".jl"},
    "elixir": {".ex", ".exs", ".eex", ".heex", ".leex"}, "erlang": {".erl", ".hrl"},
    "haskell": {".hs", ".lhs", ".cabal"}, "zig": {".zig", ".zon"}, "nim": {".nim", ".nims", ".nimble"},
    "solidity": {".sol"}, "yaml": {".yaml", ".yml"}, "toml": {".toml"},
    "ini": {".ini", ".cfg", ".conf", ".cnf", ".env", ".properties", ".editorconfig"},
    "json": {".json", ".jsonc", ".json5", ".ipynb", ".webmanifest", ".avsc"},
    "jsonc": {".jsonc", ".json", ".json5"}, "json5": {".json5", ".jsonc", ".json"},
    "graphql": {".graphql", ".gql", ".graphqls"}, "proto": {".proto"}, "prisma": {".prisma"},
    "terraform": {".tf", ".tfvars", ".tofu", ".hcl"}, "nix": {".nix"},
    "cmake": {".cmake", ".txt"}, "makefile": {".mk", ".make"},
    "markdown": {".md", ".markdown", ".mdx", ".rmd", ".qmd"},
    "bash": {".sh", ".bash", ".zsh", ".ksh", ".ash", ".dash"},
    "sh": {".sh", ".bash", ".ash", ".dash", ".ksh"}, "zsh": {".zsh", ".sh"}, "fish": {".fish"},
    "powershell": {".ps1", ".psm1", ".psd1"}, "bat": {".bat", ".cmd"}, "cmd": {".cmd", ".bat"},
    "vim": {".vim", ".vimrc"}, "lisp": {".lisp", ".cl", ".el", ".scm", ".rkt", ".clj", ".cljs", ".cljc", ".edn"},
    "clojure": {".clj", ".cljs", ".cljc", ".edn"}, "perl": {".pl", ".pm", ".t", ".psgi"},
}

_COMMENT_PATH_COMPAT_EXTLESS: Dict[str, Set[str]] = {
    "python": {"snakefile", "sconstruct", "sconscript"},
    "latex": {"latexmkrc"},
    "ruby": {"gemfile", "rakefile", "podfile", "fastfile", "vagrantfile", "brewfile", "berksfile", "capfile", "guardfile", "thorfile"},
    "dockerfile": {"dockerfile", "containerfile"},
    "makefile": {"makefile", "gnumakefile", "justfile"},
    "cmake": {"cmakelists"},
    "json": {".eslintrc", ".prettierrc", ".babelrc", ".swcrc"},
    "yaml": {".eslintrc", ".prettierrc"},
}

_ROOT_CONFIG_EXACT_CI = {
    "pyproject.toml", "requirements.txt", "requirements-dev.txt", "requirements-test.txt",
    "requirements.in", "setup.py", "setup.cfg", "pipfile", "pipfile.lock", "poetry.lock",
    "uv.lock", "manifest.in", "tox.ini", "noxfile.py", "pytest.ini", "conftest.py",
    "package.json", "package-lock.json", "pnpm-lock.yaml", "pnpm-workspace.yaml",
    "yarn.lock", "bun.lock", "bun.lockb", ".npmrc", ".nvmrc", ".node-version",
    ".yarnrc", ".yarnrc.yml", "tsconfig.json", "jsconfig.json", "turbo.json", "nx.json",
    "angular.json", "biome.json", "deno.json", "deno.jsonc", "lerna.json",
    "cargo.toml", "cargo.lock", "rust-toolchain.toml", "go.mod", "go.sum", "go.work",
    "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts",
    "build.sbt", "cmakelists.txt", "meson.build", "makefile", "gnumakefile",
    "justfile", "taskfile", "taskfile.yml", "dockerfile", "containerfile",
    "compose.yml", "compose.yaml", "procfile", "jenkinsfile", "vagrantfile",
    "gemfile", "gemfile.lock", "rakefile", "composer.json", "composer.lock",
    "pubspec.yaml", "pubspec.lock", "mix.exs", "mix.lock", "build.zig", "build.zig.zon",
    "package.swift", "podfile", "flake.nix", "flake.lock",
    "latexmkrc", ".latexmkrc", ".chktexrc",
    ".gitignore", ".gitattributes", ".gitmodules", ".editorconfig", ".dockerignore",
    ".eslintignore", ".prettierignore", ".stylelintignore", ".browserslistrc",
    ".env", ".env.example", ".env.sample", ".env.template", ".env.local",
    ".env.development", ".env.production", ".python-version", ".ruby-version",
    ".tool-versions", ".flake8", ".pylintrc", ".coveragerc", ".pre-commit-config.yaml",
    ".clang-format", ".clang-tidy", "readme", "readme.md", "readme.rst", "readme.txt",
    "license", "licence", "license.md", "license.txt", "changelog", "changelog.md",
    "contributing.md", "codeowners", "security.md",
}

_ROOT_CONFIG_PREFIXES_CI = (
    "vite.config.", "vitest.config.", "next.config.", "nuxt.config.",
    "svelte.config.", "astro.config.", "tailwind.config.", "postcss.config.",
    "eslint.config.", "prettier.config.", "jest.config.", "webpack.config.",
    "rollup.config.", "playwright.config.", "cypress.config.", "tsup.config.",
    "esbuild.config.", "babel.config.", "docker-compose.", "dockerfile.",
    "tsconfig.", "requirements-", ".eslintrc", ".prettierrc", ".babelrc",
    ".stylelintrc", ".swcrc", ".mocharc", ".postcssrc", ".gitlab-ci", ".env.",
)

_ROOT_ONLY_TOP_DIRS = {
    ".github", ".gitlab", ".vscode", ".devcontainer", ".circleci", ".husky", ".buildkite",
    "tests", "test", "__tests__", "spec", "specs", "e2e", "docs", "doc",
    "scripts", "script", "bin", "public", "static", "assets", "figures", "images", "img",
    "bib", "bibliography", "appendices", "appendix", "migrations", "deploy", "infra",
    "terraform", "k8s", "helm", "docker", "nginx", "examples", "benchmarks", "tools",
    "cmd", "internal", "pkg", "apps", "packages", "chapters", "sections",
}

_LATEX_SECTION_SUBROOTS = {
    "chapters", "chapter", "sections", "section", "appendices", "appendix", "figures", "tables",
}
_LATEX_ROOT_DOC_NAMES = {
    "main.tex", "paper.tex", "thesis.tex", "dissertation.tex", "report.tex",
    "article.tex", "book.tex", "preamble.tex", "references.bib", "refs.bib", "bibliography.bib",
}

_SOURCE_EXTS_COUNT = {
    ".py", ".pyw", ".pyi", ".pyx", ".ipynb", ".mojo",
    ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts", ".vue", ".svelte", ".astro",
    ".html", ".htm", ".css", ".scss", ".sass", ".less",
    ".tex", ".ltx", ".bib", ".cls", ".sty", ".dtx", ".qmd", ".rmd", ".typ",
    ".rs", ".go", ".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx", ".cu", ".cuh",
    ".cs", ".fs", ".vb", ".razor", ".java", ".kt", ".kts", ".scala", ".clj", ".cljs",
    ".rb", ".php", ".swift", ".m", ".mm", ".dart", ".ex", ".exs", ".erl",
    ".zig", ".nim", ".cr", ".jl", ".hs", ".ml", ".mli", ".elm", ".gleam",
    ".r", ".lua", ".pl", ".sql", ".sh", ".bash", ".zsh", ".ps1", ".tf", ".nix",
}

_GENERATED_LATEX_EXTS = {
    ".aux", ".bbl", ".bcf", ".blg", ".fdb_latexmk", ".fls", ".idx", ".ilg", ".ind",
    ".lof", ".log", ".lot", ".nav", ".out", ".pdf", ".run.xml", ".snm", ".synctex",
    ".toc", ".vrb", ".xdv", ".dvi",
}

LATEX_VERBATIM_ENVS = {
    "verbatim", "verbatim*", "lstlisting", "minted",
    "Verbatim", "Verbatim*", "BVerbatim", "LVerbatim", "SaveVerbatim",
    "alltt", "comment", "filecontents", "filecontents*",
    "luacode", "luacode*", "pycode", "pyblock", "pyverbatim", "texcode", "markdown",
}

_JSONC_EXACT_NAMES = {
    "tsconfig.json", "jsconfig.json", "devcontainer.json", "turbo.json",
    "biome.json", "deno.json", "tslint.json", "rush.json", "nx.json",
    "angular.json", "lerna.json", "typedoc.json", ".swcrc",
}

FILE_HEADER_KEYWORDS = {
    "file", "filename", "path", "new", "created", "updated", "modified",
    "replaced", "added", "edit", "edited", "script", "module", "component",
    "stylesheet", "migration", "workflow", "manifest", "template",
}

PROSE_HEADING_WORDS = FILE_HEADER_KEYWORDS | {
    "create", "update", "modify", "replace", "replacement", "add", "change", "changed",
    "full", "complete", "completed", "entire", "whole", "final", "working", "code",
    "source", "target", "implementation", "impl", "content", "contents", "listing",
    "version", "optional", "required", "fix", "fixed", "correct", "corrected", "patch",
    "patched", "revise", "revised", "refactor", "refactored", "rewrite", "rewritten",
    "clean", "cleaned", "resolve", "resolved", "improve", "improved", "verified",
    "tested", "latest", "resulting", "solution", "answer", "overwrite", "overwritten",
    "drop-in", "step", "part", "section", "save", "write", "config", "configuration",
    "preamble", "bibliography", "chapter", "header", "interface", "schema", "styles",
}

PROSE_CONNECTOR_WORDS = {"for", "of", "the", "a", "an", "is", "here", "below", "and"}
_ALLOWED_PHRASES = (("save", "as"), ("save", "to"), ("write", "to"), ("write", "as"))
SNIPPET_PAREN_WORDS = {"snippet", "partial", "excerpt", "example", "lines", "line", "pseudo", "pseudocode"}

_STATUS_WORD_MAP = {
    "new": "NEW", "new file": "NEW", "created": "NEW", "created file": "NEW",
    "added": "NEW", "added file": "NEW", "updated": "UPDATED", "updated file": "UPDATED",
    "modified": "UPDATED", "modified file": "UPDATED", "replaced": "UPDATED",
    "replacement": "UPDATED", "edited": "UPDATED", "edited file": "UPDATED",
}

_CODE_LABEL_MODIFIERS = {
    "full", "complete", "completed", "entire", "whole", "final", "working",
    "new", "updated", "modified", "replaced", "edited", "fixed", "correct",
    "corrected", "revised", "refactored", "cleaned", "clean", "patched", "latest",
}

_CODE_LABEL_NOUNS = {
    "file", "code", "script", "module", "source", "implementation", "impl",
    "version", "content", "contents", "listing", "solution", "replacement",
}

_NEGATIVE_SECTION_RE = re.compile(
    r"^(?:"
    r"before|old|original|broken|wrong|bad|buggy|incorrect|previous|current|"
    r"problematic|failing|failed|example|examples|sample|samples|demo|usage|"
    r"snippet|snippets|excerpt|pseudocode|pseudo-code|output|expected\s+output|"
    r"sample\s+output|test\s+output|error|errors|traceback|stacktrace|stack\s+trace|"
    r"log|logs|diff|comparison|don'?t|do\s+not|avoid|instead\s+of|anti-pattern|"
    r"pitfall|bad\s+example|wrong\s+approach|old\s+version|previous\s+version|"
    r"original\s+code|before\s+fix|before\s+change"
    r")\b",
    re.IGNORECASE,
)

PYTHON_FENCE_LANGS = {"", "py", "python", "python3", "pyw", "pyi", "pyx", "sage", "mojo", "hy"}
VALID_PY_STR_PREFIXES = {"", "r", "u", "b", "f", "fr", "rf", "br", "rb"}
_LIST_NUM_RE = re.compile(r"^\d+(?:\.\d+)*\.?$")
_FENCE_OPEN_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")
_HEADING_RE = re.compile(r"^\s*#{1,6}\s+")
_FENCE_KV_PATH_RE = re.compile(
    r"""(?:title|file|filename|filepath|path)\s*=\s*(?:"([^"]+)"|'([^']+)'|([^\s}]+))""",
    re.IGNORECASE,
)
_FENCE_COLON_PATH_RE = re.compile(r"^([A-Za-z0-9_+#-]+):([^\s]+)$")
_CODE_PREAMBLE_RE = re.compile(
    r"^\s*(?:#!/.*|#\s*-\*-\s*coding[:=].*|#\s*coding[:=].*|<\?xml\b.*\?>|"
    r"<!DOCTYPE\b.*>|<\?php\s*|[\"']use (?:strict|client|server)[\"'];?\s*)$",
    re.IGNORECASE,
)
_RUST_CHAR_LIT_RE = re.compile(r"'(?:\\(?:x[0-9A-Fa-f]{2}|u\{[0-9A-Fa-f_]+\}|.)|[^'\\])'")
_RUST_RAW_START_RE = re.compile(r'(?:br|cr|r)(#*)"')
_CPP_RAW_START_RE = re.compile(r'(?:u8|u|U|L)?R"([^\s()\\]{0,16})\(')
_PHP_HEREDOC_START_RE = re.compile(
    r"""<<<[ \t]*(?:"([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*)"|'([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*)'|([A-Za-z_\x80-\xff][A-Za-z0-9_\x80-\xff]*))[ \t]*$"""
)
_SHELL_HEREDOC_RE = re.compile(
    r"""(?<!<)<<(-?)[ \t]*(?:'([^'\n]+)'|"([^"\n]+)"|\\([^\s]+)|([A-Za-z_][A-Za-z0-9_-]*))"""
)
_RUBY_HEREDOC_RE = re.compile(
    r"""(?<!<)<<([-~]?)(?:'([A-Za-z_][A-Za-z0-9_]*)'|"([A-Za-z_][A-Za-z0-9_]*)"|([A-Za-z_][A-Za-z0-9_]*))"""
)
_SQL_DOLLAR_RE = re.compile(r"\$([A-Za-z_][A-Za-z0-9_]*)?\$")
_LUA_LONG_OPEN_RE = re.compile(r"\[(=*)\[")
_LATEX_BEGIN_RE = re.compile(r"\\begin\s*\{([A-Za-z*]+)\}")
_LATEX_END_RE = re.compile(r"\\end\s*\{([A-Za-z*]+)\}")
_JS_REGEX_PREFIX_KEYWORDS = {
    "return", "case", "throw", "typeof", "void", "delete", "new",
    "in", "of", "yield", "await", "else", "do", "instanceof",
}

_BT_PATH_PART = r"\*{0,2}`[^`]+`\*{0,2}(?:\s*\*{0,2}\([^)]*\)\*{0,3})?\s*:?\*{0,2}"
_FILE_KW_PART = (
    r"\*{0,2}(?:(?:New|Updated|Modified|Created|Replaced|Added|Edit(?:ed)?)\s+)?(?:File|Filename|Path)\*{0,2}"
    r"\s*(?::\*{0,2}\s+.+|\*{0,2}\s*" + _BT_PATH_PART + r")"
)
_ACTION_VERB_PART = (
    r"(?:(?:New|Updated|Modified|Created|Replaced|Added|Edit(?:ed)?|"
    r"Create|Update|Modify|Replace|Add|Overwrite|Save(?:\s+as|\s+to)?|Write(?:\s+to)?)"
    r"(?:\s+(?:new|updated|full|complete|entire|final)){0,2}"
    r"(?:\s+(?:file|filename|path|script|module|component|stylesheet|config|configuration|"
    r"template|migration|workflow|manifest|preamble|chapter|bibliography|code|source|version))?)"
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

_LABEL_RE = re.compile(
    rf"^\s*(?:"
    rf"{_LIST_PREFIX}?(?:"
    rf"{_BT_PATH_PART}"
    rf"|{_FILE_KW_PART}"
    rf"|{_ACTION_VERB_PART}\s*:?\*{0,2}\s+{_BT_PATH_PART}"
    rf"|{_ACTION_VERB_PART}\s+[^\s`\"']+(?:\s+\([^)]*\))?\s*:?"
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
# Multi-Language Multiline State Scanners
# ---------------------------------------------------------------------------

def _normalize_fence_lang(fence_lang: str) -> str:
    raw = fence_lang.strip()
    if not raw:
        return ""
    tok = raw.split()[0].split(":", 1)[0].split("{", 1)[0].strip().lower()
    return _LANG_ALIASES.get(tok, tok)


def _ext_from_path(path_str: Optional[str]) -> str:
    if not path_str:
        return ""
    norm = strip_dot_slash(path_str.replace("\\", "/"))
    name = norm.rsplit("/", 1)[-1].lower()
    return ("." + name.rsplit(".", 1)[1]) if ("." in name[1:]) else ""


def _detect_lang_family(fence_lang: str, target_path: Optional[str]) -> str:
    lang = _normalize_fence_lang(fence_lang)
    ext = _ext_from_path(target_path)
    base = strip_dot_slash(target_path.replace("\\", "/")).rsplit("/", 1)[-1].lower() if target_path else ""

    if lang in PYTHON_FENCE_LANGS and lang != "":
        return "python"
    if not lang and ext in {".py", ".pyw", ".pyi", ".pyx", ".pxd", ".pxi", ".sage", ".mojo", ".hy", ".rpy"}:
        return "python"
    if lang in {"javascript", "jsx", "typescript", "tsx"} or (not lang and ext in {".js", ".jsx", ".mjs", ".cjs", ".es6", ".ts", ".tsx", ".mts", ".cts"}):
        return "js"
    if lang in {"latex", "bibtex"} or (not lang and ext in {".tex", ".ltx", ".sty", ".cls", ".dtx", ".ins", ".clo", ".bib", ".bst", ".bbx", ".cbx", ".rnw", ".snw", ".tikz", ".pgf"}):
        return "latex"
    if lang == "rust" or (not lang and ext == ".rs"):
        return "rust"
    if lang == "go" or (not lang and ext == ".go"):
        return "go"
    if lang in {"c", "cpp", "cuda"} or (not lang and ext in {".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx", ".inl", ".ipp", ".tpp", ".ixx", ".cppm", ".cu", ".cuh", ".cl", ".m", ".mm"}):
        return "c_cpp"
    if lang == "csharp" or (not lang and ext in {".cs", ".csx"}):
        return "csharp"
    if lang == "php" or (not lang and ext in {".php", ".phtml", ".php3", ".php4", ".php5", ".phps"}):
        return "php"
    if lang in {"java", "kotlin", "scala", "groovy", "gradle", "swift", "dart", "elixir", "julia", "nim", "gdscript"} or (not lang and ext in {".java", ".kt", ".kts", ".scala", ".sc", ".groovy", ".gradle", ".swift", ".dart", ".ex", ".exs", ".jl", ".nim", ".nims", ".gd"}):
        return "jvm_tquote"
    if lang == "css" or (not lang and ext == ".css"):
        return "css_plain"
    if lang in {"scss", "less", "stylus", "glsl", "hlsl", "wgsl", "metal", "zig", "solidity", "jsonc", "json5", "proto", "verilog", "systemverilog"} or (not lang and ext in {".scss", ".less", ".styl", ".stylus", ".pcss", ".postcss", ".glsl", ".hlsl", ".wgsl", ".metal", ".frag", ".vert", ".comp", ".zig", ".sol", ".jsonc", ".json5", ".proto", ".v", ".sv", ".svh"}):
        return "css"
    if lang in {"html", "xml", "vue", "svelte", "astro", "markdown", "mdx", "handlebars", "ejs", "razor"} or (not lang and ext in {".html", ".htm", ".xhtml", ".xml", ".xsd", ".xsl", ".xslt", ".svg", ".vue", ".svelte", ".astro", ".md", ".markdown", ".mdx", ".xaml", ".axaml", ".csproj", ".vbproj", ".fsproj", ".plist", ".fxml", ".cshtml", ".razor", ".hbs", ".ejs", ".njk"}):
        return "html"
    if lang == "sql" or (not lang and ext in {".sql", ".psql", ".plsql", ".tsql", ".mysql"}):
        return "sql"
    if lang == "lua" or (not lang and ext in {".lua", ".luau"}):
        return "lua"
    if lang in {"ruby", "rake", "gemspec"} or (not lang and (ext in {".rb", ".rake", ".ru", ".gemspec"} or base in {"gemfile", "rakefile", "podfile", "fastfile", "vagrantfile", "brewfile"})):
        return "ruby"
    if lang in {"bash", "sh", "zsh", "ksh", "ash", "dash"} or (not lang and ext in {".sh", ".bash", ".zsh", ".ksh", ".ash", ".dash"}):
        return "shell"
    if lang == "haskell" or (not lang and ext in {".hs", ".lhs"}):
        return "haskell"
    return "none"


def _py_str_prefix(line: str, quote_idx: int) -> Optional[str]:
    k = quote_idx - 1
    while k >= 0 and (line[k].isalnum() or line[k] == "_"):
        k -= 1
    prefix = line[k + 1 : quote_idx].lower()
    return prefix if prefix in VALID_PY_STR_PREFIXES else None


def _advance_py_tquote_state(line: str, state: Optional[Tuple[Tuple, ...]]) -> Optional[Tuple[Tuple, ...]]:
    frames: List[Tuple] = list(state) if state else []
    i, n, line_continues = 0, len(line), False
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
                    break
                if is_f and line[i + 1] in ("{", "}"):
                    i += 1
                    continue
                if not is_raw and line.startswith("\\N{", i):
                    cb = line.find("}", i + 3)
                    if cb != -1:
                        i = cb + 1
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
            outer_raw = len(frames) >= 2 and frames[-2][0] == "STR" and bool(frames[-2][3])
            if not outer_raw and line.startswith("\\N{", i):
                cb = line.find("}", i + 3)
                if cb != -1:
                    i = cb + 1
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
        ch = line[i]
        if ch == "#":
            break
        if top is not None and top[0] == "EXPR":
            pd = top[1]
            if ch in ("(", "[", "{"):
                frames[-1] = ("EXPR", pd + 1, False)
                i += 1
                continue
            if ch in (")", "]"):
                if pd > 0:
                    frames[-1] = ("EXPR", pd - 1, False)
                i += 1
                continue
            if ch == "}":
                if pd > 0:
                    frames[-1] = ("EXPR", pd - 1, False)
                else:
                    frames.pop()
                i += 1
                continue
            if ch == ":" and pd == 0 and not line.startswith(":=", i):
                frames[-1] = ("EXPR", 0, True)
                i += 1
                continue
        if ch in ('"', "'"):
            quote = '"""' if line.startswith('"""', i) else ("'''" if line.startswith("'''", i) else ch)
            prefix = _py_str_prefix(line, i)
            frames.append(("STR", quote, prefix is not None and "f" in prefix, prefix is not None and "r" in prefix))
            i += len(quote)
            continue
        i += 1
    if not line_continues:
        while frames and frames[-1][0] == "STR" and frames[-1][1] in ('"', "'"):
            frames.pop()
    return tuple(frames) if frames else None


_BRACKET_MATCH = {"(": ")", "[": "]", "{": "}"}


def _advance_cstyle_state(
    line: str, state: Optional[Tuple[Tuple, ...]], family: str,
    bracket_stack: Optional[List[Tuple[str, int]]] = None, line_no: int = 0,
) -> Tuple[Optional[Tuple[Tuple, ...]], Optional[str]]:
    frames: List[Tuple] = list(state) if state else []
    i, n, line_continues, can_start_regex, prev_sig = 0, len(line), False, True, ""
    while i < n:
        top = frames[-1] if frames else None
        if top is not None and top[0] == "BLOCK_COMMENT":
            end_idx = line.find("*/", i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + 2
            can_start_regex = True
            continue
        if top is not None and top[0] == "RAW_RUST":
            close_tok = '"' + ("#" * top[1])
            end_idx = line.find(close_tok, i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + len(close_tok)
            can_start_regex = False
            prev_sig = close_tok[-1]
            continue
        if top is not None and top[0] == "RAW_CPP":
            close_tok = f'){top[1]}"'
            end_idx = line.find(close_tok, i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + len(close_tok)
            can_start_regex = False
            prev_sig = '"'
            continue
        if top is not None and top[0] == "RAW_CSHARP":
            close_tok = '"' * top[1]
            end_idx = line.find(close_tok, i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + len(close_tok)
            can_start_regex = False
            prev_sig = '"'
            continue
        if top is not None and top[0] == "VERBATIM_CS":
            if line[i] == '"':
                if i + 1 < n and line[i + 1] == '"':
                    i += 2
                    continue
                frames.pop()
                i += 1
                can_start_regex = False
                prev_sig = '"'
                continue
            i += 1
            continue
        if top is not None and top[0] == "TQUOTE":
            q = top[1]
            if line.startswith(q, i):
                frames.pop()
                i += len(q)
                can_start_regex = False
                prev_sig = q[-1]
                continue
            if line[i] == "\\":
                i += 2
                continue
            i += 1
            continue
        if top is not None and top[0] == "GO_RAW":
            end_idx = line.find("`", i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + 1
            can_start_regex = False
            prev_sig = "`"
            continue
        if top is not None and top[0] == "TMPL":
            ch = line[i]
            if ch == "\\":
                if i + 1 >= n:
                    break
                i += 2
                continue
            if ch == "`":
                frames.pop()
                i += 1
                can_start_regex = False
                prev_sig = "`"
                continue
            if line.startswith("${", i):
                frames.append(("JS_EXPR", 0))
                if bracket_stack is not None:
                    bracket_stack.append(("{", line_no))
                i += 2
                can_start_regex = True
                prev_sig = "{"
                continue
            i += 1
            continue
        if top is not None and top[0] == "STR":
            ch = line[i]
            if ch == "\\":
                if i + 1 >= n:
                    line_continues = True
                    break
                i += 2
                continue
            if ch == top[1]:
                frames.pop()
                i += 1
                can_start_regex = False
                prev_sig = top[1]
                continue
            i += 1
            continue
        if top is not None and top[0] == "HEREDOC_PHP":
            if i == 0:
                m_end = re.match(rf"^[ \t]*{re.escape(top[1])}(?=[,;)\]\s]|$)", line)
                if m_end:
                    frames.pop()
                    i = m_end.end()
                    can_start_regex = False
                    prev_sig = top[1][-1]
                    continue
            break

        ch = line[i]
        if ch in (" ", "\t", "\r"):
            i += 1
            continue
        if line.startswith("/*", i):
            frames.append(("BLOCK_COMMENT",))
            i += 2
            continue
        if family != "css_plain" and line.startswith("//", i):
            break
        if family == "php" and ch == "#":
            break
        if family == "js" and ch == "/" and can_start_regex:
            j, in_class, closed = i + 1, False, False
            while j < n:
                rc = line[j]
                if rc == "\\":
                    j += 2
                    continue
                if rc == "[":
                    in_class = True
                    j += 1
                    continue
                if rc == "]":
                    in_class = False
                    j += 1
                    continue
                if rc == "/" and not in_class:
                    closed = True
                    j += 1
                    while j < n and line[j].isalpha():
                        j += 1
                    break
                j += 1
            if closed:
                i = j
                can_start_regex = False
                prev_sig = "/"
                continue
        if family == "rust":
            if ch == "'":
                m_char = _RUST_CHAR_LIT_RE.match(line, i)
                i = m_char.end() if m_char else (i + 1)
                can_start_regex = False
                prev_sig = "'"
                continue
            if i == 0 or not (line[i - 1].isalnum() or line[i - 1] == "_"):
                m_raw = _RUST_RAW_START_RE.match(line, i)
                if m_raw:
                    frames.append(("RAW_RUST", len(m_raw.group(1))))
                    i = m_raw.end()
                    continue
        elif family == "c_cpp":
            if ch == "'" and i > 0 and line[i - 1].isalnum() and i + 1 < n and line[i + 1].isalnum():
                i += 1
                continue
            if i == 0 or not (line[i - 1].isalnum() or line[i - 1] == "_"):
                m_raw = _CPP_RAW_START_RE.match(line, i)
                if m_raw:
                    frames.append(("RAW_CPP", m_raw.group(1)))
                    i = m_raw.end()
                    continue
        elif family == "csharp":
            if line.startswith('@$"', i) or line.startswith('$@"', i):
                frames.append(("VERBATIM_CS",))
                i += 3
                continue
            if line.startswith('@"', i) and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] == "_")):
                frames.append(("VERBATIM_CS",))
                i += 2
                continue
            if line.startswith('"""', i):
                j = i
                while j < n and line[j] == '"':
                    j += 1
                frames.append(("RAW_CSHARP", j - i))
                i = j
                continue
        elif family == "php" and line.startswith("<<<", i):
            m_hd = _PHP_HEREDOC_START_RE.match(line, i)
            if m_hd:
                frames.append(("HEREDOC_PHP", m_hd.group(1) or m_hd.group(2) or m_hd.group(3)))
                break
        elif family == "jvm_tquote":
            if line.startswith('"""', i):
                frames.append(("TQUOTE", '"""'))
                i += 3
                continue
            if line.startswith("'''", i):
                frames.append(("TQUOTE", "'''"))
                i += 3
                continue
        elif family == "go" and ch == "`":
            frames.append(("GO_RAW",))
            i += 1
            continue
        elif family == "js" and ch == "`":
            frames.append(("TMPL",))
            i += 1
            continue
        if ch in ('"', "'"):
            frames.append(("STR", ch))
            i += 1
            continue
        if ch in ("(", "[", "{"):
            if top is not None and top[0] == "JS_EXPR" and ch == "{":
                frames[-1] = ("JS_EXPR", top[1] + 1)
            if bracket_stack is not None:
                bracket_stack.append((ch, line_no))
            can_start_regex = True
            prev_sig = ch
            i += 1
            continue
        if ch in (")", "]", "}"):
            if top is not None and top[0] == "JS_EXPR" and ch == "}":
                if top[1] > 0:
                    frames[-1] = ("JS_EXPR", top[1] - 1)
                else:
                    frames.pop()
            if bracket_stack is not None:
                if not bracket_stack:
                    return (tuple(frames) if frames else None, f"Unexpected '{ch}' at line {line_no}")
                open_ch, open_ln = bracket_stack[-1]
                expected = _BRACKET_MATCH[open_ch]
                if ch != expected:
                    return (tuple(frames) if frames else None, f"Mismatched '{ch}' at line {line_no} (expected '{expected}' for '{open_ch}' from line {open_ln})")
                bracket_stack.pop()
            can_start_regex = ch == "}"
            prev_sig = ch
            i += 1
            continue
        if line.startswith("=>", i):
            can_start_regex = True
            prev_sig = ">"
            i += 2
            continue
        if ch.isalpha() or ch in ("_", "$"):
            j = i
            while j < n and (line[j].isalnum() or line[j] in ("_", "$")):
                j += 1
            ident = line[i:j]
            can_start_regex = prev_sig != "." and ident in _JS_REGEX_PREFIX_KEYWORDS
            prev_sig = ident[-1]
            i = j
            continue
        if ch.isdigit():
            j = i
            while j < n and (line[j].isalnum() or line[j] in (".", "_")):
                j += 1
            can_start_regex = False
            prev_sig = line[j - 1]
            i = j
            continue
        can_start_regex = ch in "(,=:[!&|?;+-*%^~"
        prev_sig = ch
        i += 1
    if not line_continues:
        while frames and frames[-1][0] == "STR":
            frames.pop()
    return (tuple(frames) if frames else None, None)


def _skip_latex_braced_arg(line: str, open_idx: int) -> int:
    depth, i, n = 0, open_idx, len(line)
    while i < n:
        ch = line[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def _advance_latex_state(line: str, state: Optional[Tuple[Tuple, ...]]) -> Optional[Tuple[Tuple, ...]]:
    frames: List[Tuple] = list(state) if state else []
    i, n = 0, len(line)
    while i < n:
        top = frames[-1] if frames else None
        if top is not None and top[0] == "VERBATIM":
            m_end = _LATEX_END_RE.search(line, i)
            if not m_end:
                break
            if m_end.group(1) == top[1]:
                frames.pop()
            i = m_end.end()
            continue
        ch = line[i]
        if ch == "%":
            break
        if ch == "\\":
            m_begin = _LATEX_BEGIN_RE.match(line, i)
            if m_begin:
                if m_begin.group(1) in LATEX_VERBATIM_ENVS:
                    frames.append(("VERBATIM", m_begin.group(1)))
                i = m_begin.end()
                continue
            if line.startswith("\\verb", i) and (i + 5 >= n or not line[i + 5].isalpha()):
                j = i + 5 + (1 if (i + 5 < n and line[i + 5] == "*") else 0)
                if j < n:
                    end_d = line.find(line[j], j + 1)
                    i = (end_d + 1) if end_d != -1 else n
                    continue
            if line.startswith("\\lstinline", i) and (i + 10 >= n or not line[i + 10].isalpha()):
                j = i + 10
                while j < n and line[j] in (" ", "\t"):
                    j += 1
                if j < n and line[j] == "[":
                    end_opt = line.find("]", j + 1)
                    j = (end_opt + 1) if end_opt != -1 else n
                while j < n and line[j] in (" ", "\t"):
                    j += 1
                if j < n:
                    i = _skip_latex_braced_arg(line, j) if line[j] == "{" else ((line.find(line[j], j + 1) + 1) if line.find(line[j], j + 1) != -1 else n)
                    continue
            if (line.startswith("\\url", i) and (i + 4 >= n or not line[i + 4].isalpha())) or (
                line.startswith("\\href", i) and (i + 5 >= n or not line[i + 5].isalpha())
            ):
                j = i + (4 if line.startswith("\\url", i) else 5)
                while j < n and line[j] in (" ", "\t"):
                    j += 1
                if j < n and line[j] == "{":
                    i = _skip_latex_braced_arg(line, j)
                    continue
            i += 2
            continue
        i += 1
    return tuple(frames) if frames else None


def _advance_html_state(line: str, state: Optional[Tuple[Tuple, ...]]) -> Optional[Tuple[Tuple, ...]]:
    frames: List[Tuple] = list(state) if state else []
    i, n = 0, len(line)
    while i < n:
        if frames and frames[-1][0] == "HTML_COMMENT":
            end_idx = line.find("-->", i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + 3
            continue
        start_idx = line.find("<!--", i)
        if start_idx == -1:
            break
        frames.append(("HTML_COMMENT",))
        i = start_idx + 4
    return tuple(frames) if frames else None


def _advance_sql_state(line: str, state: Optional[Tuple[Tuple, ...]]) -> Optional[Tuple[Tuple, ...]]:
    frames: List[Tuple] = list(state) if state else []
    i, n = 0, len(line)
    while i < n:
        top = frames[-1] if frames else None
        if top is not None and top[0] == "BLOCK_COMMENT":
            end_idx = line.find("*/", i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + 2
            continue
        if top is not None and top[0] == "DOLLAR_QUOTE":
            end_idx = line.find(top[1], i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + len(top[1])
            continue
        if top is not None and top[0] == "SQL_STR":
            if line[i] == "'":
                if i + 1 < n and line[i + 1] == "'":
                    i += 2
                    continue
                frames.pop()
            i += 1
            continue
        if line.startswith("--", i):
            break
        if line.startswith("/*", i):
            frames.append(("BLOCK_COMMENT",))
            i += 2
            continue
        if line[i] == "'":
            frames.append(("SQL_STR",))
            i += 1
            continue
        if line[i] == "$":
            m_dq = _SQL_DOLLAR_RE.match(line, i)
            if m_dq:
                frames.append(("DOLLAR_QUOTE", m_dq.group(0)))
                i = m_dq.end()
                continue
        i += 1
    return tuple(frames) if frames else None


def _advance_lua_state(line: str, state: Optional[Tuple[Tuple, ...]]) -> Optional[Tuple[Tuple, ...]]:
    frames: List[Tuple] = list(state) if state else []
    i, n = 0, len(line)
    while i < n:
        top = frames[-1] if frames else None
        if top is not None and top[0] == "LUA_LONG":
            close_tok = f"]{top[1]}]"
            end_idx = line.find(close_tok, i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + len(close_tok)
            continue
        if top is not None and top[0] == "STR":
            if line[i] == "\\":
                i += 2
                continue
            if line[i] == top[1]:
                frames.pop()
            i += 1
            continue
        if line.startswith("--", i):
            m_open = _LUA_LONG_OPEN_RE.match(line, i + 2)
            if m_open:
                frames.append(("LUA_LONG", m_open.group(1)))
                i = m_open.end()
                continue
            break
        if line[i] == "[":
            m_open = _LUA_LONG_OPEN_RE.match(line, i)
            if m_open:
                frames.append(("LUA_LONG", m_open.group(1)))
                i = m_open.end()
                continue
        if line[i] in ('"', "'"):
            frames.append(("STR", line[i]))
            i += 1
            continue
        i += 1
    while frames and frames[-1][0] == "STR":
        frames.pop()
    return tuple(frames) if frames else None


def _advance_ruby_state(line: str, state: Optional[Tuple[Tuple, ...]]) -> Optional[Tuple[Tuple, ...]]:
    frames: List[Tuple] = list(state) if state else []
    if frames and frames[0][0] == "RB_DOC":
        if re.match(r"^=end(?:\s|$)", line):
            frames.pop(0)
        return tuple(frames) if frames else None
    if frames and frames[0][0] == "HEREDOC_RB":
        _, delim, allow_indent = frames[0]
        if (allow_indent and line.strip() == delim) or (not allow_indent and line.rstrip() == delim):
            frames.pop(0)
        return tuple(frames) if frames else None
    if re.match(r"^=begin(?:\s|$)", line):
        frames.append(("RB_DOC",))
        return tuple(frames)
    i, n, in_quote = 0, len(line), ""
    while i < n:
        ch = line[i]
        if in_quote:
            if ch == "\\" and in_quote == '"':
                i += 2
                continue
            if ch == in_quote:
                in_quote = ""
            i += 1
            continue
        if ch == "#":
            break
        if ch in ('"', "'"):
            in_quote = ch
            i += 1
            continue
        if ch == "<" and line.startswith("<<", i):
            m_hd = _RUBY_HEREDOC_RE.match(line, i)
            if m_hd:
                frames.append(("HEREDOC_RB", m_hd.group(2) or m_hd.group(3) or m_hd.group(4), m_hd.group(1) in ("-", "~")))
                i = m_hd.end()
                continue
        i += 1
    return tuple(frames) if frames else None


def _advance_shell_state(line: str, state: Optional[Tuple[Tuple, ...]]) -> Optional[Tuple[Tuple, ...]]:
    frames: List[Tuple] = list(state) if state else []
    if frames and frames[0][0] == "HEREDOC_SH":
        _, delim, strip_tabs = frames[0]
        if (strip_tabs and line.lstrip("\t ").rstrip() == delim) or (not strip_tabs and line.rstrip() == delim):
            frames.pop(0)
        return tuple(frames) if frames else None
    i, n, in_quote, arith_depth = 0, len(line), "", 0
    while i < n:
        ch = line[i]
        if in_quote:
            if ch == "\\" and in_quote == '"':
                i += 2
                continue
            if ch == in_quote:
                in_quote = ""
            i += 1
            continue
        if ch == "#":
            break
        if ch == "\\":
            i += 2
            continue
        if ch in ('"', "'"):
            in_quote = ch
            i += 1
            continue
        if line.startswith("$((", i):
            arith_depth += 1
            i += 3
            continue
        if arith_depth > 0:
            if line.startswith("))", i):
                arith_depth -= 1
                i += 2
                continue
            i += 1
            continue
        if line.startswith("<<", i):
            m_hd = _SHELL_HEREDOC_RE.match(line, i)
            if m_hd:
                delim = m_hd.group(2) or m_hd.group(3) or m_hd.group(4) or m_hd.group(5)
                frames.append(("HEREDOC_SH", delim, bool(m_hd.group(1))))
                i = m_hd.end()
                continue
        i += 1
    return tuple(frames) if frames else None


def _advance_haskell_state(line: str, state: Optional[Tuple[Tuple, ...]]) -> Optional[Tuple[Tuple, ...]]:
    depth = state[0][1] if (state and state[0][0] == "HS_COMMENT") else 0
    i, n, in_str = 0, len(line), False
    while i < n:
        if depth > 0:
            if line.startswith("{-", i):
                depth += 1
                i += 2
                continue
            if line.startswith("-}", i):
                depth -= 1
                i += 2
                continue
            i += 1
            continue
        if in_str:
            if line[i] == "\\":
                i += 2
                continue
            if line[i] == '"':
                in_str = False
            i += 1
            continue
        if line.startswith("--", i) and (i == 0 or line[i - 1] not in ":!#$%&*+./<=>?@\\^|~-"):
            break
        if line.startswith("{-", i):
            depth = 1
            i += 2
            continue
        if line[i] == '"':
            in_str = True
        i += 1
    return (("HS_COMMENT", depth),) if depth > 0 else None


def _advance_code_state(line: str, state: Optional[Tuple[Tuple, ...]], family: str) -> Optional[Tuple[Tuple, ...]]:
    if family == "none":
        return None
    if family == "python":
        return _advance_py_tquote_state(line, state)
    if family in {"js", "rust", "go", "c_cpp", "csharp", "jvm_tquote", "css", "css_plain", "php"}:
        return _advance_cstyle_state(line, state, family)[0]
    if family == "latex":
        return _advance_latex_state(line, state)
    if family == "html":
        return _advance_html_state(line, state)
    if family == "sql":
        return _advance_sql_state(line, state)
    if family == "lua":
        return _advance_lua_state(line, state)
    if family == "ruby":
        return _advance_ruby_state(line, state)
    if family == "shell":
        return _advance_shell_state(line, state)
    if family == "haskell":
        return _advance_haskell_state(line, state)
    return None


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
    source_kind: str = "heading"


def strip_dot_slash(path: str) -> str:
    p = path.strip()
    while p.startswith("./"):
        p = p[2:]
    return p


def _canonical_block_key(raw_path: str) -> str:
    return re.sub(r"/+", "/", strip_dot_slash(raw_path.replace("\\", "/")))


def _has_balanced_route_brackets(name: str) -> bool:
    stack: List[str] = []
    pairs = {"[": "]", "(": ")"}
    for ch in name:
        if ch in pairs:
            stack.append(pairs[ch])
        elif ch in ("]", ")"):
            if not stack or stack[-1] != ch:
                return False
            stack.pop()
    return not stack


def looks_like_filepath(token: str) -> bool:
    token = token.strip().strip("\"'`")
    if not token or len(token) > 260 or "://" in token:
        return False
    if any(bad in token for bad in ("*", "?", "<", ">", "|", "\n", "\r", " ", "\t")):
        return False
    norm = token.replace("\\", "/").strip("/")
    if not norm:
        return False
    parts = norm.split("/")
    if ".." in parts or not parts[-1]:
        return False
    basename = parts[-1]
    if "/" in norm:
        return "." in basename or basename.lower() in KNOWN_EXTENSIONLESS
    if basename.startswith(".") and len(basename) > 1:
        return bool(re.match(r"^\.[A-Za-z0-9_.-]+$", basename))
    if "." in basename:
        if basename.split(".", 1)[0].lower() in KNOWN_EXTENSIONLESS:
            return bool(re.match(r"^[A-Za-z0-9_.-]+\.[A-Za-z0-9][A-Za-z0-9_-]*$", basename))
        if re.match(r"^[A-Za-z0-9_.+@$\[\]()-]+\.[A-Za-z][A-Za-z0-9]*$", basename):
            return _has_balanced_route_brackets(basename)
        return False
    return basename.lower() in KNOWN_EXTENSIONLESS


def _score_filepath_candidate(cand: str, has_file_keyword: bool) -> Optional[Tuple[int, int]]:
    if not looks_like_filepath(cand):
        return None
    norm = cand.replace("\\", "/").strip("/")
    basename = norm.split("/")[-1]
    has_slash = "/" in norm
    is_dotfile = basename.startswith(".") and len(basename) > 1 and (basename[1].islower() or has_file_keyword or basename.lower() in KNOWN_DOTFILES_CI)
    is_extless = basename.lower() in KNOWN_EXTENSIONLESS
    stem = basename.rsplit(".", 1)[0] if ("." in basename[1:]) else ""
    ext = "." + basename.rsplit(".", 1)[1] if ("." in basename[1:]) else ""
    first_seg = basename.split(".", 1)[0].lower() if "." in basename else ""

    known_ext = ext.lower() in KNOWN_FILE_EXTS or stem.lower() in KNOWN_EXTENSIONLESS or first_seg in KNOWN_EXTENSIONLESS
    if not known_ext and "." in stem and ext[1:].lower() in _COMPOUND_SUFFIX_EXTS:
        if ("." + stem.rsplit(".", 1)[1].lower()) in KNOWN_FILE_EXTS:
            known_ext = True
    if not has_slash and not is_dotfile and not is_extless and not known_ext:
        if not has_file_keyword or (ext and any(c.isupper() for c in ext[1:]) and not ext[1:].isupper()):
            return None

    score = (10 if has_slash else 0) + (5 if (known_ext or is_dotfile or is_extless) else 0)
    if ext and any(c.isupper() for c in ext[1:]) and not ext[1:].isupper():
        score -= 5
    return (score, len(norm))


def _extract_status_hint(text_outside_path: str) -> str:
    lower = text_outside_path.lower()
    if re.search(r"\bnew\s+file\b|\(\s*new\s*\)|\bcreated\b|\badded\b", lower):
        return "NEW"
    if re.search(r"\b(?:updated|modified|replaced|edited)\b", lower):
        return "UPDATED"
    return ""


def _strip_token_punctuation(tok: str) -> str:
    s = tok.strip("`\"'*:,;")
    while len(s) >= 2 and s[0] == "(" and s[-1] == ")":
        s = s[1:-1].strip("`\"'*:,;")
    if len(s) >= 2 and s[0] == "[" and s[-1] == "]" and "." not in s.split("]", 1)[0]:
        s = s[1:-1].strip("`\"'*:,;")
    return s.rstrip(".,;:")


def extract_filepath_from_line(line: str) -> Tuple[Optional[str], str]:
    stripped = line.strip()
    if not stripped or len(stripped) > 400:
        return None, ""
    non_bt = re.sub(r"`[^`]*`", " ", stripped)
    has_kw = bool(re.search(r"\b(?:file|filename|path|new|created|updated|modified|replaced|script|module)\b", non_bt, re.IGNORECASE))
    bt_cands = []
    for m in re.finditer(r"`([^`]+)`", stripped):
        cand = m.group(1).strip()
        sc = _score_filepath_candidate(cand, has_kw)
        if sc is not None:
            bt_cands.append((sc, cand.replace("\\", "/")))
    if bt_cands:
        bt_cands.sort(key=lambda item: item[0], reverse=True)
        return bt_cands[0][1], _extract_status_hint(non_bt)

    cleaned = re.sub(r"^#{1,6}\s*", "", stripped)
    cleaned = re.sub(r"^\*{1,2}(.+?)\*{1,2}$", r"\1", cleaned).strip()
    cleaned = re.sub(r"^(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)](?=\s|[`*_]|$)\s*)", "", cleaned)
    cleaned = re.sub(r"^\*{0,2}(?:(?:New|Updated|Modified|Created|Replaced|Added|Edit(?:ed)?)\s+)?(?:File|Filename|Path)\*{0,2}\s*:?\*{0,2}\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"^\d+(?:\.\d+)*[\.\)](?=\s|[`*_]|$)\s*", "", cleaned)
    cleaned_np = re.sub(r"(?:\s+\*{0,2}|\*{1,2})\([^)]*\)\*{0,3}\s*:?\s*$", "", cleaned).strip()

    plain_cands = []
    for cand in (cleaned_np, *cleaned_np.split()):
        cand = _strip_token_punctuation(cand)
        sc = _score_filepath_candidate(cand, has_kw)
        if sc is not None:
            plain_cands.append((sc, cand.replace("\\", "/")))
    if not plain_cands:
        for tok in cleaned.split():
            cand = _strip_token_punctuation(tok)
            sc = _score_filepath_candidate(cand, has_kw)
            if sc is not None:
                plain_cands.append((sc, cand.replace("\\", "/")))
    if plain_cands:
        plain_cands.sort(key=lambda item: item[0], reverse=True)
        chosen = plain_cands[0][1]
        return chosen, _extract_status_hint(re.sub(re.escape(chosen), " ", non_bt, flags=re.IGNORECASE))
    return None, ""


def _is_incompatible_fence_lang(pending_path: str, fence_lang: str) -> bool:
    raw = fence_lang.strip()
    if not raw:
        return False
    lang = _normalize_fence_lang(raw)
    raw_first = raw.split()[0].split(":", 1)[0].split("{", 1)[0].lower()
    name = strip_dot_slash(pending_path.replace("\\", "/")).rsplit("/", 1)[-1].lower()
    ext = ("." + name.rsplit(".", 1)[1]) if ("." in name[1:]) else ""
    is_dotenv = name == ".env" or name.startswith(".env.")
    if lang in SHELL_FENCE_LANGS or raw_first in SHELL_FENCE_LANGS:
        return ext not in SHELL_COMPAT_EXTS and not is_dotenv and name not in _SHELL_COMPAT_EXTLESS and not any(name.startswith(p + ".") for p in _SHELL_COMPAT_EXTLESS)
    if lang in OUTPUT_FENCE_LANGS or raw_first in OUTPUT_FENCE_LANGS:
        return ext not in OUTPUT_COMPAT_EXTS
    if lang in DIFF_FENCE_LANGS or raw_first in DIFF_FENCE_LANGS:
        return ext not in DIFF_COMPAT_EXTS
    return False


def _extract_path_from_fence_info(fence_lang: str) -> Optional[str]:
    raw = fence_lang.strip()
    if not raw:
        return None
    m_kv = _FENCE_KV_PATH_RE.search(raw)
    if m_kv:
        cand = (m_kv.group(1) or m_kv.group(2) or m_kv.group(3) or "").strip()
        if _score_filepath_candidate(cand, True) is not None:
            return cand.replace("\\", "/")
    tokens = raw.split()
    m_col = _FENCE_COLON_PATH_RE.match(tokens[0])
    if m_col:
        cand = m_col.group(2).strip().strip("\"'")
        if _score_filepath_candidate(cand, False) is not None:
            return cand.replace("\\", "/")
    for tok in tokens[1:]:
        if "=" in tok or tok.startswith("{"):
            continue
        cand = tok.strip("\"'`")
        if _score_filepath_candidate(cand, False) is not None:
            return cand.replace("\\", "/")
    return None


def _is_comment_path_compat(cand: str, norm_lang: str) -> bool:
    if not norm_lang or norm_lang == "text":
        return True
    base = strip_dot_slash(cand.replace("\\", "/")).rsplit("/", 1)[-1].lower()
    ext = ("." + base.rsplit(".", 1)[1]) if ("." in base[1:]) else ""
    allowed_exts = _COMMENT_PATH_COMPAT_EXTS.get(norm_lang)
    allowed_extless = _COMMENT_PATH_COMPAT_EXTLESS.get(norm_lang, set())
    if allowed_exts is None and not allowed_extless:
        return True
    return bool((ext and allowed_exts and ext in allowed_exts) or base in allowed_extless or ("." in base and base.split(".", 1)[0] in allowed_extless))


def _match_comment_body(line: str, norm_lang: str) -> Optional[str]:
    s = line.strip()
    if not s or len(s) > 280:
        return None
    m = re.match(r"^/\*+\s*(.+?)\s*\*+/\s*$", s)
    if m and norm_lang not in {"markdown", "latex", "bibtex", "python", "yaml", "toml", "bash", "sh", "zsh", "fish"}:
        return m.group(1).strip()
    m = re.match(r"^<!--\s*(.+?)\s*-->\s*$", s)
    if m and (not norm_lang or norm_lang in {"html", "xml", "vue", "svelte", "astro", "markdown", "mdx"}):
        return m.group(1).strip()
    m = re.match(r"^/{2,3}\s*(.+)$", s)
    if m and norm_lang not in {"markdown", "latex", "bibtex", "python", "yaml", "toml", "html", "xml", "bash", "sh", "zsh", "fish"}:
        return m.group(1).strip()
    m = re.match(r"^%{1,2}\s*(.+)$", s)
    if m and (not norm_lang or norm_lang in {"latex", "bibtex", "matlab", "octave", "erlang", "prolog"}):
        return m.group(1).strip()
    m = re.match(r"^--+\s*(.+)$", s)
    if m and (not norm_lang or norm_lang in {"sql", "lua", "haskell", "elm", "vhdl", "ada"}):
        return m.group(1).strip()
    m = re.match(r"^;{1,2}\s*(.+)$", s)
    if m and (not norm_lang or norm_lang in {"lisp", "clojure", "scheme", "ini", "asm"}):
        return m.group(1).strip()
    if norm_lang in {"bat", "cmd"}:
        m = re.match(r"^(?:REM|::)\s+(.+)$", s, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    if norm_lang == "vim":
        m = re.match(r'^"\s*(.+)$', s)
        if m:
            return m.group(1).strip()
    m = re.match(r"^#{1,2}\s*(.+)$", s)
    if m and not s.startswith("#!") and norm_lang not in {"markdown", "mdx", "latex", "bibtex", "javascript", "jsx", "typescript", "tsx", "c", "cpp", "csharp", "java", "kotlin", "scala", "go", "rust", "swift", "dart", "css", "scss", "less", "sql", "lua", "html", "xml"}:
        return m.group(1).strip()
    return None


def _extract_path_from_code_comment(code_lines: List[str], fence_lang: str) -> Tuple[Optional[str], str, int]:
    raw_lang = fence_lang.strip()
    norm_lang = _normalize_fence_lang(raw_lang)
    raw_first = raw_lang.split()[0].split(":", 1)[0].split("{", 1)[0].lower() if raw_lang else ""
    if norm_lang in OUTPUT_FENCE_LANGS or norm_lang in DIFF_FENCE_LANGS or raw_first in {"console", "terminal", "shell"}:
        return None, "", 0
    is_strict_shell = norm_lang in _STRICT_SHELL_LANGS or raw_first in _STRICT_SHELL_LANGS
    is_win_shell = norm_lang in {"bat", "cmd", "powershell"}
    is_plain_text = norm_lang == "text"
    saw_shebang = False
    for offset in range(min(3, len(code_lines))):
        ln = code_lines[offset]
        if not ln.strip():
            continue
        if _CODE_PREAMBLE_RE.match(ln):
            if ln.lstrip().startswith("#!"):
                saw_shebang = True
            continue
        inner = _match_comment_body(ln, norm_lang)
        if not inner:
            return None, "", 0
        hint = ""
        m_paren = re.match(r"^(.*?)\s*\(([^)]*)\)\s*$", inner)
        if m_paren:
            if {w.lower() for w in re.split(r"[^A-Za-z0-9_]+", m_paren.group(2)) if w} & SNIPPET_PAREN_WORDS:
                return None, "", 0
            hint = _extract_status_hint(m_paren.group(2))
            inner = m_paren.group(1).strip()
        has_kw = False
        m_kw = re.match(r"^(?:(new|updated|modified|created|replaced|added)\s+)?(?:file|filename|filepath|path)\s*:\s*(.+)$", inner, re.IGNORECASE)
        if m_kw:
            has_kw = True
            if not hint and m_kw.group(1):
                hint = _extract_status_hint(m_kw.group(1))
            inner = m_kw.group(2).strip()
        if (is_plain_text or is_win_shell) and not has_kw:
            return None, "", 0
        if is_strict_shell and not (has_kw or saw_shebang):
            return None, "", 0
        cand = inner.strip("`\"'").strip()
        if not cand or " " in cand or "\t" in cand or _score_filepath_candidate(cand, has_kw) is None:
            return None, "", 0
        cand_norm = cand.replace("\\", "/")
        base = cand_norm.rsplit("/", 1)[-1].lower()
        if "/" not in cand_norm and not has_kw and base in KNOWN_EXTENSIONLESS and base not in _COMMENT_EXTLESS_ALLOWED:
            return None, "", 0
        if _is_incompatible_fence_lang(cand_norm, fence_lang) or (not has_kw and not _is_comment_path_compat(cand_norm, norm_lang)):
            return None, "", 0
        return cand_norm, hint, offset
    return None, "", 0


def _is_status_or_code_label(line: str) -> Tuple[bool, str]:
    cleaned = re.sub(r"^\s*(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)]\s+)?", "", re.sub(r"^\s*#{1,6}\s*", "", line.strip())).strip("*_:` \t").lower()
    if cleaned in _STATUS_WORD_MAP:
        return True, _STATUS_WORD_MAP[cleaned]
    words = [w for w in re.split(r"[\s\-_/]+", cleaned) if w]
    if words and words[-1] in _CODE_LABEL_NOUNS and all(w in _CODE_LABEL_MODIFIERS or w in _CODE_LABEL_NOUNS for w in words):
        hint = "NEW" if any(w in {"new", "created", "added"} for w in words) else ("UPDATED" if any(w in {"updated", "modified", "replaced", "edited"} for w in words) else "")
        return True, hint
    return False, ""


def _is_negative_section_label(line: str) -> bool:
    cleaned = re.sub(r"^\s*(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)]\s+)?", "", re.sub(r"^\s*#{1,6}\s*", "", line.strip())).strip("*_:` \t")
    return bool(cleaned and _NEGATIVE_SECTION_RE.match(cleaned))


def _strip_outer_emphasis(text: str) -> str:
    work = text.strip()
    while True:
        m = re.match(r"^(\*{1,2})(.+?)\1(:?)$", work)
        if m and m.group(1) not in m.group(2):
            work = (m.group(2) + m.group(3)).strip()
            continue
        break
    return work


def _extract_marker_words(text: str) -> List[str]:
    out = [" " if (unicodedata.category(ch) in ("Mn", "Me", "Cf") or unicodedata.category(ch).startswith("S") or (unicodedata.category(ch).startswith("P") and ch not in (".", "-", "_"))) else ch for ch in text]
    words: List[str] = []
    for tok in "".join(out).split():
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
    has_sub, i, n = False, 0, len(words)
    while i < n:
        matched = False
        for phrase in _ALLOWED_PHRASES:
            pl = len(phrase)
            if i + pl <= n and tuple(words[i : i + pl]) == phrase:
                has_sub = True
                i += pl
                matched = True
                break
        if matched:
            continue
        if words[i] in PROSE_HEADING_WORDS:
            has_sub = True
        elif words[i] not in PROSE_CONNECTOR_WORDS:
            return False
        i += 1
    return has_sub


def _is_prose_marker(line: str, chosen_path: str, is_heading: bool) -> bool:
    if is_heading:
        stripped = re.sub(r"^\s*#{1,6}\s*", "", line).strip()
    else:
        stripped = _strip_outer_emphasis(re.sub(r"^\s*(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)](?=\s|[`*_]|$)\s*)", "", line.strip()))
        stripped = _strip_outer_emphasis(re.sub(r"^(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)](?=\s|[`*_]|$)\s*)", "", stripped))
    if not stripped:
        return True
    if len(set(_canonical_block_key(m.group(1).strip()) for m in re.finditer(r"`([^`]+)`", stripped) if _score_filepath_candidate(m.group(1).strip(), False) is not None)) > 1:
        return True
    work = stripped
    m_trail = re.search(r"\s+\*{0,2}\(([^)]*)\)\*{0,3}\s*:?\s*$", work) or re.search(r"\*{1,2}\(([^)]*)\)\*{0,3}\s*:?\s*$", work)
    if m_trail:
        pi = m_trail.group(1)
        if chosen_path.lower() not in pi.lower() and chosen_path.replace("/", "\\").lower() not in pi.lower():
            if {w.lower() for w in re.split(r"[^A-Za-z0-9_]+", pi) if w} & SNIPPET_PAREN_WORDS:
                return True
            work = work[: m_trail.start()].strip()
    m_path = None
    for pv in (chosen_path, chosen_path.replace("/", "\\")):
        m_path = re.search(rf"`\s*{re.escape(pv)}\s*`", work, flags=re.IGNORECASE)
        if m_path:
            break
    if m_path is None:
        for pv in (chosen_path, chosen_path.replace("/", "\\")):
            m_path = re.search(rf"(?<![A-Za-z0-9_./\\-]){re.escape(pv)}(?![A-Za-z0-9_./\\-])", work, flags=re.IGNORECASE)
            if m_path:
                break
    if m_path is None or not _is_marker_words_allowed(_extract_marker_words(work[: m_path.start()])):
        return True
    after_raw = work[m_path.end() :]
    after_words = _extract_marker_words(after_raw)
    if not after_words or _is_marker_words_allowed(after_words):
        return False
    if is_heading and re.match(r"^(?:—|–|-|:|\||/|\()", re.sub(r"^[*_`\"'\s]+", "", after_raw)) and not (set(after_words) & SNIPPET_PAREN_WORDS):
        return False
    return True


def _is_valid_file_marker_line(line: str) -> bool:
    if len(line) > 400:
        return False
    is_h = bool(_HEADING_RE.match(line))
    if not (is_h or _LABEL_RE.match(line)):
        return False
    fpath, _ = extract_filepath_from_line(line)
    return bool(fpath and not _is_prose_marker(line, fpath, is_heading=is_h))


def _has_later_outer_close(
    lines: List[str], cur_idx: int, close_re: re.Pattern, fence_open_re: re.Pattern,
    fence_char: str, fence_len: int, open_indent_len: int, embedded_depth: int,
    code_state: Optional[Tuple[Tuple, ...]], lang_family: str,
) -> bool:
    depth = max(0, embedded_depth - 1) if embedded_depth > 0 else 0
    st, saw_marker = code_state, False
    for j in range(cur_idx + 1, len(lines)):
        ln = lines[j]
        mc = close_re.match(ln)
        is_close = mc is not None and len(mc.group(1).expandtabs(4)) <= open_indent_len + 3
        mo = fence_open_re.match(ln)
        is_to = bool(mo is not None and mo.group(2)[0] == fence_char and len(mo.group(2)) >= fence_len and mo.group(3).strip() and not (fence_char == "`" and "`" in mo.group(3)))
        if st is not None:
            if is_to:
                depth += 1
            elif is_close:
                if depth > 0:
                    depth -= 1
                elif saw_marker:
                    return False
            elif depth == 0 and _is_valid_file_marker_line(ln):
                saw_marker = True
            if lang_family != "none":
                prev_st = st
                st = _advance_code_state(ln, st, lang_family)
                if prev_st is not None and st is None:
                    if depth > 0 and saw_marker:
                        return False
                    if depth == 0:
                        saw_marker = False
            continue
        if is_close:
            if depth == 0:
                return not saw_marker
            depth -= 1
            continue
        if is_to:
            if depth == 0 and saw_marker:
                return False
            depth += 1
            continue
        if depth == 0 and _is_valid_file_marker_line(ln):
            saw_marker = True
            continue
        if lang_family != "none":
            st = _advance_code_state(ln, st, lang_family)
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
    removed = i = 0
    while i < len(line) and removed < cols:
        ch = line[i]
        if ch == " ":
            removed += 1
            i += 1
        elif ch == "\t":
            tw = 4 - (removed % 4)
            if removed + tw <= cols:
                removed += tw
                i += 1
            else:
                return (" " * (tw - (cols - removed))) + line[i + 1 :]
        else:
            break
    return line[i:]


def _dedent_fence_lines(code_lines: List[str], open_indent_len: int) -> List[str]:
    if open_indent_len <= 0 or not code_lines:
        return code_lines
    indents = [_leading_indent_cols(ln) for ln in code_lines if ln.strip()]
    return [_strip_indent_cols(ln, open_indent_len) for ln in code_lines] if (indents and min(indents) >= open_indent_len) else code_lines


def _emit_block(
    blocks: List[FileBlock], pending_path: Optional[str], pending_status: str, pending_line: int,
    fence_info_path: Optional[str], fence_open_line: int, fence_lang: str, code_lines: List[str],
    open_indent_len: int, allow_comment_fallback: bool, truncated: bool,
) -> bool:
    dedented = _dedent_fence_lines(code_lines, open_indent_len)
    code_text = ("\n".join(dedented) + "\n") if dedented else ""
    if fence_info_path and not _is_incompatible_fence_lang(fence_info_path, fence_lang):
        same = bool(pending_path and _canonical_block_key(pending_path) == _canonical_block_key(fence_info_path))
        blocks.append(FileBlock(fence_info_path, pending_status if same else "", code_text, fence_lang, pending_line if same else fence_open_line, truncated, "heading" if same else "fence_info"))
        return True
    if pending_path:
        blocks.append(FileBlock(pending_path, pending_status, code_text, fence_lang, pending_line, truncated, "heading"))
        return True
    if allow_comment_fallback and dedented:
        cpath, chint, offset = _extract_path_from_code_comment(dedented, fence_lang)
        if cpath:
            blocks.append(FileBlock(cpath, chint, code_text, fence_lang, fence_open_line + 1 + offset, truncated, "comment"))
    return False


def parse_markdown_raw(doc_path: Path) -> List[FileBlock]:
    blocks: List[FileBlock] = []
    pending_path: Optional[str] = None
    pending_status, pending_line = "", 0
    pending_from_heading = pending_after_skipped = False
    lines_since_marker = 0
    allow_comment_fallback = True
    in_fence = skip_current_fence = False
    fence_char = fence_lang = ""
    fence_len = fence_open_line = open_indent_len = embedded_fence_depth = 0
    fence_info_path: Optional[str] = None
    lang_family = "none"
    code_state: Optional[Tuple[Tuple, ...]] = None
    close_re: Optional[re.Pattern] = None
    code_lines: List[str] = []

    with doc_path.open("r", encoding="utf-8-sig", errors="replace") as fh:
        lines = fh.read().splitlines()

    for i, line in enumerate(lines, start=1):
        if not in_fence:
            mo = _FENCE_OPEN_RE.match(line)
            if mo:
                ind, fc, fl, flang = mo.group(1), mo.group(2)[0], len(mo.group(2)), mo.group(3).strip()
                if not (fc == "`" and "`" in flang):
                    open_indent_len = len(ind.expandtabs(4))
                    fence_char, fence_len, fence_lang, fence_open_line = fc, fl, flang, i
                    fence_info_path = _extract_path_from_fence_info(flang)
                    eff = fence_info_path or pending_path
                    close_re = re.compile(rf"^([ \t]*){re.escape(fc)}{{{fl},}}[ \t]*$")
                    skip_current_fence = bool(eff and _is_incompatible_fence_lang(eff, flang))
                    lang_family = _detect_lang_family(flang, eff)
                    embedded_fence_depth, code_state, in_fence, code_lines = 0, None, True, []
                    continue
            is_h = bool(_HEADING_RE.match(line))
            is_l = len(line) <= 400 and bool(_LABEL_RE.match(line))
            if is_h or is_l:
                fp, fs = extract_filepath_from_line(line)
                if fp and _is_prose_marker(line, fp, is_heading=is_h):
                    fp, fs = None, ""
                if fp:
                    pending_path, pending_status, pending_line = fp, fs, i
                    pending_from_heading, pending_after_skipped, lines_since_marker, allow_comment_fallback = is_h, False, 0, True
                else:
                    kp, hint = _is_status_or_code_label(line)
                    if kp and pending_path:
                        if hint and not pending_status:
                            pending_status = hint
                        lines_since_marker, allow_comment_fallback = 0, True
                    else:
                        pending_path, pending_status, pending_from_heading, pending_after_skipped, lines_since_marker = None, "", False, False, 0
                        allow_comment_fallback = not _is_negative_section_label(line)
            elif line.strip() and pending_path:
                lines_since_marker += 1
                if lines_since_marker > (2 if pending_after_skipped else (30 if pending_from_heading else 12)):
                    pending_path, pending_status, pending_from_heading, pending_after_skipped, lines_since_marker = None, "", False, False, 0
        else:
            mc = close_re.match(line) if close_re is not None else None
            if mc is not None and len(mc.group(1).expandtabs(4)) <= open_indent_len + 3:
                if not skip_current_fence and (embedded_fence_depth > 0 or code_state is not None) and _has_later_outer_close(
                    lines, i - 1, close_re, _FENCE_OPEN_RE, fence_char, fence_len, open_indent_len, embedded_fence_depth, code_state, lang_family
                ):
                    if embedded_fence_depth > 0:
                        embedded_fence_depth -= 1
                    code_lines.append(line)
                    continue
                in_fence, embedded_fence_depth, code_state = False, 0, None
                if not skip_current_fence:
                    if _emit_block(blocks, pending_path, pending_status, pending_line, fence_info_path, fence_open_line, fence_lang, code_lines, open_indent_len, allow_comment_fallback, False):
                        pending_path, pending_status, pending_from_heading, pending_after_skipped, lines_since_marker, allow_comment_fallback = None, "", False, False, 0, True
                elif pending_path:
                    pending_from_heading, pending_after_skipped, lines_since_marker = False, True, 0
                fence_info_path, skip_current_fence = None, False
            elif not skip_current_fence:
                me = _FENCE_OPEN_RE.match(line)
                if me is not None and me.group(2)[0] == fence_char and len(me.group(2)) >= fence_len and me.group(3).strip() and not (fence_char == "`" and "`" in me.group(3)):
                    embedded_fence_depth += 1
                if lang_family != "none":
                    code_state = _advance_code_state(line, code_state, lang_family)
                code_lines.append(line)

    if in_fence and not skip_current_fence and (pending_path or fence_info_path or allow_comment_fallback) and any(ln.strip() for ln in code_lines):
        _emit_block(blocks, pending_path, pending_status, pending_line, fence_info_path, fence_open_line, fence_lang, code_lines, open_indent_len, allow_comment_fallback, True)
    return blocks


def dedupe_blocks(blocks: List[FileBlock], keep: str = "last") -> Tuple[List[FileBlock], List[Tuple[str, List[int]]]]:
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
    return [deduped[k] for k in order], [(k, seen_lines[k]) for k in order if len(seen_lines[k]) > 1]


# ---------------------------------------------------------------------------
# Stdlib Syntax Validators (Warnings Only)
# ---------------------------------------------------------------------------

def _strip_jsonc(text: str) -> str:
    out: List[str] = []
    i, n, in_str = 0, len(text), False
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        if text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        if text.startswith("/*", i):
            i += 2
            while i < n and not text.startswith("*/", i):
                if text[i] == "\n":
                    out.append("\n")
                i += 1
            i = i + 2 if i < n else n
            continue
        out.append(ch)
        i += 1
    s1 = "".join(out)
    out2: List[str] = []
    i, n, in_str = 0, len(s1), False
    while i < n:
        ch = s1[i]
        if in_str:
            out2.append(ch)
            if ch == "\\" and i + 1 < n:
                out2.append(s1[i + 1])
                i += 2
                continue
            if ch == '"':
                in_str = False
            i += 1
            continue
        if ch == '"':
            in_str = True
            out2.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and s1[j] in (" ", "\t", "\r", "\n"):
                j += 1
            if j < n and s1[j] in ("}", "]"):
                out2.append(" ")
                i += 1
                continue
        out2.append(ch)
        i += 1
    return "".join(out2)


def _is_jsonc_filename(rel_target: str) -> bool:
    norm = strip_dot_slash(rel_target.replace("\\", "/")).lower()
    base = norm.rsplit("/", 1)[-1]
    return base.endswith(".jsonc") or base in _JSONC_EXACT_NAMES or base.startswith(("tsconfig.", "jsconfig.", ".eslintrc", ".prettierrc", ".babelrc")) or (norm.startswith((".vscode/", ".devcontainer/")) and base.endswith(".json"))


def _validate_latex(code: str, ext: str) -> Optional[str]:
    is_cls = ext in {".sty", ".cls", ".dtx", ".ins", ".clo", ".fd", ".ldf", ".lco"}
    has_tpl, has_iffalse = ("{%" in code) or ("{{" in code), bool(re.search(r"\\iffalse\b", code))
    env_stack: List[Tuple[str, int]] = []
    brace_stack: List[int] = []
    verb_env: Optional[str] = None
    saw_dc = saw_bd = saw_ed = False
    for line_no, line in enumerate(code.splitlines(), start=1):
        i, n = 0, len(line)
        while i < n:
            if verb_env is not None:
                m_end = _LATEX_END_RE.search(line, i)
                if not m_end:
                    break
                if m_end.group(1) == verb_env:
                    verb_env = None
                i = m_end.end()
                continue
            ch = line[i]
            if ch == "%":
                break
            if ch == "\\":
                if line.startswith("\\documentclass", i) and (i + 14 >= n or not line[i + 14].isalpha()):
                    saw_dc = True
                    i += 14
                    continue
                mb = _LATEX_BEGIN_RE.match(line, i)
                if mb:
                    env = mb.group(1)
                    if env == "document":
                        saw_bd = True
                    if env in LATEX_VERBATIM_ENVS:
                        verb_env = env
                    elif not is_cls:
                        env_stack.append((env, line_no))
                    i = mb.end()
                    continue
                me = _LATEX_END_RE.match(line, i)
                if me:
                    env = me.group(1)
                    if env == "document":
                        saw_ed = True
                    if not is_cls and not has_iffalse:
                        if env_stack and env_stack[-1][0] == env:
                            env_stack.pop()
                        elif any(e == env for e, _ in env_stack):
                            return f"Mismatched \\end{{{env}}} at line {line_no} (expected \\end{{{env_stack[-1][0]}}})"
                        else:
                            return f"Unexpected \\end{{{env}}} at line {line_no}"
                    i = me.end()
                    continue
                if line.startswith("\\verb", i) and (i + 5 >= n or not line[i + 5].isalpha()):
                    j = i + 5 + (1 if (i + 5 < n and line[i + 5] == "*") else 0)
                    if j < n:
                        end_d = line.find(line[j], j + 1)
                        i = (end_d + 1) if end_d != -1 else n
                        continue
                if line.startswith("\\lstinline", i) and (i + 10 >= n or not line[i + 10].isalpha()):
                    j = i + 10
                    while j < n and line[j] in (" ", "\t"):
                        j += 1
                    if j < n and line[j] == "[":
                        eo = line.find("]", j + 1)
                        j = (eo + 1) if eo != -1 else n
                    while j < n and line[j] in (" ", "\t"):
                        j += 1
                    if j < n:
                        i = _skip_latex_braced_arg(line, j) if line[j] == "{" else ((line.find(line[j], j + 1) + 1) if line.find(line[j], j + 1) != -1 else n)
                        continue
                if (line.startswith("\\url", i) and (i + 4 >= n or not line[i + 4].isalpha())) or (line.startswith("\\href", i) and (i + 5 >= n or not line[i + 5].isalpha())):
                    j = i + (4 if line.startswith("\\url", i) else 5)
                    while j < n and line[j] in (" ", "\t"):
                        j += 1
                    if j < n and line[j] == "{":
                        i = _skip_latex_braced_arg(line, j)
                        continue
                i += 2
                continue
            if not has_tpl and not has_iffalse:
                if ch == "{":
                    brace_stack.append(line_no)
                elif ch == "}":
                    if not brace_stack:
                        return f"Unexpected '}}' at line {line_no}"
                    brace_stack.pop()
            i += 1
    if verb_env is not None:
        return f"Unclosed \\begin{{{verb_env}}}"
    if not has_tpl and not has_iffalse and brace_stack:
        return f"Unclosed '{{' from line {brace_stack[-1]}"
    if not is_cls and not has_iffalse and env_stack:
        return f"Unclosed \\begin{{{env_stack[-1][0]}}} from line {env_stack[-1][1]}"
    if not is_cls and not has_iffalse and saw_dc and saw_bd and not saw_ed:
        return "Missing \\end{document}"
    return None


def _validate_bibtex(code: str) -> Optional[str]:
    bs: List[int] = []
    for line_no, line in enumerate(code.splitlines(), start=1):
        i, n = 0, len(line)
        while i < n:
            ch = line[i]
            if not bs and ch == "%":
                break
            if ch == "\\":
                i += 2
                continue
            if ch == "{":
                bs.append(line_no)
            elif ch == "}":
                if not bs:
                    return f"Unexpected '}}' at line {line_no}"
                bs.pop()
            i += 1
    return f"Unclosed '{{' from line {bs[-1]}" if bs else None


def _validate_html(code: str) -> Optional[str]:
    in_comment, open_tag, i, n, low = False, None, 0, len(code), code.lower()
    while i < n:
        if in_comment:
            ec = low.find("-->", i)
            if ec == -1:
                return "Unclosed HTML comment '<!--'"
            in_comment, i = False, ec + 3
            continue
        if open_tag is not None:
            pat = f"</{open_tag}"
            et = low.find(pat, i)
            if et == -1:
                return f"Unclosed <{open_tag}> tag"
            gt = low.find(">", et + len(pat))
            open_tag, i = None, ((gt + 1) if gt != -1 else n)
            continue
        if low.startswith("<!--", i):
            in_comment, i = True, i + 4
            continue
        for tag in ("script", "style"):
            tl = len(tag) + 1
            if low.startswith(f"<{tag}", i) and (i + tl >= n or low[i + tl] in " \t\r\n/>"):
                gt = low.find(">", i + tl)
                if gt == -1:
                    return f"Unclosed <{tag}> tag"
                if low[gt - 1] != "/":
                    open_tag = tag
                i = gt + 1
                break
        else:
            i += 1
    return None


def validate_block_syntax(code: str, rel_target: str, language: str = "") -> str:
    if not code.strip():
        return ""
    ext = _ext_from_path(rel_target)
    if ext in {".py", ".pyw", ".pyi"}:
        try:
            ast.parse(code, filename=rel_target)
        except SyntaxError as exc:
            return f"Python syntax ({f'line {exc.lineno}: ' if exc.lineno else ''}{exc.msg})"
        return ""
    if ext in {".json", ".jsonc", ".webmanifest", ".avsc", ".ipynb"} or _is_jsonc_filename(rel_target):
        is_jsonc = _is_jsonc_filename(rel_target)
        try:
            payload = _strip_jsonc(code) if is_jsonc else code
            if is_jsonc and not payload.strip():
                return ""
            obj = json.loads(payload)
            if ext == ".ipynb" and (not isinstance(obj, dict) or not isinstance(obj.get("cells"), list)):
                return "Notebook JSON missing top-level 'cells' list"
        except json.JSONDecodeError as exc:
            return f"JSON error (line {exc.lineno}): {exc.msg}"
        return ""
    if ext == ".toml" and tomllib is not None:
        try:
            tomllib.loads(code)
        except Exception as exc:
            return f"TOML error: {exc}"
        return ""
    if ext in {".xml", ".svg", ".xsd", ".xsl", ".xslt", ".plist", ".csproj", ".vbproj", ".fsproj", ".props", ".targets", ".nuspec", ".resx", ".xaml", ".axaml", ".fxml"}:
        if any(t in code for t in ("{%", "{{", "<%", "<?php", "<!ENTITY")):
            return ""
        try:
            ET.fromstring(code)
        except ET.ParseError as exc:
            return f"XML error: {exc}"
        return ""
    if ext in {".tex", ".ltx", ".sty", ".cls", ".dtx", ".ins", ".clo", ".fd", ".ldf", ".lco"}:
        return _validate_latex(code, ext) or ""
    if ext == ".bib":
        return _validate_bibtex(code) or ""
    if ext in {".html", ".htm"}:
        return _validate_html(code) or ""

    strict_map = {".js": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".mts": "js", ".cts": "js", ".css": "css_plain", ".scss": "css", ".less": "css", ".go": "go", ".rs": "rust", ".java": "jvm_tquote", ".zig": "css"}
    preproc_map = {".c": "c_cpp", ".h": "c_cpp", ".cpp": "c_cpp", ".hpp": "c_cpp", ".cc": "c_cpp", ".hh": "c_cpp", ".cxx": "c_cpp", ".hxx": "c_cpp", ".cs": "csharp", ".csx": "csharp"}
    comment_map = {".kt": "jvm_tquote", ".kts": "jvm_tquote", ".scala": "jvm_tquote", ".swift": "jvm_tquote", ".dart": "jvm_tquote"}
    family = strict_map.get(ext)
    check_b = family is not None
    if family is None and ext in preproc_map:
        family = preproc_map[ext]
        check_b = not bool(re.search(r"^\s*#\s*(?:if|ifdef|ifndef|elif|else)\b", code, re.MULTILINE))
    if family is None and ext in comment_map:
        family, check_b = comment_map[ext], False
    if family is not None:
        state: Optional[Tuple[Tuple, ...]] = None
        bstack: Optional[List[Tuple[str, int]]] = [] if check_b else None
        for ln_no, ln in enumerate(code.splitlines(), start=1):
            state, err = _advance_cstyle_state(ln, state, family, bstack, ln_no)
            if err:
                return err
        if state:
            if state[-1][0] == "BLOCK_COMMENT":
                return "Unclosed block comment '/*'"
            if state[-1][0] in {"TMPL", "GO_RAW", "RAW_RUST", "RAW_CPP", "RAW_CSHARP", "VERBATIM_CS", "TQUOTE"}:
                return "Unclosed multiline string/template literal"
        if bstack:
            return f"Unclosed '{bstack[-1][0]}' from line {bstack[-1][1]}"
    return ""


# ---------------------------------------------------------------------------
# Project Scanning, Ecosystems, Smart Path Resolution & Backup/Restore
# ---------------------------------------------------------------------------

@dataclass
class PlannedChange:
    block: FileBlock
    target_path: Path
    rel_target: str
    action: str  # "REPLACE", "CREATE", or "UNCHANGED"
    reason: str
    ambiguous_matches: Tuple[str, ...] = ()
    syntax_warning: str = ""
    included: bool = True
    applied: bool = False
    manually_edited: bool = False
    added_lines: int = 0
    removed_lines: int = 0
    old_text: Optional[str] = None
    old_strict_ok: bool = True


def _looks_like_project_dir_path(d: Path) -> bool:
    markers = {
        "pyproject.toml", "package.json", "requirements.txt", "setup.py",
        "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "build.gradle.kts",
        "CMakeLists.txt", "Gemfile", "composer.json", ".latexmkrc", "latexmkrc",
        ".git", "main.tex",
    }
    try:
        names = {p.name for p in d.iterdir()}
        return bool(names & markers) or any(n.endswith((".tex", ".sln", ".csproj")) for n in names)
    except OSError:
        return False


def _is_ignored_dir(dirname: str, parent_path: Optional[Path] = None) -> bool:
    if dirname in IGNORED_DIRS:
        return True
    low = dirname.lower()
    if low.endswith(".egg-info") or low.startswith(("_minted-", ".minted-")):
        return True
    if dirname == "env":
        if parent_path is None:
            return True
        ep = parent_path / dirname
        return (ep / "pyvenv.cfg").is_file() or (ep / "bin" / "python").exists() or (ep / "Scripts" / "python.exe").exists()
    if dirname == "target" and parent_path is not None:
        return any((parent_path / m).is_file() for m in _JVM_RUST_MARKERS)
    return False


def scan_project_tree(root: Path) -> Tuple[List[Path], List[Path]]:
    files: List[Path] = []
    dirs: List[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dp = Path(dirpath)
        dirnames[:] = [d for d in sorted(dirnames) if not _is_ignored_dir(d, dp)]
        rel_dir = dp.relative_to(root)
        if str(rel_dir) != ".":
            dirs.append(rel_dir)
        for fname in sorted(filenames):
            files.append(rel_dir / fname if str(rel_dir) != "." else Path(fname))
    return files, dirs


def summarize_project_dir(root: Path, max_files: int = 2000) -> Tuple[List[str], int, int, bool]:
    found: Set[str] = set()
    src_count = total_count = 0
    capped = False
    ext_counts: Counter = Counter()
    try:
        top_names = {p.name for p in root.iterdir()}
    except OSError:
        return [], 0, 0, False

    def _markers(names: Set[str]) -> None:
        low = {n.lower() for n in names}
        if low & {"pyproject.toml", "requirements.txt", "setup.py", "setup.cfg", "pipfile", "poetry.lock", "uv.lock", "environment.yml", "conda.yaml", ".python-version"}:
            found.add("Python")
        if (low & {"package.json", "tsconfig.json", "jsconfig.json", "pnpm-lock.yaml", "yarn.lock", "package-lock.json", "bun.lock", "bun.lockb", "angular.json"}) or any(n.startswith(("vite.config.", "next.config.", "nuxt.config.", "svelte.config.", "astro.config.")) for n in low):
            found.add("JS/TS")
        if low & {"latexmkrc", ".latexmkrc", ".chktexrc"}:
            found.add("LaTeX")
        if "cargo.toml" in low:
            found.add("Rust")
        if low & {"go.mod", "go.work"}:
            found.add("Go")
        if low & {"pom.xml", "build.gradle", "build.gradle.kts", "build.sbt"}:
            found.add("Java/JVM")
        if low & {"cmakelists.txt", "meson.build", "conanfile.txt", "conanfile.py"}:
            found.add("C/C++")
        if any(n.endswith((".sln", ".slnx", ".csproj", ".fsproj", ".vbproj")) for n in low):
            found.add(".NET")
        if low & {"gemfile", "rakefile"} or any(n.endswith(".gemspec") for n in low):
            found.add("Ruby")
        if "composer.json" in low:
            found.add("PHP")
        if low & {"package.swift", "podfile"} or any(n.endswith((".xcodeproj", ".xcworkspace")) for n in low):
            found.add("Swift")
        if "pubspec.yaml" in low:
            found.add("Dart/Flutter")
        if "mix.exs" in low:
            found.add("Elixir")
        if "build.zig" in low:
            found.add("Zig")
        if "DESCRIPTION" in names:
            found.add("R")
        if "Project.toml" in names:
            found.add("Julia")
        if any(n.endswith(".tf") for n in low):
            found.add("Terraform")

    _markers(top_names)
    for dirpath, dirnames, filenames in os.walk(root):
        dp = Path(dirpath)
        dirnames[:] = [d for d in sorted(dirnames) if not _is_ignored_dir(d, dp) and not d.startswith(".")]
        if dp != root and len(dp.relative_to(root).parts) == 1:
            _markers(set(filenames))
        for fname in filenames:
            total_count += 1
            low = fname.lower()
            ext = ("." + low.rsplit(".", 1)[1]) if ("." in low[1:]) else ""
            if ext not in _GENERATED_LATEX_EXTS:
                if ext in _SOURCE_EXTS_COUNT:
                    src_count += 1
                ext_counts[ext] += 1
            if total_count >= max_files:
                capped = True
                break
        if capped:
            break

    for label, exts in [
        ("Python", (".py", ".pyw", ".ipynb")), ("JS/TS", (".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".astro")),
        ("LaTeX", (".tex", ".ltx", ".cls", ".sty")), ("Rust", (".rs",)), ("Go", (".go",)),
        ("C/C++", (".c", ".cpp", ".cc", ".hpp")), ("Java/JVM", (".java", ".kt", ".scala")),
        (".NET", (".cs",)), ("Ruby", (".rb",)), ("PHP", (".php",)), ("Swift", (".swift",)), ("Dart/Flutter", (".dart",)),
    ]:
        if label not in found and sum(ext_counts[e] for e in exts) >= 1:
            found.add(label)
    if not found and (ext_counts[".html"] + ext_counts[".css"]) >= 1:
        found.add("Web")
    priority = ["Python", "JS/TS", "LaTeX", "Rust", "Go", "Java/JVM", "C/C++", ".NET", "Ruby", "PHP", "Swift", "Dart/Flutter", "Elixir", "Zig", "R", "Julia", "Terraform", "Web"]
    return [e for e in priority if e in found], src_count, total_count, capped


def _find_main_tex(base_dir: Path, changed_rels: List[str]) -> Optional[Tuple[Path, str]]:
    candidates: List[Path] = []
    seen: Set[Path] = set()
    for rel in changed_rels:
        if rel.lower().endswith(".tex"):
            p = base_dir / rel
            if p.is_file() and p not in seen:
                seen.add(p)
                candidates.append(p)
    for name in ("main.tex", "paper.tex", "thesis.tex", "dissertation.tex", "report.tex", "article.tex", "book.tex"):
        p = base_dir / name
        if p.is_file() and p not in seen:
            seen.add(p)
            candidates.append(p)
    if base_dir.is_dir():
        for p in sorted(base_dir.glob("*.tex")):
            if p not in seen:
                seen.add(p)
                candidates.append(p)
    for p in candidates:
        try:
            head = p.read_text(encoding="utf-8-sig", errors="replace")[:16384]
        except OSError:
            continue
        if re.search(r"^\s*\\documentclass\b", head, re.MULTILINE):
            return p, head
    return None


def suggest_verify_commands(project_root: Path, applied_rels: List[str], forced_subroot: Optional[str] = None) -> List[str]:
    bases: List[Tuple[str, Path]] = []
    if forced_subroot and (project_root / forced_subroot).is_dir():
        bases.append((forced_subroot, project_root / forced_subroot))
    bases.append(("", project_root))
    changed_exts = {_ext_from_path(r) for r in applied_rels}
    changed_names = {strip_dot_slash(r.replace("\\", "/")).rsplit("/", 1)[-1].lower() for r in applied_rels}
    prioritized: List[Tuple[int, str]] = []
    seen: Set[str] = set()

    def _add(prio: int, prefix: str, cmd: str) -> None:
        full = f"cd {prefix} && {cmd}" if prefix else cmd
        if full not in seen:
            seen.add(full)
            prioritized.append((prio, full))

    for prefix, base in bases:
        pkg_json = base / "package.json"
        if pkg_json.is_file():
            jp = 1 if (changed_exts & {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro", ".css", ".scss"} or "package.json" in changed_names) else 5
            pm = "pnpm" if (base / "pnpm-lock.yaml").is_file() else ("yarn" if (base / "yarn.lock").is_file() else ("bun" if ((base / "bun.lock").is_file() or (base / "bun.lockb").is_file()) else "npm"))
            rp = f"{pm} run" if pm in {"npm", "bun"} else pm
            if "package.json" in changed_names:
                _add(jp, prefix, f"{pm} install")
            try:
                scripts = json.loads(pkg_json.read_text(encoding="utf-8-sig", errors="replace")).get("scripts", {})
                if isinstance(scripts, dict):
                    for key in ("typecheck", "build", "lint", "test"):
                        if key in scripts:
                            _add(jp, prefix, f"{rp} {key}")
            except Exception:
                pass
        if any((base / m).exists() for m in ("pyproject.toml", "pytest.ini", "setup.py", "requirements.txt", "conftest.py")) or (changed_exts & {".py", ".pyi"}):
            pp_prio = 1 if (changed_exts & {".py", ".pyw", ".pyi"} or "pyproject.toml" in changed_names) else 5
            ppt = ""
            if (base / "pyproject.toml").is_file():
                try:
                    ppt = (base / "pyproject.toml").read_text(encoding="utf-8-sig", errors="replace")
                except OSError:
                    pass
            if (base / "pytest.ini").is_file() or (base / "conftest.py").is_file() or (base / "tests").is_dir() or "[tool.pytest" in ppt:
                _add(pp_prio, prefix, "pytest")
            if "[tool.ruff" in ppt or (base / "ruff.toml").is_file():
                _add(pp_prio + 1, prefix, "ruff check .")
        if (changed_exts & {".tex", ".ltx", ".bib", ".cls", ".sty"}) or (base / ".latexmkrc").is_file() or (base / "latexmkrc").is_file():
            tp = 0 if (changed_exts & {".tex", ".ltx", ".bib", ".cls", ".sty"}) else 6
            rel_sub = [r[len(prefix) + 1 :] for r in applied_rels if r.startswith(prefix + "/")] if prefix else applied_rels
            ft = _find_main_tex(base, rel_sub)
            if ft is not None:
                tex_path, head = ft
                if (base / ".latexmkrc").is_file() or (base / "latexmkrc").is_file():
                    _add(tp, prefix, f"latexmk {tex_path.name}")
                elif "fontspec" in head:
                    _add(tp, prefix, f"latexmk -lualatex {tex_path.name}")
                else:
                    _add(tp, prefix, f"latexmk -pdf {tex_path.name}")
                if "biblatex" in head or "\\addbibresource" in head:
                    _add(tp + 2, prefix, f"biber {tex_path.stem}")
                elif "\\bibliography{" in head:
                    _add(tp + 2, prefix, f"bibtex {tex_path.stem}")
        if (base / "Cargo.toml").is_file():
            rp = 1 if (".rs" in changed_exts or "cargo.toml" in changed_names) else 6
            _add(rp, prefix, "cargo check")
            _add(rp + 1, prefix, "cargo test")
        if (base / "go.mod").is_file():
            _add(1 if (".go" in changed_exts or "go.mod" in changed_names) else 6, prefix, "go test ./...")
        if (base / "CMakeLists.txt").is_file():
            _add(1 if (changed_exts & {".c", ".h", ".cpp", ".hpp"}) else 7, prefix, "cmake --build build")
        elif (base / "Makefile").is_file() and not prioritized:
            _add(6, prefix, "make")
        if any(base.glob("*.sln")) or any(base.glob("*.csproj")):
            _add(1 if (changed_exts & {".cs", ".fs", ".csproj", ".sln"}) else 7, prefix, "dotnet build")
        if (base / "pom.xml").is_file():
            _add(1 if (changed_exts & {".java", ".kt"}) else 7, prefix, "mvn test")
        elif (base / "gradlew").is_file():
            _add(1 if (changed_exts & {".java", ".kt", ".kts"}) else 7, prefix, "./gradlew build")
        if (base / "Gemfile").is_file():
            _add(1 if ".rb" in changed_exts else 7, prefix, "bundle exec rspec" if (base / "spec").is_dir() else "bundle exec rake")
        if (base / "composer.json").is_file():
            _add(1 if ".php" in changed_exts else 7, prefix, "composer test")
        if (base / "pubspec.yaml").is_file():
            _add(1 if ".dart" in changed_exts else 7, prefix, "dart analyze")
        if (base / "mix.exs").is_file():
            _add(1 if (changed_exts & {".ex", ".exs"}) else 7, prefix, "mix test")
        if (base / "build.zig").is_file():
            _add(1 if ".zig" in changed_exts else 7, prefix, "zig build test")

    prioritized.sort(key=lambda item: item[0])
    return [c for _, c in prioritized[:4]]


def _clean_rel_parts(raw_path: str) -> str:
    p = strip_dot_slash(raw_path.replace("\\", "/")).lstrip("/")
    parts = [part for part in p.split("/") if part not in ("", ".")]
    if ".." in parts:
        raise ValueError(f"Unsafe relative path with '..': {raw_path}")
    return "/".join(parts)


def _should_strip_wrapper_prefix(blocks: List[FileBlock], project_root: Path) -> bool:
    rn = project_root.name
    if not rn or (project_root / rn).is_dir():
        return False
    cleaned = []
    for b in blocks:
        try:
            cp = _clean_rel_parts(b.raw_path)
            if cp:
                cleaned.append(cp)
        except ValueError:
            continue
    return len(cleaned) >= 2 and all(cp.startswith(rn + "/") for cp in cleaned)


def normalize_rel_path(raw_path: str, project_root: Path, allow_wrapper_strip: bool = False) -> str:
    p = _clean_rel_parts(raw_path)
    rn = project_root.name
    if rn and p.startswith(rn + "/"):
        rem = p[len(rn) + 1 :]
        if rem and not (project_root / p).exists() and (allow_wrapper_strip or (project_root / rem).exists()):
            p = rem
    return p


def _is_root_config_or_top_dir(norm: str, dominant_prefix: str) -> bool:
    low = norm.lower()
    if "/" in low:
        return low.split("/", 1)[0] in _ROOT_ONLY_TOP_DIRS
    if low in _ROOT_CONFIG_EXACT_CI or low.startswith(_ROOT_CONFIG_PREFIXES_CI):
        return True
    return dominant_prefix.lower().rsplit("/", 1)[-1] in _LATEX_SECTION_SUBROOTS and low in _LATEX_ROOT_DOC_NAMES


def detect_dominant_subroot(blocks: List[FileBlock], existing_files: List[Path], project_root: Path, allow_wrapper_strip: bool = False) -> str:
    prefix_counts: Counter = Counter()
    existing_posix = [f.as_posix() for f in existing_files]
    for b in blocks:
        try:
            norm = normalize_rel_path(b.raw_path, project_root, allow_wrapper_strip=allow_wrapper_strip)
        except ValueError:
            continue
        if not norm:
            continue
        if (project_root / norm).is_file():
            prefix_counts[""] += 1
            continue
        matches = [ef for ef in existing_posix if ef == norm or ef.endswith("/" + norm)]
        if len(matches) == 1:
            m = matches[0]
            prefix_counts["" if m == norm else m[: len(m) - len(norm) - 1]] += 1
    if not prefix_counts:
        return ""
    mc = prefix_counts.most_common(2)
    return mc[0][0] if (mc[0][0] and mc[0][1] >= 2 and (len(mc) == 1 or mc[0][1] > mc[1][1])) else ""


def _safe_target(project_root: Path, rel_path: str) -> Path:
    rr = project_root.resolve()
    t = (rr / rel_path).resolve()
    t.relative_to(rr)
    return t


def _extract_subroot_from_match(matched_rel: str, suffix: str) -> str:
    return matched_rel[: len(matched_rel) - len(suffix) - 1] if matched_rel.endswith("/" + suffix) else ""


def _collect_subroot_options(norm_entries: List[str], existing_posix: List[str], existing_dir_posix: List[str], project_root: Path, dominant_prefix: str) -> List[Tuple[str, int, int]]:
    es, eds = set(existing_posix), set(existing_dir_posix)
    cands: Set[str] = set()
    for norm in norm_entries:
        if (project_root / norm).is_file():
            continue
        matches = [ef for ef in existing_posix if ef == norm or ef.endswith("/" + norm)]
        if len(matches) > 1 and not (dominant_prefix and f"{dominant_prefix}/{norm}" in matches):
            for m in matches:
                sr = _extract_subroot_from_match(m, norm)
                if sr:
                    cands.add(sr)
        elif not matches:
            np = Path(norm).parent.as_posix()
            if np != "." and not (project_root / np).is_dir() and not (dominant_prefix and (project_root / dominant_prefix / np).is_dir()):
                dm = [ed for ed in existing_dir_posix if ed == np or ed.endswith("/" + np)]
                if len(dm) > 1:
                    for ed in dm:
                        sr = _extract_subroot_from_match(ed, np)
                        if sr:
                            cands.add(sr)
                elif not dm and "/" in np:
                    ts = np.split("/")[0]
                    tm = [ed for ed in existing_dir_posix if ed == ts or ed.endswith("/" + ts)]
                    if len(tm) > 1:
                        for ed in tm:
                            sr = _extract_subroot_from_match(ed, ts)
                            if sr:
                                cands.add(sr)
    scored = []
    for sr in cands:
        fh = sum(1 for norm in norm_entries if f"{sr}/{norm}" in es)
        dh = sum(1 for norm in norm_entries if (sr if Path(norm).parent.as_posix() == "." else f"{sr}/{Path(norm).parent.as_posix()}") in eds)
        if fh > 0 or dh > 0:
            scored.append((sr, fh, dh))
    scored.sort(key=lambda item: (-item[1], -item[2], len(item[0]), item[0]))
    return scored


def _format_ambiguous_reason(matches: List[str]) -> str:
    dirs: List[str] = []
    for m in matches:
        d = (m.rsplit("/", 1)[0] + "/") if "/" in m else "./"
        if d not in dirs:
            dirs.append(d)
    prev = ", ".join(dirs[:3]) + (f" +{len(dirs) - 3}" if len(dirs) > 3 else "")
    return f"Ambiguous ({len(matches)} matches: {prev})"


def _read_disk_text(target_path: Path) -> Tuple[Optional[str], bool]:
    if not target_path.is_file():
        return None, True
    try:
        raw = target_path.read_bytes()
    except OSError:
        return None, False
    try:
        return raw.decode("utf-8-sig", errors="strict").replace("\r\n", "\n").replace("\r", "\n"), True
    except UnicodeDecodeError:
        return raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n"), False


def _compute_line_stats(old_text: Optional[str], new_code: str) -> Tuple[int, int]:
    old_lines = old_text.splitlines() if old_text is not None else []
    new_lines = new_code.splitlines()
    if old_text is None:
        return len(new_lines), 0
    if len(old_text) + len(new_code) > 600_000:
        return max(0, len(new_lines) - len(old_lines)), max(0, len(old_lines) - len(new_lines))
    sm = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=(len(old_lines) + len(new_lines) > 4000))
    added = removed = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "insert":
            added += j2 - j1
        elif tag == "delete":
            removed += i2 - i1
        elif tag == "replace":
            removed += i2 - i1
            added += j2 - j1
    return added, removed


def _make_plan(
    block: FileBlock, target_path: Path, rel_target: str, action: str, reason: str,
    ambiguous_matches: Tuple[str, ...] = (), include_unchanged: bool = False,
) -> PlannedChange:
    src_note = " [fence meta]" if block.source_kind == "fence_info" else (" [header comment]" if block.source_kind == "comment" else "")
    included, added, removed = True, 0, 0
    old_text: Optional[str] = None
    strict_ok = True
    if action == "REPLACE":
        old_text, strict_ok = _read_disk_text(target_path)
        if strict_ok and old_text == block.code.replace("\r\n", "\n").replace("\r", "\n"):
            action, reason, included = "UNCHANGED", "Identical to disk" + src_note, include_unchanged
        else:
            reason = reason + src_note
            added, removed = _compute_line_stats(old_text, block.code)
    else:
        reason = reason + src_note
        added = len(block.code.splitlines())

    return PlannedChange(
        block=block, target_path=target_path, rel_target=rel_target, action=action,
        reason=reason, ambiguous_matches=ambiguous_matches,
        syntax_warning=validate_block_syntax(block.code, rel_target, block.language),
        included=included, applied=False, manually_edited=False,
        added_lines=added, removed_lines=removed, old_text=old_text, old_strict_ok=strict_ok,
    )


def resolve_changes(
    blocks: List[FileBlock], project_root: Path, use_smart_mapping: bool = True,
    keep_duplicates: str = "last", forced_subroot: Optional[str] = None,
    include_unchanged: bool = False,
) -> Tuple[List[PlannedChange], str, List[Tuple[str, List[str]]], List[Tuple[str, int, int]]]:
    existing_files, existing_dirs = scan_project_tree(project_root)
    existing_posix = [f.as_posix() for f in existing_files]
    existing_dir_posix = [d.as_posix() for d in existing_dirs]
    allow_ws = _should_strip_wrapper_prefix(blocks, project_root)
    dominant_prefix = detect_dominant_subroot(blocks, existing_files, project_root, allow_ws) if use_smart_mapping else ""

    prepared = []
    for b in blocks:
        try:
            norm = normalize_rel_path(b.raw_path, project_root, allow_ws)
            if not norm or norm == ".":
                continue
            dt = _safe_target(project_root, norm)
        except ValueError:
            continue
        prepared.append((b, norm, dt))

    subroot_options = _collect_subroot_options([n for _, n, _ in prepared], existing_posix, existing_dir_posix, project_root, dominant_prefix) if use_smart_mapping else []
    clean_forced = forced_subroot.strip("/") if forced_subroot else ""

    plans: List[PlannedChange] = []
    for b, norm, direct_target in prepared:
        if use_smart_mapping and clean_forced:
            prefixed = f"{clean_forced}/{norm}"
            pfx_exists = (project_root / prefixed).is_file()
            np = Path(norm).parent.as_posix()
            pp = Path(prefixed).parent.as_posix()
            if not pfx_exists and direct_target.is_file():
                plans.append(_make_plan(b, direct_target, norm, "REPLACE", "Exact path match at root", include_unchanged=include_unchanged))
                continue
            if norm.startswith(clean_forced + "/") and not pfx_exists and not (pp != "." and (project_root / pp).is_dir()) and not (project_root / clean_forced / clean_forced).is_dir():
                cand = norm
            elif not pfx_exists and np != "." and (project_root / np).is_dir() and not (pp != "." and (project_root / pp).is_dir()):
                cand = norm
            else:
                cand = prefixed
            try:
                tp = _safe_target(project_root, cand)
            except ValueError:
                continue
            act = "REPLACE" if tp.is_file() else "CREATE"
            rsn = f"Matched existing dir ({np}/)" if (cand == norm and not norm.startswith(clean_forced + "/")) else (f"Selected subtree ({clean_forced}/)" if act == "REPLACE" else f"New file in subtree ({clean_forced}/)")
            plans.append(_make_plan(b, tp, cand, act, rsn, include_unchanged=include_unchanged))
            continue

        if direct_target.is_file():
            plans.append(_make_plan(b, direct_target, norm, "REPLACE", "Exact path match", include_unchanged=include_unchanged))
            continue

        if use_smart_mapping:
            matches = [ef for ef in existing_posix if ef == norm or ef.endswith("/" + norm)]
            if len(matches) == 1:
                mr = matches[0]
                plans.append(_make_plan(b, _safe_target(project_root, mr), mr, "REPLACE", f"Matched existing ({mr})", include_unchanged=include_unchanged))
                continue
            if len(matches) > 1:
                if dominant_prefix and f"{dominant_prefix}/{norm}" in matches:
                    mr = f"{dominant_prefix}/{norm}"
                    plans.append(_make_plan(b, _safe_target(project_root, mr), mr, "REPLACE", f"Mapped to package root ({dominant_prefix}/)", include_unchanged=include_unchanged))
                    continue
                plans.append(_make_plan(b, direct_target, norm, "CREATE", _format_ambiguous_reason(matches), tuple(matches), include_unchanged))
                continue

            np = Path(norm).parent.as_posix()
            if dominant_prefix and (np == "." or (project_root / dominant_prefix / np).is_dir()) and not _is_root_config_or_top_dir(norm, dominant_prefix):
                cr = f"{dominant_prefix}/{norm}"
                cp = _safe_target(project_root, cr)
                plans.append(_make_plan(b, cp, cr, "REPLACE" if cp.is_file() else "CREATE", f"Mapped to package root ({dominant_prefix}/)", include_unchanged=include_unchanged))
                continue

            if np != ".":
                if (project_root / np).is_dir():
                    plans.append(_make_plan(b, direct_target, norm, "CREATE", f"Matched existing dir ({np}/)", include_unchanged=include_unchanged))
                    continue
                dm = [ed for ed in existing_dir_posix if ed == np or ed.endswith("/" + np)]
                if not dm and "/" in np:
                    ts = np.split("/")[0]
                    tm = [ed for ed in existing_dir_posix if ed == ts or ed.endswith("/" + ts)]
                    if len(tm) == 1:
                        bs = tm[0][: -len(ts)].rstrip("/")
                        cr = f"{bs}/{norm}" if bs else norm
                        plans.append(_make_plan(b, _safe_target(project_root, cr), cr, "CREATE", f"Matched parent tree ({tm[0]}/)", include_unchanged=include_unchanged))
                        continue
                    if len(tm) > 1 and not dominant_prefix:
                        amb = [f"{ed}/..." for ed in tm]
                        plans.append(_make_plan(b, direct_target, norm, "CREATE", _format_ambiguous_reason(amb), tuple(amb), include_unchanged))
                        continue
                elif len(dm) == 1:
                    pfx = dm[0][: len(dm[0]) - len(np)].rstrip("/")
                    cr = f"{pfx}/{norm}" if pfx else norm
                    plans.append(_make_plan(b, _safe_target(project_root, cr), cr, "CREATE", f"Matched existing dir ({dm[0]}/)", include_unchanged=include_unchanged))
                    continue
                elif len(dm) > 1 and not dominant_prefix:
                    amb = [f"{ed}/" for ed in dm]
                    plans.append(_make_plan(b, direct_target, norm, "CREATE", _format_ambiguous_reason(amb), tuple(amb), include_unchanged))
                    continue

            if dominant_prefix and not _is_root_config_or_top_dir(norm, dominant_prefix):
                cr = f"{dominant_prefix}/{norm}"
                cp = _safe_target(project_root, cr)
                plans.append(_make_plan(b, cp, cr, "REPLACE" if cp.is_file() else "CREATE", f"Mapped to package root ({dominant_prefix}/)", include_unchanged=include_unchanged))
                continue

        plans.append(_make_plan(b, direct_target, norm, "CREATE", "New file at root", include_unchanged=include_unchanged))

    deduped: Dict[Path, PlannedChange] = {}
    order: List[Path] = []
    sources: Dict[Path, List[str]] = {}
    for p in plans:
        key = p.target_path.resolve()
        sources.setdefault(key, []).append(p.block.raw_path)
        if key not in deduped:
            order.append(key)
            deduped[key] = p
        elif keep_duplicates == "last":
            deduped[key] = p

    collisions = [(deduped[k].rel_target, sources[k]) for k in order if len(sources[k]) > 1]
    return [deduped[k] for k in order], (clean_forced if (use_smart_mapping and clean_forced) else dominant_prefix), collisions, subroot_options


def _detect_bytes_newline(data: bytes) -> Optional[str]:
    crlf = data.count(b"\r\n")
    lf = data.count(b"\n") - crlf
    if crlf > lf:
        return "\r\n"
    if lf > 0:
        return "\n"
    return "\r" if (data.count(b"\r") - crlf) > 0 else None


def _infer_project_default_newline(plans: List[PlannedChange], project_root: Path) -> str:
    crlf = lf = checked = 0

    def _vote(path: Path) -> None:
        nonlocal crlf, lf, checked
        try:
            nl = _detect_bytes_newline(path.read_bytes()[:65536])
        except OSError:
            return
        if nl == "\r\n":
            crlf += 1
            checked += 1
        elif nl == "\n":
            lf += 1
            checked += 1

    for p in plans:
        if p.target_path.is_file() and p.target_path.suffix.lower() not in {".bat", ".cmd"}:
            _vote(p.target_path)
            if checked >= 10:
                break
    if checked == 0 and project_root.is_dir():
        for dp, dns, fns in os.walk(project_root):
            dpp = Path(dp)
            dns[:] = [d for d in sorted(dns) if not _is_ignored_dir(d, dpp)]
            for fn in sorted(fns):
                fp = dpp / fn
                if fp.suffix.lower() in KNOWN_FILE_EXTS and fp.suffix.lower() not in {".bat", ".cmd"}:
                    _vote(fp)
                    if checked >= 10:
                        break
            if checked >= 10:
                break
    return "\r\n" if crlf > lf else "\n"


def _detect_target_write_format(target_path: Path, default_newline: str) -> Tuple[str, str]:
    if target_path.is_file():
        try:
            data = target_path.read_bytes()
            enc = "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"
            nl = _detect_bytes_newline(data)
            if nl is not None:
                return enc, nl
            return enc, ("\r\n" if target_path.suffix.lower() in {".bat", ".cmd"} else default_newline)
        except OSError:
            pass
    return "utf-8", ("\r\n" if target_path.suffix.lower() in {".bat", ".cmd"} else default_newline)


def apply_selected_plans(
    plans: List[PlannedChange], project_root: Path, create_backup: bool = True, source_doc: str = "",
) -> Tuple[int, int, Optional[Path], List[str], List[str]]:
    if not plans:
        return 0, 0, None, [], []
    replaced = created = 0
    errors: List[str] = []
    backed_up_rels: List[str] = []
    created_rels: List[str] = []
    applied_rels: List[str] = []
    default_nl = _infer_project_default_newline(plans, project_root)

    backup_dir: Optional[Path] = None
    if create_backup:
        backups_root = project_root / ".apply_backups"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = 0
        while True:
            cand = backups_root / (stamp if suffix == 0 else f"{stamp}_{suffix:02d}")
            try:
                cand.mkdir(parents=True, exist_ok=False)
                backup_dir = cand
                break
            except FileExistsError:
                suffix += 1

    for p in plans:
        try:
            is_existing = p.target_path.is_file()
            enc, nl = _detect_target_write_format(p.target_path, default_nl)
            if is_existing:
                if backup_dir is not None:
                    bd = backup_dir / p.rel_target
                    bd.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p.target_path, bd)
                    backed_up_rels.append(p.rel_target)
                with p.target_path.open("w", encoding=enc, newline=nl) as f:
                    f.write(p.block.code)
                replaced += 1
            else:
                p.target_path.parent.mkdir(parents=True, exist_ok=True)
                with p.target_path.open("w", encoding=enc, newline=nl) as f:
                    f.write(p.block.code)
                if os.name != "nt" and p.block.code.startswith("#!") and p.target_path.suffix.lower() in {"", ".sh", ".bash", ".zsh", ".fish", ".py", ".rb", ".pl"}:
                    try:
                        cm = p.target_path.stat().st_mode
                        os.chmod(p.target_path, cm | ((cm & 0o444) >> 2))
                    except OSError:
                        pass
                created += 1
                created_rels.append(p.rel_target)
            applied_rels.append(p.rel_target)
            p.applied = True
            p.manually_edited = False
            p.action = "UNCHANGED"
            p.included = False
            p.added_lines = 0
            p.removed_lines = 0
            p.old_text = p.block.code.replace("\r\n", "\n").replace("\r", "\n")
            p.old_strict_ok = True
            p.reason = "Applied ✓"
        except Exception as exc:
            errors.append(f"{p.rel_target}: {exc}")

    if backup_dir is not None:
        manifest = {"created_at": datetime.now().isoformat(timespec="seconds"), "source_doc": source_doc, "replaced": backed_up_rels, "created": created_rels}
        try:
            (backup_dir / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        except OSError as exc:
            errors.append(f"_manifest.json: {exc}")

    return replaced, created, backup_dir, errors, applied_rels


def list_backups(project_root: Path) -> List[Tuple[Path, Dict]]:
    br = project_root / ".apply_backups"
    if not br.is_dir():
        return []
    entries: List[Tuple[Path, Dict]] = []
    for child in sorted(br.iterdir(), key=lambda p: p.name, reverse=True):
        if not child.is_dir():
            continue
        mp = child / "_manifest.json"
        if mp.is_file():
            try:
                raw = json.loads(mp.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    entries.append((child, {
                        "created_at": str(raw.get("created_at", child.name)),
                        "source_doc": str(raw.get("source_doc", "")),
                        "replaced": [x for x in raw.get("replaced", []) if isinstance(x, str)],
                        "created": [x for x in raw.get("created", []) if isinstance(x, str)],
                    }))
                    continue
            except Exception:
                pass
        rep_files = [(Path(dp) / fn).relative_to(child).as_posix() for dp, _, fns in os.walk(child) for fn in sorted(fns) if fn != "_manifest.json"]
        entries.append((child, {"created_at": child.name, "source_doc": "", "replaced": rep_files, "created": []}))
    return entries


def restore_backup(project_root: Path, backup_dir: Path, manifest: Dict, remove_created: bool = False) -> Tuple[int, int, List[str]]:
    restored = removed = 0
    errors: List[str] = []
    rr = project_root.resolve()
    for rel in manifest.get("replaced", []):
        try:
            bf, df = _safe_target(backup_dir, rel), _safe_target(project_root, rel)
            if not bf.is_file():
                errors.append(f"{rel}: backup copy missing")
                continue
            df.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bf, df)
            restored += 1
        except Exception as exc:
            errors.append(f"restore {rel}: {exc}")
    if remove_created:
        for rel in manifest.get("created", []):
            try:
                target = _safe_target(project_root, rel)
                if target.is_file() or target.is_symlink():
                    target.unlink()
                    removed += 1
                    par = target.parent
                    while par != rr:
                        try:
                            par.rmdir()
                            par = par.parent
                        except OSError:
                            break
            except Exception as exc:
                errors.append(f"remove {rel}: {exc}")
    return restored, removed, errors


# ---------------------------------------------------------------------------
# Multi-Language Syntax Highlighter & Diff Row Builder
# ---------------------------------------------------------------------------

_SYN_PATTERNS: Dict[str, re.Pattern] = {
    "python": re.compile(
        r'(?P<COM>#[^\n]*)'
        r'|(?P<STR>(?:[rRuUbBfF]{0,2})(?:"""(?:\\.|[^\\])*?"""|\'\'\'(?:\\.|[^\\])*?\'\'\'|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'))'
        r'|(?P<ATTR>@[A-Za-z_][A-Za-z0-9_.]*)'
        r'|(?P<KW>\b(?:def|class|import|from|return|async|await|if|elif|else|for|while|try|except|finally|with|as|yield|lambda|pass|break|continue|raise|True|False|None|and|or|not|in|is|global|nonlocal|del|assert|match|case|type)\b)'
        r'|(?P<NUM>\b(?:0[xXbBoO][0-9a-fA-F_]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\b)'
    ),
    "js": re.compile(
        r'(?P<COM>//[^\n]*|/\*.*?\*/)'
        r'|(?P<STR>`(?:\\.|[^`\\])*`|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
        r'|(?P<KW>\b(?:import|export|default|from|const|let|var|function|return|async|await|if|else|for|while|do|switch|case|break|continue|try|catch|finally|throw|new|class|extends|implements|interface|type|enum|readonly|public|private|protected|static|true|false|null|undefined|typeof|instanceof|in|of|this|super|void|as|satisfies)\b)'
        r'|(?P<ATTR>@[A-Za-z_][A-Za-z0-9_]*)'
        r'|(?P<NUM>\b(?:0[xXbBoO][0-9a-fA-F_]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?n?)\b)'
        r'|(?P<TYPE></?[A-Za-z][A-Za-z0-9.-]*/?>)'
    ),
    "latex": re.compile(
        r'(?P<COM>(?<!\\)%[^\n]*)'
        r'|(?P<FN>\\[A-Za-z@]+\*?)'
        r'|(?P<ATTR>\$\$?|\&)'
        r'|(?P<NUM>\b\d+(?:\.\d+)?(?:pt|em|ex|cm|mm|in|bp|px)?\b)'
    ),
    "c_like": re.compile(
        r'(?P<COM>//[^\n]*|/\*.*?\*/)'
        r'|(?P<STR>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
        r'|(?P<ATTR>^\s*#\s*[A-Za-z_]+|@[\w.]+|#\[[^\]]*\])'
        r'|(?P<KW>\b(?:fn|pub|let|mut|const|struct|enum|impl|trait|use|mod|match|where|async|await|func|package|import|var|type|chan|go|defer|select|range|int|char|void|bool|float|double|long|short|unsigned|signed|auto|return|if|else|for|while|do|switch|case|break|continue|class|public|private|protected|static|final|virtual|override|namespace|using|new|delete|try|catch|finally|throw|throws|true|false|null|nullptr|nil|self|Self|this|super|sizeof|typedef|template|typename|extern)\b)'
        r'|(?P<NUM>\b(?:0[xXbBoO][0-9a-fA-F_]+|\d+(?:\.\d+)?(?:[eE][+-]?\d+)?[uUlLfF]*)\b)'
    ),
    "markup": re.compile(
        r'(?P<COM><!--.*?-->)'
        r'|(?P<STR>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
        r'|(?P<TYPE></?[A-Za-z][A-Za-z0-9:._-]*|/?>)'
        r'|(?P<FN>^\s*#{1,6}\s+.*)'
    ),
    "style": re.compile(
        r'(?P<COM>/\*.*?\*/)'
        r'|(?P<STR>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
        r'|(?P<ATTR>@[A-Za-z-]+|#[0-9a-fA-F]{3,8}\b)'
        r'|(?P<FN>\b[a-z-]+(?=\s*:))'
        r'|(?P<NUM>\b\d+(?:\.\d+)?(?:px|rem|em|vh|vw|%|s|ms|deg|fr)?\b)'
    ),
    "data": re.compile(
        r'(?P<COM>(?:#|//)[^\n]*)'
        r'|(?P<STR>"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')'
        r'|(?P<TYPE>^\s*\[[^\]]+\])'
        r'|(?P<KW>\b(?:true|false|null|True|False|None|yes|no)\b)'
        r'|(?P<FN>\b[A-Za-z0-9_.-]+(?=\s*[:=]))'
        r'|(?P<NUM>-?\b\d+(?:\.\d+)?\b)'
    ),
    "sql": re.compile(
        r'(?P<COM>--[^\n]*|/\*.*?\*/)'
        r"|(?P<STR>'(?:''|[^'])*')"
        r'|(?P<KW>\b(?:SELECT|FROM|WHERE|INSERT|INTO|VALUES|UPDATE|SET|DELETE|CREATE|TABLE|ALTER|DROP|INDEX|JOIN|INNER|LEFT|RIGHT|OUTER|ON|AS|AND|OR|NOT|NULL|PRIMARY|KEY|FOREIGN|REFERENCES|DEFAULT|UNIQUE|ORDER|BY|GROUP|HAVING|LIMIT|OFFSET|DISTINCT|UNION|ALL|BEGIN|COMMIT|ROLLBACK|EXISTS|IF|CASCADE|CONSTRAINT|INT|INTEGER|TEXT|VARCHAR|BOOLEAN|TIMESTAMP|SERIAL|BIGINT|NUMERIC|JSONB?)\b)'
        r'|(?P<NUM>\b\d+(?:\.\d+)?\b)',
        re.IGNORECASE,
    ),
    "shell": re.compile(
        r'(?P<COM>#[^\n]*)'
        r'|(?P<STR>"(?:\\.|[^"\\])*"|\'[^\']*\')'
        r'|(?P<ATTR>\$\{?[A-Za-z_0-9@#?*!]+\}?)'
        r'|(?P<KW>\b(?:if|then|else|elif|fi|for|while|do|done|case|esac|in|function|return|exit|export|local|readonly|set|source|echo|cd|ls|mkdir|rm|cp|mv|cat|grep|sed|awk|chmod|sudo)\b)'
    ),
}

_SYN_TAG_MAP = {"COM": "syn_com", "STR": "syn_str", "KW": "syn_kw", "NUM": "syn_num", "FN": "syn_fn", "TYPE": "syn_type", "ATTR": "syn_attr"}


def _syntax_family_for_path(rel_target: str) -> Optional[str]:
    ext = _ext_from_path(rel_target)
    base = strip_dot_slash(rel_target.replace("\\", "/")).rsplit("/", 1)[-1].lower()
    if ext in {".py", ".pyw", ".pyi", ".pyx", ".sage", ".mojo"} or base in {"snakefile", "sconstruct"}:
        return "python"
    if ext in {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"}:
        return "js"
    if ext in {".tex", ".ltx", ".bib", ".cls", ".sty", ".dtx", ".ins", ".tikz", ".pgf", ".rnw"}:
        return "latex"
    if ext in {".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx", ".cs", ".java", ".kt", ".kts", ".scala", ".go", ".rs", ".swift", ".dart", ".zig", ".php", ".sol", ".cu", ".cuh", ".m", ".mm"}:
        return "c_like"
    if ext in {".html", ".htm", ".xml", ".svg", ".vue", ".svelte", ".astro", ".md", ".markdown", ".mdx", ".csproj", ".xaml", ".plist", ".fxml"}:
        return "markup"
    if ext in {".css", ".scss", ".sass", ".less", ".styl", ".pcss", ".postcss"}:
        return "style"
    if ext in {".json", ".jsonc", ".json5", ".toml", ".yaml", ".yml", ".ini", ".cfg", ".conf", ".env", ".properties"} or base.startswith(".env"):
        return "data"
    if ext in {".sql", ".psql", ".plsql", ".tsql", ".mysql"}:
        return "sql"
    if ext in {".sh", ".bash", ".zsh", ".fish", ".ksh", ".ps1"} or base in {"dockerfile", "makefile", "gnumakefile", "justfile"}:
        return "shell"
    return None


def _compute_syntax_spans(line: str, syn_family: Optional[str]) -> List[Tuple[str, int, int]]:
    if not syn_family or not line or len(line) > 500:
        return []
    pat = _SYN_PATTERNS.get(syn_family)
    if pat is None:
        return []
    return [(_SYN_TAG_MAP[m.lastgroup], m.start(), m.end()) for m in pat.finditer(line) if m.lastgroup in _SYN_TAG_MAP]


@dataclass
class DiffRow:
    kind: str
    old_no: Optional[int]
    old_txt: str
    old_spans: List[Tuple[int, int]]
    new_no: Optional[int]
    new_txt: str
    new_spans: List[Tuple[int, int]]


def _intraline_spans(old_s: str, new_s: str) -> Tuple[List[Tuple[int, int]], List[Tuple[int, int]]]:
    if not old_s or not new_s or len(old_s) + len(new_s) > 800:
        return [], []
    sm = difflib.SequenceMatcher(None, old_s, new_s, autojunk=False)
    if sm.ratio() < 0.35:
        return [], []
    osps: List[Tuple[int, int]] = []
    nsps: List[Tuple[int, int]] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("delete", "replace") and i2 > i1:
            osps.append((i1, i2))
        if tag in ("insert", "replace") and j2 > j1:
            nsps.append((j1, j2))
    return osps, nsps


def _fold_equal_rows(raw_rows: List[DiffRow], ctx: int = 3) -> List[DiffRow]:
    keep = [False] * len(raw_rows)
    for i, r in enumerate(raw_rows):
        if r.kind != "equal":
            for j in range(max(0, i - ctx), min(len(raw_rows), i + ctx + 1)):
                keep[j] = True
    out: List[DiffRow] = []
    i, n = 0, len(raw_rows)
    while i < n:
        if keep[i]:
            out.append(raw_rows[i])
            i += 1
        else:
            j = i
            while j < n and not keep[j]:
                j += 1
            if j - i <= 2:
                out.extend(raw_rows[i:j])
            else:
                lbl = f"⋯  {j - i} unchanged line(s) hidden  ⋯"
                out.append(DiffRow("fold", None, lbl, [], None, lbl, []))
            i = j
    return out


def _build_side_by_side_rows(old_lines: List[str], new_lines: List[str], context_only: bool = False, ctx: int = 3) -> Tuple[List[DiffRow], List[int]]:
    raw: List[DiffRow] = []
    sm = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=(len(old_lines) + len(new_lines) > 4000))
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                raw.append(DiffRow("equal", i1 + k + 1, old_lines[i1 + k], [], j1 + k + 1, new_lines[j1 + k], []))
        elif tag == "delete":
            for k in range(i2 - i1):
                raw.append(DiffRow("delete", i1 + k + 1, old_lines[i1 + k], [], None, "", []))
        elif tag == "insert":
            for k in range(j2 - j1):
                raw.append(DiffRow("insert", None, "", [], j1 + k + 1, new_lines[j1 + k], []))
        elif tag == "replace":
            no, nn = i2 - i1, j2 - j1
            paired = min(no, nn)
            for k in range(paired):
                ol, nl = old_lines[i1 + k], new_lines[j1 + k]
                osps, nsps = _intraline_spans(ol, nl)
                raw.append(DiffRow("replace", i1 + k + 1, ol, osps, j1 + k + 1, nl, nsps))
            for k in range(paired, no):
                raw.append(DiffRow("delete", i1 + k + 1, old_lines[i1 + k], [], None, "", []))
            for k in range(paired, nn):
                raw.append(DiffRow("insert", None, "", [], j1 + k + 1, new_lines[j1 + k], []))
    rows = _fold_equal_rows(raw, ctx=ctx) if (context_only and any(r.kind != "equal" for r in raw)) else raw
    hunks: List[int] = []
    in_h = False
    for idx, r in enumerate(rows):
        chg = r.kind in {"delete", "insert", "replace"}
        if chg and not in_h:
            hunks.append(idx)
            in_h = True
        elif not chg:
            in_h = False
    return rows, hunks


def _build_unified_rows(old_lines: List[str], new_lines: List[str], context_only: bool = False, ctx: int = 3) -> Tuple[List[DiffRow], List[int]]:
    raw: List[DiffRow] = []
    sm = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=(len(old_lines) + len(new_lines) > 4000))
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                raw.append(DiffRow("equal", i1 + k + 1, old_lines[i1 + k], [], j1 + k + 1, new_lines[j1 + k], []))
        elif tag == "delete":
            for k in range(i2 - i1):
                raw.append(DiffRow("delete", i1 + k + 1, old_lines[i1 + k], [], None, "", []))
        elif tag == "insert":
            for k in range(j2 - j1):
                raw.append(DiffRow("insert", None, "", [], j1 + k + 1, new_lines[j1 + k], []))
        elif tag == "replace":
            no, nn = i2 - i1, j2 - j1
            paired = min(no, nn)
            os_list: List[List[Tuple[int, int]]] = []
            ns_list: List[List[Tuple[int, int]]] = []
            for k in range(paired):
                osp, nsp = _intraline_spans(old_lines[i1 + k], new_lines[j1 + k])
                os_list.append(osp)
                ns_list.append(nsp)
            for k in range(no):
                raw.append(DiffRow("delete", i1 + k + 1, old_lines[i1 + k], os_list[k] if k < paired else [], None, "", []))
            for k in range(nn):
                raw.append(DiffRow("insert", None, "", [], j1 + k + 1, new_lines[j1 + k], ns_list[k] if k < paired else []))
    rows = _fold_equal_rows(raw, ctx=ctx) if (context_only and any(r.kind != "equal" for r in raw)) else raw
    hunks: List[int] = []
    in_h = False
    for idx, r in enumerate(rows):
        chg = r.kind in {"delete", "insert"}
        if chg and not in_h:
            hunks.append(idx)
            in_h = True
        elif not chg:
            in_h = False
    return rows, hunks


def _append_line_tag_run(grouped: Dict[str, List[str]], tag: str, line_idx: int) -> None:
    lst = grouped.setdefault(tag, [])
    start_s, end_s = f"{line_idx}.0", f"{line_idx + 1}.0"
    if lst and lst[-1] == start_s:
        lst[-1] = end_s
    else:
        lst.append(start_s)
        lst.append(end_s)


def _apply_grouped_tags(w: tk.Text, content: str, grouped: Dict[str, List[str]]) -> None:
    w.configure(state="normal")
    w.delete("1.0", "end")
    w.insert("1.0", content)
    for tag, flat in grouped.items():
        if not flat:
            continue
        for k in range(0, len(flat), 4000):
            w.tk.call(w._w, "tag", "add", tag, *flat[k : k + 4000])
    w.configure(state="disabled")


# ---------------------------------------------------------------------------
# Platform Helpers (DPI, Instant Maximize, Dark Title Bar, Zero-Flash Modals)
# ---------------------------------------------------------------------------

_WIN_DARK_BRUSH: Optional[int] = None
_WIN_BRUSH_CLASSES_PATCHED: Set[str] = set()


def _hex_to_colorref(hex_color: str) -> int:
    c = hex_color.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return (b << 16) | (g << 8) | r


def _get_win_top_hwnd(window: tk.Misc) -> int:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.GetAncestor.restype = wintypes.HWND
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.GetParent.restype = wintypes.HWND
    wid = window.winfo_id()
    return int(user32.GetAncestor(wid, 2) or user32.GetParent(wid) or wid)


def _patch_win_dark_class_brush(window: tk.Misc, hex_color: str = Theme.BG_CARD) -> None:
    """Replace Tk's default white Win32 WNDCLASS background brush with a dark brush."""
    global _WIN_DARK_BRUSH
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes

        user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
        is_64 = ctypes.sizeof(ctypes.c_void_p) == 8
        LONG_PTR = ctypes.c_ssize_t
        SetCLP = user32.SetClassLongPtrW if is_64 else user32.SetClassLongW
        SetCLP.argtypes = [wintypes.HWND, ctypes.c_int, LONG_PTR]
        SetCLP.restype = LONG_PTR
        user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetClassNameW.restype = ctypes.c_int
        gdi32.CreateSolidBrush.argtypes = [wintypes.DWORD]
        gdi32.CreateSolidBrush.restype = ctypes.c_void_p

        if _WIN_DARK_BRUSH is None:
            _WIN_DARK_BRUSH = int(gdi32.CreateSolidBrush(_hex_to_colorref(hex_color)) or 0)
        if not _WIN_DARK_BRUSH:
            return

        buf = ctypes.create_unicode_buffer(128)
        for hwnd in (_get_win_top_hwnd(window), int(window.winfo_id())):
            if not hwnd:
                continue
            ln = user32.GetClassNameW(hwnd, buf, 128)
            cname = buf.value if ln > 0 else ""
            if cname and cname not in _WIN_BRUSH_CLASSES_PATCHED and cname.startswith("Tk"):
                SetCLP(hwnd, -10, _WIN_DARK_BRUSH)  # GCLP_HBRBACKGROUND
                _WIN_BRUSH_CLASSES_PATCHED.add(cname)
    except Exception:
        pass


def _win_set_cloaked(hwnd: int, cloaked: bool) -> bool:
    if os.name != "nt" or not hwnd:
        return False
    try:
        import ctypes
        from ctypes import wintypes

        dwmapi = ctypes.windll.dwmapi
        dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
        val = ctypes.c_int(1 if cloaked else 0)
        return dwmapi.DwmSetWindowAttribute(hwnd, 13, ctypes.byref(val), ctypes.sizeof(val)) == 0  # DWMWA_CLOAK
    except Exception:
        return False


def _win_paint_and_flush(hwnd: int, flush_dwm: bool = False) -> None:
    if os.name != "nt" or not hwnd:
        return
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.RedrawWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
        user32.RedrawWindow.restype = wintypes.BOOL
        # RDW_INVALIDATE | RDW_ERASE | RDW_UPDATENOW | RDW_ALLCHILDREN
        user32.RedrawWindow(hwnd, None, None, 0x0001 | 0x0004 | 0x0100 | 0x0080)
        if flush_dwm:
            dwmapi = ctypes.windll.dwmapi
            dwmapi.DwmFlush.argtypes = []
            dwmapi.DwmFlush.restype = ctypes.c_long
            dwmapi.DwmFlush()
    except Exception:
        pass


def _enable_win_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def _any_win_mouse_button_down() -> bool:
    if os.name != "nt":
        return False
    try:
        import ctypes
        user32 = ctypes.windll.user32
        return bool((user32.GetAsyncKeyState(0x01) | user32.GetAsyncKeyState(0x02)) & 0x8000)
    except Exception:
        return False


def _maximize_window(window: tk.Tk) -> None:
    if os.name == "nt" or sys.platform == "darwin":
        try:
            window.state("zoomed")
            return
        except tk.TclError:
            pass
    try:
        window.attributes("-zoomed", True)
        return
    except tk.TclError:
        pass
    try:
        sw, sh = window.winfo_screenwidth(), window.winfo_screenheight()
        window.geometry(f"{sw}x{max(620, sh - 40)}+0+0")
    except tk.TclError:
        pass


def _enable_win_dark_titlebar(window: tk.Misc, caption_color: str = Theme.BG_CARD, border_color: str = Theme.BORDER_BRIGHT) -> None:
    if os.name != "nt":
        return
    try:
        import ctypes
        from ctypes import wintypes

        window.update_idletasks()
        _patch_win_dark_class_brush(window, Theme.BG_CARD)
        hwnd = _get_win_top_hwnd(window)
        if not hwnd:
            return
        val = ctypes.c_int(1)
        dwmapi = ctypes.windll.dwmapi
        dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long
        for attr in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE
            if dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
        # Windows 11 seamless dark caption & border colors (no-op on Win10)
        cap_ref = ctypes.c_uint32(_hex_to_colorref(caption_color))
        dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(cap_ref), ctypes.sizeof(cap_ref))
        bdr_ref = ctypes.c_uint32(_hex_to_colorref(border_color))
        dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(bdr_ref), ctypes.sizeof(bdr_ref))
    except Exception:
        pass


def _center_modal(win: tk.Toplevel, parent: tk.Misc, w: int, h: int) -> None:
    sw = max(640, win.winfo_screenwidth())
    sh = max(480, win.winfo_screenheight())
    w = min(w, sw - 48)
    h = min(h, sh - 88)
    px, py = parent.winfo_rootx(), parent.winfo_rooty()
    pw, ph = parent.winfo_width(), parent.winfo_height()
    x = (sw - w) // 2 if pw <= 1 else px + (pw - w) // 2
    y = (sh - h) // 2 if ph <= 1 else py + (ph - h) // 2
    x = max(16, min(x, sw - w - 16))
    y = max(24, min(y, sh - h - 56))
    win.geometry(f"{w}x{h}+{x}+{y}")


def _prepare_hidden_modal(win: tk.Toplevel) -> bool:
    """Hide a newly created Toplevel immediately so zero unstyled flash ever appears."""
    win.withdraw()
    if os.name == "nt":
        # Avoid toggling -alpha 0 -> 1 on Windows (which removes WS_EX_LAYERED and
        # briefly flashes a white box in DWM). We cloak via DWMWA_CLOAK instead.
        return False
    try:
        win.attributes("-alpha", 0.0)
        return True
    except Exception:
        return False


def _reveal_modal_smooth(
    win: tk.Toplevel, parent: tk.Misc, w: int, h: int, has_alpha: bool,
    focus_target: Optional[tk.Misc] = None, fit_content: bool = False,
) -> None:
    """Center, cloak, paint every dark widget synchronously, then reveal in one frame."""
    win.transient(parent)
    win.update_idletasks()
    if fit_content:
        w = max(w, win.winfo_reqwidth())
        h = max(h, win.winfo_reqheight())
    _center_modal(win, parent, w, h)
    win.update_idletasks()

    cloaked_hwnd = 0
    use_alpha_fallback = has_alpha
    if os.name == "nt":
        _patch_win_dark_class_brush(win, Theme.BG_CARD)
        try:
            hwnd = _get_win_top_hwnd(win)
        except Exception:
            hwnd = 0
        _enable_win_dark_titlebar(win, Theme.BG_CARD, Theme.BORDER_BRIGHT)
        if hwnd and _win_set_cloaked(hwnd, True):
            cloaked_hwnd = hwnd
        else:
            try:
                win.attributes("-alpha", 0.0)
                use_alpha_fallback = True
            except Exception:
                use_alpha_fallback = False

    win.deiconify()
    win.lift()
    win.update_idletasks()

    if os.name == "nt":
        try:
            new_hwnd = _get_win_top_hwnd(win)
        except Exception:
            new_hwnd = cloaked_hwnd
        if new_hwnd and new_hwnd != cloaked_hwnd:
            if _win_set_cloaked(new_hwnd, True):
                if cloaked_hwnd:
                    _win_set_cloaked(cloaked_hwnd, False)
                cloaked_hwnd = new_hwnd
            _enable_win_dark_titlebar(win, Theme.BG_CARD, Theme.BORDER_BRIGHT)
        if new_hwnd:
            _win_paint_and_flush(new_hwnd, flush_dwm=False)

    def _finish() -> None:
        if not win.winfo_exists():
            return
        win.update_idletasks()
        if os.name == "nt":
            try:
                cur_hwnd = _get_win_top_hwnd(win)
            except Exception:
                cur_hwnd = cloaked_hwnd
            if cur_hwnd:
                _win_paint_and_flush(cur_hwnd, flush_dwm=True)
            if cloaked_hwnd:
                _win_set_cloaked(cloaked_hwnd, False)
            if cur_hwnd and cur_hwnd != cloaked_hwnd:
                _win_set_cloaked(cur_hwnd, False)
        if use_alpha_fallback:
            try:
                win.attributes("-alpha", 1.0)
            except Exception:
                pass
        try:
            win.grab_set()
        except tk.TclError:
            pass
        target = focus_target if (focus_target is not None and focus_target.winfo_exists()) else win
        try:
            target.focus_set()
        except tk.TclError:
            pass

    win.after(20, _finish)


def _get_font_families(root: tk.Misc) -> Dict[str, str]:
    try:
        return {f.lower(): f for f in tkfont.families(root)}
    except Exception:
        return {}


def _pick_font(
    root: tk.Misc,
    candidates: Tuple[str, ...],
    fallback: str,
    available: Optional[Dict[str, str]] = None,
) -> str:
    avail = available if available is not None else _get_font_families(root)
    for name in candidates:
        if name.lower() in avail:
            return avail[name.lower()]
    return fallback


def _parse_dnd_paths(raw_data: str, root: tk.Misc) -> List[Path]:
    paths: List[Path] = []
    try:
        items = list(root.tk.splitlist(raw_data))
    except Exception:
        items = raw_data.splitlines() if "\n" in raw_data else [raw_data.strip().strip("{}")]
    for item in items:
        s = str(item).strip()
        if not s:
            continue
        if s.startswith("file://"):
            s = urllib.parse.unquote(s[7:])
            if s.startswith("localhost/"):
                s = s[9:]
            if os.name == "nt" and len(s) >= 3 and s[0] == "/" and s[2] == ":":
                s = s[1:]
        try:
            paths.append(Path(s).expanduser().resolve())
        except OSError:
            continue
    return paths


class _WindowsDropHook:
    def __init__(self, root: tk.Tk, on_drop: Callable[[List[Path]], None]) -> None:
        self.active = False
        self._cb_ref = None
        if os.name != "nt":
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32, shell32 = ctypes.windll.user32, ctypes.windll.shell32
            is_64 = ctypes.sizeof(ctypes.c_void_p) == 8
            LONG_PTR = ctypes.c_ssize_t
            WNDPROC = ctypes.WINFUNCTYPE(LONG_PTR, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
            GetWLP = user32.GetWindowLongPtrW if is_64 else user32.GetWindowLongW
            SetWLP = user32.SetWindowLongPtrW if is_64 else user32.SetWindowLongW
            GetWLP.argtypes, GetWLP.restype = [wintypes.HWND, ctypes.c_int], LONG_PTR
            SetWLP.argtypes, SetWLP.restype = [wintypes.HWND, ctypes.c_int, LONG_PTR], LONG_PTR
            user32.CallWindowProcW.argtypes, user32.CallWindowProcW.restype = [LONG_PTR, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM], LONG_PTR
            user32.GetParent.argtypes, user32.GetParent.restype = [wintypes.HWND], wintypes.HWND
            shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
            shell32.DragQueryFileW.argtypes, shell32.DragQueryFileW.restype = [ctypes.c_void_p, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT], wintypes.UINT
            shell32.DragFinish.argtypes = [ctypes.c_void_p]

            root.update_idletasks()
            hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
            if not hwnd:
                return
            shell32.DragAcceptFiles(hwnd, True)
            old_proc = GetWLP(hwnd, -4)

            def _wnd_proc(h, msg, wp, lp):
                if msg == 0x0233:  # WM_DROPFILES
                    hdrop = ctypes.c_void_p(wp)
                    dropped: List[Path] = []
                    try:
                        for idx in range(shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)):
                            ln = shell32.DragQueryFileW(hdrop, idx, None, 0)
                            buf = ctypes.create_unicode_buffer(ln + 1)
                            shell32.DragQueryFileW(hdrop, idx, buf, ln + 1)
                            if buf.value:
                                dropped.append(Path(buf.value).resolve())
                    finally:
                        shell32.DragFinish(hdrop)
                    if dropped:
                        root.after(0, on_drop, dropped)
                    return 0
                if msg == 0x0082:  # WM_NCDESTROY
                    SetWLP(h, -4, old_proc)
                return user32.CallWindowProcW(old_proc, h, msg, wp, lp)

            cb = WNDPROC(_wnd_proc)
            addr = ctypes.cast(cb, ctypes.c_void_p).value or 0
            if addr and old_proc:
                SetWLP(hwnd, -4, addr)
                self._cb_ref = cb
                self.active = True
        except Exception:
            self.active = False


# ---------------------------------------------------------------------------
# Smooth Pixel-Scroll Container (Works Over Every Nested Child Widget)
# ---------------------------------------------------------------------------

_SMOOTH_SCROLL_REGISTRY: List["SmoothScrollFrame"] = []
_SMOOTH_BIND_INSTALLED: Set[int] = set()


def _install_global_wheel_dispatcher(widget: tk.Misc) -> None:
    top_id = id(widget.winfo_toplevel())
    if top_id in _SMOOTH_BIND_INSTALLED:
        return
    _SMOOTH_BIND_INSTALLED.add(top_id)

    def _dispatch(event: tk.Event) -> Optional[str]:
        if not _SMOOTH_SCROLL_REGISTRY:
            return None
        try:
            under = widget.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return None
        if under is None:
            return None
        cur: Optional[tk.Misc] = under
        while cur is not None:
            for ssf in _SMOOTH_SCROLL_REGISTRY:
                if ssf._alive and (cur is ssf.canvas or cur is ssf.inner):
                    return ssf.handle_wheel(event)
            cur = getattr(cur, "master", None)
        return None

    top = widget.winfo_toplevel()
    top.bind("<MouseWheel>", _dispatch, add="+")
    top.bind("<Button-4>", _dispatch, add="+")
    top.bind("<Button-5>", _dispatch, add="+")


class SmoothScrollFrame(tk.Frame):
    def __init__(self, master: tk.Misc, bg: str = Theme.BG_SIDEBAR) -> None:
        super().__init__(master, bg=bg)
        self._bg = bg
        self._alive = True
        self._target_px = 0.0
        self._current_px = 0.0
        self._anim_job: Optional[str] = None

        self.vsb = ttk.Scrollbar(self, orient="vertical", style="Dark.Vertical.TScrollbar", command=self._on_scrollbar)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, yscrollincrement=1)
        self.canvas.configure(yscrollcommand=self._on_yscroll)
        self.vsb.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)

        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.inner.bind("<Configure>", self._sync_region)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.bind("<Destroy>", self._on_destroy)

        _SMOOTH_SCROLL_REGISTRY.append(self)
        _install_global_wheel_dispatcher(self)

    def _on_destroy(self, event: tk.Event) -> None:
        if event.widget is self:
            self._alive = False
            if self._anim_job is not None:
                try:
                    self.after_cancel(self._anim_job)
                except Exception:
                    pass
                self._anim_job = None
            try:
                _SMOOTH_SCROLL_REGISTRY.remove(self)
            except ValueError:
                pass

    def _metrics(self) -> Tuple[float, float, float]:
        bbox = self.canvas.bbox("all")
        content_h = float(bbox[3] - bbox[1]) if bbox else 0.0
        view_h = float(max(1, self.canvas.winfo_height()))
        return content_h, view_h, max(0.0, content_h - view_h)

    def _sync_region(self, _e: Optional[tk.Event] = None) -> None:
        if not self._alive:
            return
        bbox = self.canvas.bbox("all")
        if bbox:
            self.canvas.configure(scrollregion=(0, 0, bbox[2], max(bbox[3], self.canvas.winfo_height())))
        ch, _vh, max_s = self._metrics()
        if max_s <= 0.0:
            self._target_px = self._current_px = 0.0
            self.canvas.yview_moveto(0.0)
        elif self._current_px > max_s or self._target_px > max_s:
            self._target_px = min(self._target_px, max_s)
            self._current_px = min(self._current_px, max_s)
            if ch > 0:
                self.canvas.yview_moveto(self._current_px / ch)

    def _on_canvas_configure(self, event: tk.Event) -> None:
        self.canvas.itemconfigure(self._win_id, width=event.width)
        self._sync_region()

    def _on_yscroll(self, first: str, last: str) -> None:
        self.vsb.set(first, last)
        ch, _vh, max_s = self._metrics()
        if ch > 0 and self._anim_job is None:
            px = min(max_s, max(0.0, float(first) * ch))
            self._current_px = self._target_px = px

    def _on_scrollbar(self, *args) -> None:
        if self._anim_job is not None:
            self.after_cancel(self._anim_job)
            self._anim_job = None
        self.canvas.yview(*args)
        ch, _vh, max_s = self._metrics()
        if ch > 0:
            f, _ = self.canvas.yview()
            self._current_px = self._target_px = min(max_s, max(0.0, f * ch))

    def scroll_to_top(self) -> None:
        if self._anim_job is not None:
            self.after_cancel(self._anim_job)
            self._anim_job = None
        self._target_px = self._current_px = 0.0
        self.canvas.yview_moveto(0.0)

    def ensure_visible(self, child: tk.Misc, pad: int = 8) -> None:
        if not self._alive:
            return
        self.update_idletasks()
        ch, vh, max_s = self._metrics()
        if max_s <= 0 or ch <= 0:
            return
        y1 = float(child.winfo_y())
        y2 = y1 + float(child.winfo_height())
        if y1 - pad < self._target_px:
            self._target_px = max(0.0, y1 - pad)
            self._kick_animation()
        elif y2 + pad > self._target_px + vh:
            self._target_px = min(max_s, y2 + pad - vh)
            self._kick_animation()

    def handle_wheel(self, event: tk.Event) -> str:
        ch, _vh, max_s = self._metrics()
        if max_s <= 0.0 or ch <= 0.0:
            return "break"
        ev_num = getattr(event, "num", None)
        if ev_num == 4:
            delta_px = -60.0
        elif ev_num == 5:
            delta_px = 60.0
        elif sys.platform == "darwin":
            delta_px = float(-event.delta * 16)
        else:
            delta = float(getattr(event, "delta", 0))
            delta_px = -(delta / 120.0) * 64.0 if abs(delta) >= 120 else (-32.0 if delta > 0 else (32.0 if delta < 0 else 0.0))
        if delta_px == 0.0:
            return "break"
        self._target_px = max(0.0, min(max_s, self._target_px + delta_px))
        self._kick_animation()
        return "break"

    def _kick_animation(self) -> None:
        if self._anim_job is not None or not self._alive:
            return

        def _step() -> None:
            if not self._alive:
                self._anim_job = None
                return
            ch, _vh, max_s = self._metrics()
            if max_s <= 0.0 or ch <= 0.0:
                self._current_px = self._target_px = 0.0
                self.canvas.yview_moveto(0.0)
                self._anim_job = None
                return
            self._target_px = max(0.0, min(max_s, self._target_px))
            diff = self._target_px - self._current_px
            if abs(diff) <= 1.2:
                self._current_px = self._target_px
                self.canvas.yview_moveto(self._current_px / ch)
                self._anim_job = None
                return
            self._current_px += diff * 0.38
            self.canvas.yview_moveto(self._current_px / ch)
            self._anim_job = self.after(12, _step)

        self._anim_job = self.after(0, _step)


# ---------------------------------------------------------------------------
# Vector Primitives, Material File Icons & Sidebar Checkbox
# ---------------------------------------------------------------------------

def _draw_rounded_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, r: float, **kwargs) -> int:
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kwargs)


def _draw_rounded_dashed_border(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, r: float, **kwargs) -> int:
    r = max(0.0, min(r, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    pts: List[float] = []
    for cx, cy, sdeg, edeg in [(x2 - r, y1 + r, -90, 0), (x2 - r, y2 - r, 0, 90), (x1 + r, y2 - r, 90, 180), (x1 + r, y1 + r, 180, 270)]:
        for step in range(7):
            ang = math.radians(sdeg + (edeg - sdeg) * (step / 6.0))
            pts.extend((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    pts.extend((pts[0], pts[1]))
    return canvas.create_line(pts, joinstyle=tk.ROUND, capstyle=tk.ROUND, **kwargs)


def _rotated_oval_pts(cx: float, cy: float, rx: float, ry: float, deg: float, steps: int = 18) -> List[float]:
    ang = math.radians(deg)
    ca, sa = math.cos(ang), math.sin(ang)
    pts: List[float] = []
    for k in range(steps + 1):
        t = (2.0 * math.pi * k) / steps
        x, y = rx * math.cos(t), ry * math.sin(t)
        pts.extend((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return pts


def _draw_sidebar_checkbox(canvas: tk.Canvas, size: int, checked: bool, hovered: bool = False) -> None:
    canvas.delete("all")
    s = size / 16.0
    lw = max(1.0, 1.15 * s)
    if checked:
        _draw_rounded_rect(
            canvas, 1.5 * s, 1.5 * s, 14.5 * s, 14.5 * s, 3.2 * s,
            fill=(Theme.ACCENT_BTN_HOVER if hovered else Theme.ACCENT_BTN),
            outline=(Theme.ACCENT_HOVER if hovered else Theme.ACCENT),
            width=lw,
        )
        canvas.create_line(
            4.2 * s, 8.2 * s, 6.9 * s, 11.1 * s, 12.0 * s, 5.1 * s,
            fill="#ffffff", width=max(1.5, 1.85 * s),
            capstyle=tk.ROUND, joinstyle=tk.ROUND,
        )
    else:
        _draw_rounded_rect(
            canvas, 1.5 * s, 1.5 * s, 14.5 * s, 14.5 * s, 3.2 * s,
            fill=(Theme.BG_ELEVATED if hovered else Theme.BG_INPUT),
            outline=(Theme.ACCENT if hovered else "#506280"),
            width=lw,
        )


def _resolve_material_icon_kind(rel_target: str) -> str:
    name = strip_dot_slash(rel_target.replace("\\", "/")).rsplit("/", 1)[-1].lower()
    if name == "package.json":
        return "node"
    if name in {"dockerfile", "containerfile", ".dockerignore"} or name.startswith(("dockerfile.", "docker-compose.", "compose.y")):
        return "docker"
    if name in {".gitignore", ".gitattributes", ".gitmodules", "codeowners"}:
        return "git"
    if name in {"cargo.toml", "cargo.lock"}:
        return "rust"
    if name in {"cmakelists.txt", "cmakelists"}:
        return "cmake"
    if name in {"makefile", "gnumakefile", "justfile", "taskfile", "taskfile.yml", "earthfile", "meson.build", "ninja", "build", "workspace"}:
        return "make"
    if name in {"gemfile", "gemfile.lock", "rakefile", "podfile", "fastfile", "vagrantfile", "brewfile", "berksfile", "capfile", "guardfile", "thorfile", "pupfile"}:
        return "ruby"
    if name in {"snakefile", "sconstruct", "sconscript", "pipfile"}:
        return "python"
    if name in {"latexmkrc", ".latexmkrc", ".chktexrc"}:
        return "latex"
    if name in {"license", "licence", "license.md", "license.txt", "copying", "patents", "security", "security.md", "notice"}:
        return "license"
    if name in {"readme", "readme.md", "readme.rst", "readme.txt"}:
        return "readme"
    if name in {"tsconfig.json", "jsconfig.json"} or name.startswith(("tsconfig.", "jsconfig.")):
        return "dts"
    if name == ".env" or name.startswith(".env."):
        return "env"
    if name in {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "uv.lock", "poetry.lock", "bun.lock", "bun.lockb", "composer.lock", "pubspec.lock", "mix.lock", "flake.lock", "pipfile.lock"} or name.endswith(".lock"):
        return "lock"
    if name in {".editorconfig", ".flake8", ".pylintrc", ".coveragerc", ".clang-format", ".clang-tidy", ".rubocop.yml", ".golangci.yml", ".swcrc"} or name.startswith((".eslintrc", ".prettierrc", ".babelrc", ".stylelintrc")):
        return "config"
    if name.endswith((".d.ts", ".d.mts", ".d.cts")):
        return "dts"

    ext = ("." + name.rsplit(".", 1)[1]) if ("." in name[1:]) else ""
    if ext[1:] in _COMPOUND_SUFFIX_EXTS and "." in name[:-len(ext)]:
        stem = name[:-len(ext)]
        inner_ext = ("." + stem.rsplit(".", 1)[1]) if ("." in stem[1:]) else ""
        if inner_ext in KNOWN_FILE_EXTS:
            ext = inner_ext

    _ext_map = {
        ".py": "python", ".pyw": "python", ".pyi": "python", ".pyx": "python",
        ".pxd": "python", ".pxi": "python", ".pyt": "python", ".mojo": "python",
        ".hy": "python", ".sage": "python", ".rpy": "python",
        ".ipynb": "jupyter",
        ".js": "js", ".mjs": "js", ".cjs": "js", ".es6": "js", ".coffee": "js", ".litcoffee": "js",
        ".ts": "ts", ".mts": "ts", ".cts": "ts",
        ".jsx": "jsx", ".tsx": "tsx",
        ".vue": "vue", ".svelte": "svelte", ".astro": "astro",
        ".html": "html", ".htm": "html", ".xhtml": "html", ".marko": "html",
        ".jinja": "html", ".jinja2": "html", ".j2": "html", ".njk": "html",
        ".nunjucks": "html", ".hbs": "html", ".handlebars": "html", ".mustache": "html",
        ".ejs": "html", ".pug": "html", ".jade": "html", ".haml": "html", ".slim": "html",
        ".liquid": "html", ".twig": "html", ".tpl": "html", ".tmpl": "html",
        ".eex": "html", ".heex": "html", ".leex": "html", ".eta": "html", ".edge": "html", ".latte": "html",
        ".css": "css", ".pcss": "css", ".postcss": "css", ".qss": "css",
        ".scss": "scss", ".sass": "scss", ".less": "less", ".styl": "stylus", ".stylus": "stylus",
        ".json": "json", ".jsonc": "json", ".json5": "json", ".webmanifest": "json",
        ".avsc": "json", ".ndjson": "json", ".jsonl": "json",
        ".md": "markdown", ".markdown": "markdown", ".mkd": "markdown",
        ".mdx": "mdx",
        ".txt": "txt", ".log": "txt", ".out": "txt", ".err": "txt",
        ".rst": "txt", ".adoc": "txt", ".asciidoc": "txt", ".org": "txt", ".wiki": "txt",
        ".yaml": "yaml", ".yml": "yaml",
        ".toml": "toml",
        ".ini": "config", ".cfg": "config", ".conf": "config", ".cnf": "config",
        ".config": "config", ".properties": "config", ".service": "config",
        ".env": "env",
        ".tex": "latex", ".ltx": "latex", ".cls": "latex", ".sty": "latex",
        ".dtx": "latex", ".ins": "latex", ".clo": "latex", ".fd": "latex",
        ".ldf": "latex", ".lco": "latex", ".tikz": "latex", ".pgf": "latex",
        ".texi": "latex", ".txi": "latex", ".texinfo": "latex", ".rnw": "latex",
        ".snw": "latex", ".qmd": "latex", ".rmd": "latex", ".typ": "latex",
        ".bib": "bibtex", ".bst": "bibtex", ".bbx": "bibtex", ".cbx": "bibtex",
        ".dbx": "bibtex", ".lbx": "bibtex", ".ris": "bibtex", ".enw": "bibtex", ".csl": "bibtex",
        ".rs": "rust",
        ".go": "go", ".mod": "go", ".sum": "go", ".work": "go", ".gowork": "go",
        ".c": "c", ".i": "c",
        ".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp", ".ixx": "cpp", ".cppm": "cpp", ".cu": "cpp", ".cuh": "cpp",
        ".h": "header", ".hpp": "header", ".hh": "header", ".hxx": "header",
        ".tpp": "header", ".ipp": "header", ".inl": "header", ".pch": "header",
        ".cs": "csharp", ".csx": "csharp", ".razor": "csharp", ".cshtml": "csharp",
        ".fs": "fsharp", ".fsx": "fsharp", ".fsi": "fsharp",
        ".csproj": "dotnet", ".vbproj": "dotnet", ".fsproj": "dotnet",
        ".sln": "dotnet", ".slnx": "dotnet", ".xaml": "dotnet", ".axaml": "dotnet", ".vb": "dotnet",
        ".java": "java", ".kt": "kotlin", ".kts": "kotlin",
        ".scala": "scala", ".sc": "scala", ".sbt": "scala",
        ".gradle": "gradle", ".groovy": "gradle", ".gvy": "gradle",
        ".rb": "ruby", ".erb": "ruby", ".rake": "ruby", ".ru": "ruby",
        ".gemspec": "ruby", ".rbi": "ruby", ".rbs": "ruby", ".thor": "ruby",
        ".builder": "ruby", ".jbuilder": "ruby",
        ".php": "php", ".phtml": "php", ".php3": "php", ".php4": "php", ".php5": "php", ".phps": "php",
        ".swift": "swift", ".m": "swift", ".mm": "swift", ".podspec": "swift",
        ".dart": "dart", ".arb": "dart",
        ".sql": "sql", ".psql": "sql", ".plsql": "sql", ".tsql": "sql",
        ".mysql": "sql", ".cql": "sql", ".cypher": "sql",
        ".graphql": "graphql", ".gql": "graphql", ".graphqls": "graphql",
        ".prisma": "prisma", ".proto": "proto",
        ".sh": "shell", ".bash": "shell", ".zsh": "shell", ".fish": "shell",
        ".csh": "shell", ".tcsh": "shell", ".ksh": "shell", ".ash": "shell", ".dash": "shell",
        ".bat": "shell", ".cmd": "shell", ".awk": "shell", ".sed": "shell", ".jq": "shell", ".yq": "shell",
        ".ps1": "powershell", ".psm1": "powershell", ".psd1": "powershell",
        ".cmake": "cmake", ".meson": "make", ".ninja": "make", ".just": "make",
        ".bzl": "make", ".bazel": "make", ".star": "make",
        ".xml": "xml", ".xslt": "xml", ".xsl": "xml", ".xsd": "xml", ".dtd": "xml",
        ".rng": "xml", ".wsdl": "xml", ".plist": "xml", ".ui": "xml", ".fxml": "xml",
        ".svg": "svg",
        ".lua": "lua", ".luau": "lua", ".teal": "lua", ".fnl": "lua", ".rockspec": "lua",
        ".r": "r", ".stan": "r",
        ".jl": "julia",
        ".ex": "elixir", ".exs": "elixir", ".erl": "elixir", ".hrl": "elixir",
        ".hs": "haskell", ".lhs": "haskell", ".cabal": "haskell",
        ".zig": "zig", ".zon": "zig",
        ".tf": "terraform", ".tfvars": "terraform", ".tofu": "terraform", ".hcl": "terraform", ".nomad": "terraform", ".pkr": "terraform",
        ".nix": "nix",
        ".sol": "solidity",
        ".diff": "diff", ".patch": "diff",
        ".glsl": "shader", ".hlsl": "shader", ".wgsl": "shader", ".metal": "shader",
        ".frag": "shader", ".vert": "shader", ".geom": "shader", ".comp": "shader", ".shader": "shader",
        ".csv": "csv", ".tsv": "csv", ".psv": "csv",
        ".lock": "lock",
    }
    return _ext_map.get(ext, "file")


def _draw_material_file_icon(canvas: tk.Canvas, size: int, rel_target: str, bg: str) -> None:
    """Render a crisp VS Code Material Icon Theme-style vector icon scaled to `size` px."""
    canvas.delete("all")
    kind = _resolve_material_icon_kind(rel_target)
    s = size / 16.0
    ff = "Arial"

    def _px(v: float) -> int:
        return -max(6, int(round(v * s)))

    if kind == "python":
        _draw_rounded_rect(canvas, 5.0 * s, 1.6 * s, 11.2 * s, 7.6 * s, 2.0 * s, fill="#4b8bbe", outline="")
        _draw_rounded_rect(canvas, 1.8 * s, 4.9 * s, 8.7 * s, 10.6 * s, 2.0 * s, fill="#4b8bbe", outline="")
        _draw_rounded_rect(canvas, 4.8 * s, 8.4 * s, 11.0 * s, 14.4 * s, 2.0 * s, fill="#ffd43b", outline="")
        _draw_rounded_rect(canvas, 7.3 * s, 5.4 * s, 14.2 * s, 11.1 * s, 2.0 * s, fill="#ffd43b", outline="")
        canvas.create_line(4.4 * s, 8.0 * s, 11.6 * s, 8.0 * s, fill=bg, width=max(1.0, 0.9 * s), tags="cutout")
        canvas.create_oval(6.3 * s, 3.0 * s, 7.6 * s, 4.3 * s, fill="#f1f5f9", outline="")
        canvas.create_oval(8.4 * s, 11.7 * s, 9.7 * s, 13.0 * s, fill="#1e293b", outline="")
    elif kind == "jupyter":
        canvas.create_arc(2.8 * s, 2.2 * s, 13.2 * s, 11.4 * s, start=18, extent=144, style="arc", outline="#f37626", width=max(1.4, 1.8 * s))
        canvas.create_arc(2.8 * s, 4.6 * s, 13.2 * s, 13.8 * s, start=198, extent=144, style="arc", outline="#f37626", width=max(1.4, 1.8 * s))
        canvas.create_oval(10.7 * s, 1.3 * s, 13.2 * s, 3.8 * s, fill="#9e9e9e", outline="")
        canvas.create_oval(2.4 * s, 12.2 * s, 4.5 * s, 14.3 * s, fill="#9e9e9e", outline="")
    elif kind == "js":
        _draw_rounded_rect(canvas, 1.5 * s, 1.5 * s, 14.5 * s, 14.5 * s, 2.2 * s, fill="#f7df1e", outline="")
        canvas.create_text(8.7 * s, 9.2 * s, text="JS", fill="#18181b", font=(ff, _px(7.6), "bold"))
    elif kind == "ts":
        _draw_rounded_rect(canvas, 1.5 * s, 1.5 * s, 14.5 * s, 14.5 * s, 2.2 * s, fill="#3178c6", outline="")
        canvas.create_text(8.5 * s, 9.1 * s, text="TS", fill="#ffffff", font=(ff, _px(7.6), "bold"))
    elif kind == "dts":
        _draw_rounded_rect(canvas, 1.5 * s, 1.5 * s, 14.5 * s, 14.5 * s, 2.2 * s, fill="#162d47", outline="#38bdf8", width=max(1.0, 1.1 * s))
        canvas.create_text(8.3 * s, 8.6 * s, text="TS", fill="#7dd3fc", font=(ff, _px(7.2), "bold"))
    elif kind in ("jsx", "tsx"):
        col = "#61dafb" if kind == "jsx" else "#42a5f5"
        lw = max(0.9, 1.0 * s)
        for deg in (0, 60, -60):
            canvas.create_line(_rotated_oval_pts(8.0 * s, 8.0 * s, 6.4 * s, 2.4 * s, deg), fill=col, width=lw, smooth=True)
        canvas.create_oval(6.5 * s, 6.5 * s, 9.5 * s, 9.5 * s, fill=col, outline="")
    elif kind == "vue":
        canvas.create_polygon(1.6 * s, 2.8 * s, 4.7 * s, 2.8 * s, 8.0 * s, 8.8 * s, 11.3 * s, 2.8 * s, 14.4 * s, 2.8 * s, 8.0 * s, 13.8 * s, fill="#41b883", outline="")
        canvas.create_polygon(4.5 * s, 2.8 * s, 6.6 * s, 2.8 * s, 8.0 * s, 5.4 * s, 9.4 * s, 2.8 * s, 11.5 * s, 2.8 * s, 8.0 * s, 8.8 * s, fill="#35495e", outline="")
    elif kind == "svelte":
        _draw_rounded_rect(canvas, 2.6 * s, 1.4 * s, 13.4 * s, 14.6 * s, 4.2 * s, fill="#ff3e00", outline="")
        canvas.create_line(
            10.2 * s, 4.9 * s, 6.0 * s, 4.9 * s, 5.4 * s, 7.2 * s, 10.4 * s, 8.9 * s, 9.9 * s, 11.3 * s, 5.8 * s, 11.3 * s,
            fill="#ffffff", width=max(1.3, 1.65 * s), smooth=True, capstyle=tk.ROUND,
        )
    elif kind == "astro":
        canvas.create_polygon(8.0 * s, 1.6 * s, 13.2 * s, 12.2 * s, 10.4 * s, 12.2 * s, 8.0 * s, 6.7 * s, 5.6 * s, 12.2 * s, 2.8 * s, 12.2 * s, fill="#e6edf3", outline="")
        canvas.create_polygon(8.0 * s, 9.8 * s, 9.5 * s, 12.5 * s, 8.0 * s, 14.6 * s, 6.5 * s, 12.5 * s, fill="#ff5d01", outline="")
    elif kind == "html":
        lw = max(1.3, 1.55 * s)
        canvas.create_line(5.2 * s, 4.3 * s, 1.8 * s, 8.0 * s, 5.2 * s, 11.7 * s, fill="#f16529", width=lw, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(10.8 * s, 4.3 * s, 14.2 * s, 8.0 * s, 10.8 * s, 11.7 * s, fill="#f16529", width=lw, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(9.3 * s, 3.2 * s, 6.7 * s, 12.8 * s, fill="#ff8a65", width=max(1.1, 1.3 * s), capstyle=tk.ROUND)
    elif kind == "css":
        lw = max(1.3, 1.55 * s)
        canvas.create_line(6.4 * s, 2.6 * s, 5.1 * s, 13.4 * s, fill="#42a5f5", width=lw, capstyle=tk.ROUND)
        canvas.create_line(10.9 * s, 2.6 * s, 9.6 * s, 13.4 * s, fill="#42a5f5", width=lw, capstyle=tk.ROUND)
        canvas.create_line(2.8 * s, 6.0 * s, 13.6 * s, 6.0 * s, fill="#42a5f5", width=lw, capstyle=tk.ROUND)
        canvas.create_line(2.4 * s, 10.0 * s, 13.2 * s, 10.0 * s, fill="#42a5f5", width=lw, capstyle=tk.ROUND)
    elif kind in ("scss", "stylus"):
        col = "#ec407a" if kind == "scss" else "#c0ca33"
        fg = "#ffffff" if kind == "scss" else "#1a1a1a"
        _draw_rounded_rect(canvas, 1.8 * s, 1.8 * s, 14.2 * s, 14.2 * s, 3.2 * s, fill=col, outline="")
        canvas.create_text(8.1 * s, 8.3 * s, text="S", fill=fg, font=(ff, _px(9.8), "bold"))
    elif kind in ("json", "less"):
        col = "#fbc02d" if kind == "json" else "#5c9ce6"
        lw = max(1.2, 1.45 * s)
        canvas.create_line(6.2 * s, 2.8 * s, 4.4 * s, 2.8 * s, 4.2 * s, 6.6 * s, 2.4 * s, 8.0 * s, 4.2 * s, 9.4 * s, 4.4 * s, 13.2 * s, 6.2 * s, 13.2 * s, fill=col, width=lw, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(9.8 * s, 2.8 * s, 11.6 * s, 2.8 * s, 11.8 * s, 6.6 * s, 13.6 * s, 8.0 * s, 11.8 * s, 9.4 * s, 11.6 * s, 13.2 * s, 9.8 * s, 13.2 * s, fill=col, width=lw, capstyle=tk.ROUND, joinstyle=tk.ROUND)
    elif kind == "node":
        canvas.create_polygon(8.0 * s, 1.4 * s, 13.9 * s, 4.7 * s, 13.9 * s, 11.3 * s, 8.0 * s, 14.6 * s, 2.1 * s, 11.3 * s, 2.1 * s, 4.7 * s, fill="#689f38", outline="#9ccc65", width=max(0.8, 0.9 * s))
        canvas.create_text(8.1 * s, 8.2 * s, text="N", fill="#ffffff", font=(ff, _px(8.4), "bold"))
    elif kind in ("markdown", "mdx"):
        col = "#42a5f5" if kind == "markdown" else "#fcb32c"
        _draw_rounded_rect(canvas, 1.1 * s, 3.0 * s, 14.9 * s, 13.0 * s, 1.9 * s, fill="", outline=col, width=max(1.0, 1.2 * s))
        canvas.create_line(3.3 * s, 10.6 * s, 3.3 * s, 5.5 * s, 5.4 * s, 8.1 * s, 7.5 * s, 5.5 * s, 7.5 * s, 10.6 * s, fill=col, width=max(1.1, 1.3 * s), capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(11.3 * s, 5.4 * s, 11.3 * s, 10.5 * s, fill=col, width=max(1.1, 1.3 * s), capstyle=tk.ROUND)
        canvas.create_line(9.6 * s, 8.7 * s, 11.3 * s, 10.6 * s, 13.0 * s, 8.7 * s, fill=col, width=max(1.0, 1.2 * s), capstyle=tk.ROUND, joinstyle=tk.ROUND)
    elif kind == "yaml":
        _draw_rounded_rect(canvas, 1.6 * s, 1.6 * s, 14.4 * s, 14.4 * s, 2.6 * s, fill="#3b1d24", outline="#ef5350", width=max(1.0, 1.1 * s))
        canvas.create_text(8.1 * s, 8.3 * s, text="Y", fill="#ff6b6b", font=(ff, _px(9.2), "bold"))
    elif kind == "toml":
        _draw_rounded_rect(canvas, 1.6 * s, 1.6 * s, 14.4 * s, 14.4 * s, 2.6 * s, fill="#263238", outline="#90a4ae", width=max(1.0, 1.1 * s))
        canvas.create_text(8.1 * s, 8.4 * s, text="T", fill="#cfd8dc", font=(ff, _px(9.2), "bold"))
    elif kind == "env":
        canvas.create_oval(2.0 * s, 4.6 * s, 8.2 * s, 10.8 * s, fill="", outline="#ffd54f", width=max(1.3, 1.65 * s))
        canvas.create_line(8.2 * s, 7.7 * s, 14.0 * s, 7.7 * s, fill="#ffd54f", width=max(1.3, 1.6 * s), capstyle=tk.ROUND)
        canvas.create_line(11.3 * s, 7.7 * s, 11.3 * s, 10.3 * s, fill="#ffd54f", width=max(1.2, 1.45 * s), capstyle=tk.ROUND)
        canvas.create_line(13.5 * s, 7.7 * s, 13.5 * s, 9.7 * s, fill="#ffd54f", width=max(1.2, 1.45 * s), capstyle=tk.ROUND)
    elif kind == "latex":
        _draw_rounded_rect(canvas, 1.1 * s, 2.6 * s, 14.9 * s, 13.4 * s, 2.2 * s, fill="#113130", outline="#26a69a", width=max(1.0, 1.15 * s))
        canvas.create_text(8.1 * s, 8.2 * s, text="TeX", fill="#4db6ac", font=(ff, _px(6.4), "bold"))
    elif kind == "bibtex":
        canvas.create_polygon(1.8 * s, 3.6 * s, 7.8 * s, 4.9 * s, 7.8 * s, 13.0 * s, 1.8 * s, 11.7 * s, fill="#ffb74d", outline="#f57c00", width=max(0.7, 0.75 * s))
        canvas.create_polygon(14.2 * s, 3.6 * s, 8.2 * s, 4.9 * s, 8.2 * s, 13.0 * s, 14.2 * s, 11.7 * s, fill="#ffa726", outline="#f57c00", width=max(0.7, 0.75 * s))
        canvas.create_line(3.2 * s, 6.4 * s, 6.4 * s, 7.1 * s, fill="#7c2d12", width=max(0.8, 0.85 * s))
        canvas.create_line(9.6 * s, 7.1 * s, 12.8 * s, 6.4 * s, fill="#7c2d12", width=max(0.8, 0.85 * s))
    elif kind == "rust":
        canvas.create_oval(2.4 * s, 2.4 * s, 13.6 * s, 13.6 * s, fill="", outline="#dea584", width=max(1.4, 1.8 * s))
        for deg in range(0, 360, 45):
            rad = math.radians(deg)
            canvas.create_line(8.0 * s + 5.1 * s * math.cos(rad), 8.0 * s + 5.1 * s * math.sin(rad), 8.0 * s + 6.7 * s * math.cos(rad), 8.0 * s + 6.7 * s * math.sin(rad), fill="#dea584", width=max(1.1, 1.45 * s), capstyle=tk.ROUND)
        canvas.create_text(8.1 * s, 8.3 * s, text="R", fill="#f6c4a4", font=(ff, _px(7.4), "bold"))
    elif kind == "go":
        _draw_rounded_rect(canvas, 1.0 * s, 3.4 * s, 15.0 * s, 12.6 * s, 4.2 * s, fill="#00add8", outline="")
        canvas.create_text(8.1 * s, 8.2 * s, text="GO", fill="#ffffff", font=(ff, _px(7.0), "bold"))
    elif kind == "c":
        _draw_rounded_rect(canvas, 1.6 * s, 1.6 * s, 14.4 * s, 14.4 * s, 3.0 * s, fill="#3949ab", outline="#5c6bc0", width=max(0.8, 0.9 * s))
        canvas.create_text(8.0 * s, 8.3 * s, text="C", fill="#ffffff", font=(ff, _px(9.6), "bold"))
    elif kind == "cpp":
        _draw_rounded_rect(canvas, 1.2 * s, 1.8 * s, 14.8 * s, 14.2 * s, 2.8 * s, fill="#0277bd", outline="#29b6f6", width=max(0.8, 0.85 * s))
        canvas.create_text(5.7 * s, 8.3 * s, text="C", fill="#ffffff", font=(ff, _px(8.8), "bold"))
        canvas.create_text(11.3 * s, 8.0 * s, text="++", fill="#bae6fd", font=(ff, _px(6.4), "bold"))
    elif kind == "header":
        _draw_rounded_rect(canvas, 1.6 * s, 1.6 * s, 14.4 * s, 14.4 * s, 3.0 * s, fill="#7b1fa2", outline="#ba68c8", width=max(0.8, 0.9 * s))
        canvas.create_text(8.1 * s, 8.3 * s, text="H", fill="#ffffff", font=(ff, _px(9.5), "bold"))
    elif kind == "csharp":
        _draw_rounded_rect(canvas, 1.2 * s, 1.8 * s, 14.8 * s, 14.2 * s, 2.8 * s, fill="#558b2f", outline="#9ccc65", width=max(0.8, 0.85 * s))
        canvas.create_text(8.2 * s, 8.3 * s, text="C#", fill="#ffffff", font=(ff, _px(7.4), "bold"))
    elif kind in ("fsharp", "dotnet"):
        col = "#378bba" if kind == "fsharp" else "#7e57c2"
        txt = "F#" if kind == "fsharp" else "N"
        _draw_rounded_rect(canvas, 1.5 * s, 1.5 * s, 14.5 * s, 14.5 * s, 2.8 * s, fill=col, outline="")
        canvas.create_text(8.1 * s, 8.3 * s, text=txt, fill="#ffffff", font=(ff, _px(7.8 if kind == "fsharp" else 9.0), "bold"))
    elif kind == "java":
        canvas.create_line(6.0 * s, 2.4 * s, 6.6 * s, 4.4 * s, 5.8 * s, 5.8 * s, fill="#ef5350", width=max(0.9, 1.0 * s), smooth=True, capstyle=tk.ROUND)
        canvas.create_line(9.0 * s, 2.1 * s, 9.6 * s, 4.1 * s, 8.8 * s, 5.5 * s, fill="#ef5350", width=max(0.9, 1.0 * s), smooth=True, capstyle=tk.ROUND)
        _draw_rounded_rect(canvas, 3.0 * s, 6.6 * s, 11.4 * s, 12.2 * s, 1.8 * s, fill="#e53935", outline="")
        canvas.create_arc(9.8 * s, 7.2 * s, 13.6 * s, 11.0 * s, start=-90, extent=180, style="arc", outline="#e53935", width=max(1.0, 1.2 * s))
        canvas.create_line(2.2 * s, 13.4 * s, 12.2 * s, 13.4 * s, fill="#90a4ae", width=max(1.1, 1.3 * s), capstyle=tk.ROUND)
    elif kind == "kotlin":
        canvas.create_polygon(2.0 * s, 2.0 * s, 14.0 * s, 2.0 * s, 8.0 * s, 8.0 * s, 14.0 * s, 14.0 * s, 2.0 * s, 14.0 * s, fill="#7f52ff", outline="")
        canvas.create_polygon(2.0 * s, 2.0 * s, 8.4 * s, 2.0 * s, 2.0 * s, 8.4 * s, fill="#ff7043", outline="")
    elif kind == "scala":
        for y in (3.0, 6.8, 10.6):
            canvas.create_polygon(3.2 * s, (y + 1.0) * s, 12.8 * s, (y - 0.6) * s, 12.8 * s, (y + 1.8) * s, 3.2 * s, (y + 3.4) * s, fill="#dc322f", outline="")
    elif kind == "gradle":
        _draw_rounded_rect(canvas, 1.6 * s, 1.6 * s, 14.4 * s, 14.4 * s, 3.4 * s, fill="#00897b", outline="#4db6ac", width=max(0.8, 0.9 * s))
        canvas.create_text(8.1 * s, 8.3 * s, text="G", fill="#ffffff", font=(ff, _px(9.2), "bold"))
    elif kind == "ruby":
        canvas.create_polygon(4.2 * s, 2.8 * s, 11.8 * s, 2.8 * s, 14.4 * s, 6.4 * s, 8.0 * s, 13.8 * s, 1.6 * s, 6.4 * s, fill="#e53935", outline="")
        canvas.create_polygon(4.2 * s, 2.8 * s, 11.8 * s, 2.8 * s, 10.0 * s, 6.4 * s, 6.0 * s, 6.4 * s, fill="#ff6f60", outline="")
        canvas.create_line(1.6 * s, 6.4 * s, 14.4 * s, 6.4 * s, fill="#ff9e91", width=max(0.7, 0.75 * s))
    elif kind == "php":
        canvas.create_oval(1.0 * s, 3.4 * s, 15.0 * s, 12.6 * s, fill="#777bb3", outline="#9fa8da", width=max(0.7, 0.8 * s))
        canvas.create_text(8.0 * s, 8.2 * s, text="PHP", fill="#ffffff", font=(ff, _px(5.6), "bold"))
    elif kind == "swift":
        canvas.create_polygon(
            2.2 * s, 10.6 * s, 6.8 * s, 10.2 * s, 3.2 * s, 4.4 * s, 8.2 * s, 7.6 * s,
            5.6 * s, 2.6 * s, 11.2 * s, 7.6 * s, 12.6 * s, 4.0 * s, 13.8 * s, 10.8 * s,
            11.4 * s, 13.6 * s, 5.2 * s, 13.2 * s,
            fill="#fa7343", outline="", smooth=True,
        )
    elif kind == "dart":
        canvas.create_polygon(4.0 * s, 4.2 * s, 10.6 * s, 1.8 * s, 14.0 * s, 5.6 * s, 12.0 * s, 12.2 * s, 5.8 * s, 14.2 * s, 2.0 * s, 10.4 * s, fill="#01579b", outline="")
        canvas.create_polygon(4.0 * s, 4.2 * s, 12.2 * s, 4.2 * s, 12.2 * s, 12.0 * s, 4.0 * s, 12.0 * s, fill="#40c4ff", outline="")
        canvas.create_polygon(4.0 * s, 4.2 * s, 10.6 * s, 1.8 * s, 12.2 * s, 4.2 * s, fill="#29b6f6", outline="")
    elif kind == "sql":
        for y in (9.0, 6.0, 3.0):
            canvas.create_oval(2.8 * s, y * s, 13.2 * s, (y + 3.8) * s, fill="#f59e0b", outline="#ffe082", width=max(0.7, 0.8 * s))
    elif kind == "graphql":
        canvas.create_polygon(8.0 * s, 1.5 * s, 13.6 * s, 4.7 * s, 13.6 * s, 11.3 * s, 8.0 * s, 14.5 * s, 2.4 * s, 11.3 * s, 2.4 * s, 4.7 * s, fill="", outline="#e535ab", width=max(1.1, 1.2 * s))
        canvas.create_polygon(8.0 * s, 2.5 * s, 12.8 * s, 10.8 * s, 3.2 * s, 10.8 * s, fill="", outline="#e535ab", width=max(0.9, 1.0 * s))
    elif kind == "prisma":
        canvas.create_polygon(8.0 * s, 1.6 * s, 13.6 * s, 12.8 * s, 3.0 * s, 14.2 * s, fill="#2dd4bf", outline="")
        canvas.create_line(8.2 * s, 3.6 * s, 6.2 * s, 12.6 * s, fill=bg, width=max(1.0, 1.2 * s), tags="cutout")
    elif kind == "proto":
        _draw_rounded_rect(canvas, 1.6 * s, 1.6 * s, 14.4 * s, 14.4 * s, 2.8 * s, fill="#1a2f47", outline="#4fc3f7", width=max(0.9, 1.0 * s))
        canvas.create_text(8.1 * s, 8.3 * s, text="PB", fill="#4fc3f7", font=(ff, _px(7.0), "bold"))
    elif kind in ("shell", "powershell"):
        accent = "#4ade80" if kind == "shell" else "#38bdf8"
        bg_box = "#1c2833" if kind == "shell" else "#102840"
        _draw_rounded_rect(canvas, 1.2 * s, 2.4 * s, 14.8 * s, 13.6 * s, 2.2 * s, fill=bg_box, outline=accent, width=max(0.9, 1.05 * s))
        canvas.create_line(3.8 * s, 5.6 * s, 6.8 * s, 8.0 * s, 3.8 * s, 10.4 * s, fill=accent, width=max(1.2, 1.45 * s), capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(8.0 * s, 10.4 * s, 12.0 * s, 10.4 * s, fill=accent, width=max(1.2, 1.45 * s), capstyle=tk.ROUND)
    elif kind == "docker":
        for bx, by in ((2.6, 8.2), (5.9, 8.2), (9.2, 8.2), (5.9, 5.1), (9.2, 5.1), (9.2, 2.0)):
            canvas.create_rectangle(bx * s, by * s, (bx + 2.6) * s, (by + 2.4) * s, fill="#2496ed", outline="")
        canvas.create_line(1.6 * s, 11.8 * s, 14.4 * s, 11.8 * s, fill="#64b5f6", width=max(1.3, 1.6 * s), capstyle=tk.ROUND)
    elif kind == "cmake":
        canvas.create_polygon(8.0 * s, 1.6 * s, 8.4 * s, 9.6 * s, 1.8 * s, 13.6 * s, fill="#1e88e5", outline="")
        canvas.create_polygon(8.0 * s, 1.6 * s, 14.2 * s, 13.6 * s, 8.4 * s, 9.6 * s, fill="#e53935", outline="")
        canvas.create_polygon(1.8 * s, 13.6 * s, 8.4 * s, 9.6 * s, 14.2 * s, 13.6 * s, fill="#43a047", outline="")
    elif kind == "make":
        canvas.create_oval(3.2 * s, 3.2 * s, 12.8 * s, 12.8 * s, fill="#ef5350", outline="")
        for deg in range(0, 360, 60):
            rad = math.radians(deg)
            canvas.create_line(8.0 * s + 4.0 * s * math.cos(rad), 8.0 * s + 4.0 * s * math.sin(rad), 8.0 * s + 6.5 * s * math.cos(rad), 8.0 * s + 6.5 * s * math.sin(rad), fill="#ef5350", width=max(1.5, 2.0 * s), capstyle=tk.ROUND)
        canvas.create_oval(5.7 * s, 5.7 * s, 10.3 * s, 10.3 * s, fill=bg, outline="", tags="cutout")
    elif kind == "config":
        canvas.create_oval(3.2 * s, 3.2 * s, 12.8 * s, 12.8 * s, fill="#90a4ae", outline="")
        for deg in range(0, 360, 60):
            rad = math.radians(deg)
            canvas.create_line(8.0 * s + 4.0 * s * math.cos(rad), 8.0 * s + 4.0 * s * math.sin(rad), 8.0 * s + 6.4 * s * math.cos(rad), 8.0 * s + 6.4 * s * math.sin(rad), fill="#90a4ae", width=max(1.5, 1.9 * s), capstyle=tk.ROUND)
        canvas.create_oval(5.7 * s, 5.7 * s, 10.3 * s, 10.3 * s, fill=bg, outline="", tags="cutout")
    elif kind == "git":
        canvas.create_polygon(8.0 * s, 1.2 * s, 14.8 * s, 8.0 * s, 8.0 * s, 14.8 * s, 1.2 * s, 8.0 * s, fill="#f05032", outline="")
        canvas.create_line(6.2 * s, 4.6 * s, 8.2 * s, 6.6 * s, 8.2 * s, 11.4 * s, fill="#ffffff", width=max(1.0, 1.2 * s))
        canvas.create_line(8.2 * s, 6.6 * s, 10.4 * s, 8.6 * s, fill="#ffffff", width=max(1.0, 1.2 * s))
        for dx, dy in ((8.2, 6.6), (8.2, 11.4), (10.4, 8.6)):
            canvas.create_oval((dx - 1.1) * s, (dy - 1.1) * s, (dx + 1.1) * s, (dy + 1.1) * s, fill="#ffffff", outline="")
    elif kind == "xml":
        lw = max(1.2, 1.45 * s)
        canvas.create_line(5.4 * s, 4.4 * s, 1.8 * s, 8.0 * s, 5.4 * s, 11.6 * s, fill="#66bb6a", width=lw, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(10.6 * s, 4.4 * s, 14.2 * s, 8.0 * s, 10.6 * s, 11.6 * s, fill="#66bb6a", width=lw, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(9.0 * s, 3.6 * s, 7.0 * s, 12.4 * s, fill="#a5d6a7", width=max(1.0, 1.15 * s), capstyle=tk.ROUND)
    elif kind == "svg":
        canvas.create_polygon(8.0 * s, 2.2 * s, 13.6 * s, 12.6 * s, 2.4 * s, 12.6 * s, fill="", outline="#ffb300", width=max(1.1, 1.3 * s))
        for dx, dy in ((8.0, 2.2), (13.6, 12.6), (2.4, 12.6)):
            canvas.create_oval((dx - 1.5) * s, (dy - 1.5) * s, (dx + 1.5) * s, (dy + 1.5) * s, fill="#ffca28", outline="")
    elif kind == "lua":
        canvas.create_oval(2.0 * s, 2.4 * s, 13.2 * s, 13.6 * s, fill="#3f51b5", outline="")
        canvas.create_oval(8.0 * s, 4.2 * s, 11.2 * s, 7.4 * s, fill=bg, outline="", tags="cutout")
        canvas.create_oval(11.4 * s, 1.5 * s, 14.4 * s, 4.5 * s, fill="#7986cb", outline="")
    elif kind == "r":
        canvas.create_oval(1.6 * s, 2.4 * s, 14.4 * s, 13.6 * s, fill="#1976d2", outline="#64b5f6", width=max(0.8, 0.9 * s))
        canvas.create_text(8.2 * s, 8.2 * s, text="R", fill="#ffffff", font=(ff, _px(8.8), "bold"))
    elif kind == "julia":
        canvas.create_oval(5.8 * s, 1.8 * s, 10.2 * s, 6.2 * s, fill="#389826", outline="")
        canvas.create_oval(2.0 * s, 8.8 * s, 6.4 * s, 13.2 * s, fill="#cb3c33", outline="")
        canvas.create_oval(9.6 * s, 8.8 * s, 14.0 * s, 13.2 * s, fill="#9558b2", outline="")
    elif kind == "elixir":
        canvas.create_polygon(8.0 * s, 1.4 * s, 12.8 * s, 9.6 * s, 11.4 * s, 13.4 * s, 8.0 * s, 14.6 * s, 4.6 * s, 13.4 * s, 3.2 * s, 9.6 * s, fill="#9c27b0", outline="", smooth=True)
    elif kind == "haskell":
        lw = max(1.2, 1.45 * s)
        canvas.create_line(1.8 * s, 3.4 * s, 5.2 * s, 8.0 * s, 1.8 * s, 12.6 * s, fill="#7e57c2", width=lw, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(5.2 * s, 3.4 * s, 8.8 * s, 8.0 * s, 5.2 * s, 12.6 * s, fill="#b39ddb", width=lw, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        canvas.create_line(8.8 * s, 8.0 * s, 11.8 * s, 12.6 * s, fill="#b39ddb", width=lw, capstyle=tk.ROUND)
        canvas.create_line(9.8 * s, 7.0 * s, 14.2 * s, 7.0 * s, fill="#7e57c2", width=max(1.0, 1.15 * s), capstyle=tk.ROUND)
        canvas.create_line(10.8 * s, 9.8 * s, 14.2 * s, 9.8 * s, fill="#7e57c2", width=max(1.0, 1.15 * s), capstyle=tk.ROUND)
    elif kind == "zig":
        canvas.create_line(2.2 * s, 4.0 * s, 13.4 * s, 4.0 * s, 2.8 * s, 12.0 * s, 13.8 * s, 12.0 * s, fill="#f7a41d", width=max(1.6, 2.1 * s), capstyle=tk.ROUND, joinstyle=tk.ROUND)
    elif kind == "terraform":
        for bx, by in ((2.0, 2.2), (6.1, 4.5), (10.2, 2.2), (6.1, 9.0)):
            canvas.create_rectangle(bx * s, by * s, (bx + 3.4) * s, (by + 3.6) * s, fill="#7b42bc", outline="#b39ddb", width=max(0.5, 0.55 * s))
    elif kind == "nix":
        for deg in (0, 60, 120):
            rad = math.radians(deg)
            canvas.create_line(8.0 * s - 6.0 * s * math.cos(rad), 8.0 * s - 6.0 * s * math.sin(rad), 8.0 * s + 6.0 * s * math.cos(rad), 8.0 * s + 6.0 * s * math.sin(rad), fill="#7ebae4", width=max(1.2, 1.45 * s), capstyle=tk.ROUND)
    elif kind == "solidity":
        canvas.create_polygon(8.0 * s, 1.4 * s, 12.6 * s, 8.0 * s, 8.0 * s, 14.6 * s, 3.4 * s, 8.0 * s, fill="#78909c", outline="#cfd8dc", width=max(0.7, 0.75 * s))
    elif kind == "diff":
        canvas.create_line(4.4 * s, 5.4 * s, 11.6 * s, 5.4 * s, fill="#4ade80", width=max(1.3, 1.6 * s), capstyle=tk.ROUND)
        canvas.create_line(8.0 * s, 2.0 * s, 8.0 * s, 8.8 * s, fill="#4ade80", width=max(1.3, 1.6 * s), capstyle=tk.ROUND)
        canvas.create_line(4.4 * s, 12.4 * s, 11.6 * s, 12.4 * s, fill="#f87171", width=max(1.3, 1.6 * s), capstyle=tk.ROUND)
    elif kind == "lock":
        canvas.create_arc(4.4 * s, 1.8 * s, 11.6 * s, 9.6 * s, start=0, extent=180, style="arc", outline="#ffca28", width=max(1.3, 1.55 * s))
        _draw_rounded_rect(canvas, 3.0 * s, 6.2 * s, 13.0 * s, 14.2 * s, 1.8 * s, fill="#ffca28", outline="")
        canvas.create_oval(7.0 * s, 9.1 * s, 9.0 * s, 11.3 * s, fill=bg, outline="", tags="cutout")
    elif kind == "license":
        canvas.create_polygon(8.0 * s, 1.6 * s, 13.2 * s, 3.8 * s, 12.6 * s, 9.6 * s, 8.0 * s, 14.4 * s, 3.4 * s, 9.6 * s, 2.8 * s, 3.8 * s, fill="#fbc02d", outline="")
        canvas.create_oval(6.0 * s, 5.6 * s, 10.0 * s, 9.6 * s, fill=bg, outline="", tags="cutout")
    elif kind == "readme":
        canvas.create_oval(1.6 * s, 1.6 * s, 14.4 * s, 14.4 * s, fill="#1e88e5", outline="#64b5f6", width=max(0.7, 0.8 * s))
        canvas.create_text(8.0 * s, 8.2 * s, text="i", fill="#ffffff", font=(ff, _px(9.8), "bold"))
    elif kind == "shader":
        canvas.create_polygon(8.0 * s, 1.6 * s, 13.6 * s, 4.8 * s, 13.6 * s, 11.2 * s, 8.0 * s, 14.4 * s, 2.4 * s, 11.2 * s, 2.4 * s, 4.8 * s, fill="#7c4dff", outline="#b388ff", width=max(0.7, 0.75 * s))
        canvas.create_polygon(8.0 * s, 1.6 * s, 13.6 * s, 4.8 * s, 8.0 * s, 8.0 * s, 2.4 * s, 4.8 * s, fill="#38bdf8", outline="")
    elif kind == "csv":
        _draw_rounded_rect(canvas, 1.8 * s, 2.2 * s, 14.2 * s, 13.8 * s, 1.6 * s, fill="#163022", outline="#66bb6a", width=max(0.9, 1.05 * s))
        for y in (6.1, 10.0):
            canvas.create_line(2.0 * s, y * s, 14.0 * s, y * s, fill="#66bb6a", width=max(0.7, 0.85 * s))
        canvas.create_line(6.2 * s, 2.4 * s, 6.2 * s, 13.6 * s, fill="#66bb6a", width=max(0.7, 0.85 * s))
        canvas.create_line(10.1 * s, 2.4 * s, 10.1 * s, 13.6 * s, fill="#66bb6a", width=max(0.7, 0.85 * s))
    elif kind == "txt":
        canvas.create_polygon(3.0 * s, 1.6 * s, 10.4 * s, 1.6 * s, 13.2 * s, 4.4 * s, 13.2 * s, 14.4 * s, 3.0 * s, 14.4 * s, fill="", outline="#90a4ae", width=max(1.0, 1.15 * s))
        canvas.create_line(10.4 * s, 1.6 * s, 10.4 * s, 4.4 * s, 13.2 * s, 4.4 * s, fill="#90a4ae", width=max(0.9, 1.0 * s))
        for y, x2 in ((6.8, 10.8), (9.2, 10.8), (11.6, 8.6)):
            canvas.create_line(5.2 * s, y * s, x2 * s, y * s, fill="#b0bec5", width=max(0.9, 1.0 * s), capstyle=tk.ROUND)
    else:
        # Generic Material document icon
        canvas.create_polygon(3.0 * s, 1.6 * s, 10.4 * s, 1.6 * s, 13.2 * s, 4.4 * s, 13.2 * s, 14.4 * s, 3.0 * s, 14.4 * s, fill="#243044", outline="#78909c", width=max(0.9, 1.05 * s))
        canvas.create_polygon(10.4 * s, 1.6 * s, 13.2 * s, 4.4 * s, 10.4 * s, 4.4 * s, fill="#78909c", outline="")


# ---------------------------------------------------------------------------
# Splash Screen & Flat UI Primitives
# ---------------------------------------------------------------------------

def _lerp_hex(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"


def _ease_in_out_cubic(x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return 4.0 * x * x * x if x < 0.5 else 1.0 - ((-2.0 * x + 2.0) ** 3) / 2.0


def _bar_span(p: float, hs: float, he: float, ts: float, te: float) -> Tuple[float, float]:
    return (
        _ease_in_out_cubic((p - ts) / (te - ts)),
        _ease_in_out_cubic((p - hs) / (he - hs)),
    )


def _bar_gradient_color(u: float) -> str:
    if u < 0.50:
        return _lerp_hex("#0369a1", Theme.ACCENT, u / 0.50)
    if u < 0.82:
        return _lerp_hex(Theme.ACCENT, Theme.ACCENT_HOVER, (u - 0.50) / 0.32)
    return _lerp_hex(Theme.ACCENT_HOVER, Theme.TEAL, (u - 0.82) / 0.18)


class SplashScreen:
    """Centered frameless dark loading rectangle with logo, title, and infinite linear bar."""

    MIN_DISPLAY_MS = 650.0
    CYCLE_SECONDS = 1.65

    def __init__(
        self,
        root: tk.Tk,
        ui_font: str,
        title: str = "PatchDeck",
        subtitle: str = "Markdown Project Updater",
    ) -> None:
        self._root = root
        self._ui_font = ui_font
        self._closed = False
        self._fading = False
        self._anim_job: Optional[str] = None
        self._fade_job: Optional[str] = None
        self._t0 = time.perf_counter()

        self.win = tk.Toplevel(root, bg=Theme.BG_DEEP)
        self.win.withdraw()
        self.win.overrideredirect(True)

        self._has_alpha = False
        try:
            self.win.attributes("-alpha", 1.0)
            self._has_alpha = True
        except Exception:
            pass

        sw = max(640, self.win.winfo_screenwidth())
        sh = max(480, self.win.winfo_screenheight())
        self._w = min(420, max(320, sw - 40))
        self._h = min(228, max(200, sh - 40))
        x = (sw - self._w) // 2
        y = (sh - self._h) // 2
        self.win.geometry(f"{self._w}x{self._h}+{x}+{y}")

        self._canvas = tk.Canvas(
            self.win,
            width=self._w,
            height=self._h,
            bg=Theme.BG_DEEP,
            highlightthickness=0,
            bd=0,
        )
        self._canvas.pack(fill="both", expand=True)

        cx = self._w / 2.0
        bar_w = min(268.0, self._w - 96.0)
        self._bar_x1 = cx - bar_w / 2.0
        self._bar_x2 = cx + bar_w / 2.0
        self._bar_y = 170.0

        self._draw_static(cx, title, subtitle)
        self._draw_loading_bar(0.0)

        # Show immediately BEFORE heavy app initialization starts
        self.win.deiconify()
        self.win.lift()
        try:
            self.win.attributes("-topmost", True)
        except Exception:
            pass
        self.win.update_idletasks()
        self.win.update()

        self._schedule_next_frame()

    def _draw_static(self, cx: float, title: str, subtitle: str) -> None:
        c = self._canvas
        w, h = self._w, self._h
        card_bg = "#0f1522"

        c.create_rectangle(0, 0, w - 1, h - 1, fill=card_bg, outline="#2a3b56", width=1)
        c.create_rectangle(1, 1, w - 2, h - 2, fill="", outline="#182438", width=1)

        seg_count = 44
        span_w = w - 2
        for i in range(seg_count):
            sx1 = 1 + span_w * (i / seg_count)
            sx2 = 1 + span_w * ((i + 1) / seg_count) + 0.5
            mid_frac = (i + 0.5) / seg_count
            d = abs(mid_frac - 0.5) * 2.0
            if d < 0.28:
                col = _lerp_hex(Theme.TEAL, Theme.ACCENT, d / 0.28)
            elif d < 0.68:
                col = _lerp_hex(Theme.ACCENT, Theme.ACCENT_DARK, (d - 0.28) / 0.40)
            else:
                col = _lerp_hex(Theme.ACCENT_DARK, card_bg, (d - 0.68) / 0.32)
            c.create_rectangle(sx1, 1, min(w - 1, sx2), 3, fill=col, outline="")

        ly = 62.0
        _draw_rounded_rect(c, cx - 35, ly - 35, cx + 35, ly + 35, 19, fill="#101e30", outline="")
        _draw_rounded_rect(c, cx - 30, ly - 30, cx + 30, ly + 30, 16, fill="#0e2a42", outline="")
        _draw_rounded_rect(c, cx - 26, ly - 26, cx + 26, ly + 26, 13, fill=Theme.ACCENT_DARK, outline=Theme.ACCENT, width=2.0)
        c.create_line(
            cx - 12, ly - 9.5, cx + 1, ly, cx - 12, ly + 9.5,
            fill=Theme.ACCENT_HOVER, width=4.0, capstyle=tk.ROUND, joinstyle=tk.ROUND,
        )
        c.create_line(
            cx + 2, ly + 9.5, cx + 13.5, ly + 9.5,
            fill=Theme.BADGE_NEW, width=4.0, capstyle=tk.ROUND,
        )

        c.create_text(cx, 113, text=title, fill=Theme.TEXT, font=(self._ui_font, 18, "bold"))
        c.create_text(cx, 136, text=subtitle, fill=Theme.TEXT_SEC, font=(self._ui_font, 9))

        c.create_line(
            self._bar_x1 + 2.0, self._bar_y, self._bar_x2 - 2.0, self._bar_y,
            fill="#1c283d", width=4, capstyle=tk.ROUND,
        )

        self._status_item = c.create_text(
            cx, 193, text="Initializing workspace...",
            fill=Theme.TEXT_MUTED, font=(self._ui_font, 8),
        )

    def _draw_segment(self, s1: float, s2: float, glow_color: str) -> None:
        track_w = self._bar_x2 - self._bar_x1
        x1 = max(self._bar_x1, min(self._bar_x2, self._bar_x1 + track_w * s1))
        x2 = max(self._bar_x1, min(self._bar_x2, self._bar_x1 + track_w * s2))
        seg_w = x2 - x1
        if seg_w < 0.8:
            return

        c = self._canvas
        by = self._bar_y

        if seg_w >= 6.0:
            c.create_line(
                x1 + 3.0, by, x2 - 3.0, by,
                fill=glow_color, width=6, capstyle=tk.ROUND, tags="bar",
            )

        if seg_w <= 4.0:
            c.create_oval(
                x1, by - 2.0, x2, by + 2.0,
                fill=Theme.ACCENT, outline="", tags="bar",
            )
            return

        inner_l = x1 + 2.0
        inner_r = x2 - 2.0
        inner_w = inner_r - inner_l
        steps = max(4, min(14, int(inner_w / 6.0) + 1))
        for i in range(steps):
            u0 = i / steps
            u1 = (i + 1) / steps
            sx1 = inner_l + inner_w * u0
            sx2 = inner_l + inner_w * u1
            col = _bar_gradient_color((u0 + u1) * 0.5)
            c.create_line(sx1, by, sx2, by, fill=col, width=4, capstyle=tk.ROUND, tags="bar")

    def _draw_loading_bar(self, elapsed: float) -> None:
        self._canvas.delete("bar")
        p = (elapsed % self.CYCLE_SECONDS) / self.CYCLE_SECONDS
        t1, h1 = _bar_span(p, 0.00, 0.58, 0.14, 0.78)
        t2, h2 = _bar_span(p, 0.46, 0.86, 0.58, 1.00)
        self._draw_segment(t1, h1, "#0f2e46")
        self._draw_segment(t2, h2, "#10283d")

    def _schedule_next_frame(self) -> None:
        if self._closed or not self.win.winfo_exists():
            return
        self._anim_job = self.win.after(16, self._animate)

    def _animate(self) -> None:
        self._anim_job = None
        if self._closed or not self.win.winfo_exists():
            return
        self._draw_loading_bar(time.perf_counter() - self._t0)
        self._schedule_next_frame()

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self._t0) * 1000.0

    def set_status(self, text: str) -> None:
        if self._closed or not self.win.winfo_exists():
            return
        try:
            self._canvas.itemconfigure(self._status_item, text=text)
        except tk.TclError:
            pass

    def lift_top(self) -> None:
        if self._closed or not self.win.winfo_exists():
            return
        try:
            self.win.lift()
            self.win.attributes("-topmost", True)
        except Exception:
            pass

    def fade_out_and_close(self, on_done: Optional[Callable[[], None]] = None) -> None:
        if self._closed or self._fading:
            return
        self._fading = True

        if not self._has_alpha:
            def _direct_close() -> None:
                self._fade_job = None
                self.destroy_immediately()
                if on_done is not None:
                    on_done()

            self._fade_job = self.win.after(80, _direct_close)
            return

        total_steps = 9
        step_ms = 20

        def _step(idx: int) -> None:
            self._fade_job = None
            if self._closed or not self.win.winfo_exists():
                return
            alpha = max(0.0, 1.0 - (idx / total_steps))
            if idx >= total_steps:
                self.destroy_immediately()
                if on_done is not None:
                    on_done()
                return
            try:
                self.win.attributes("-alpha", alpha)
            except Exception:
                self.destroy_immediately()
                if on_done is not None:
                    on_done()
                return
            self._fade_job = self.win.after(step_ms, lambda: _step(idx + 1))

        _step(1)

    def destroy_immediately(self) -> None:
        if self._closed:
            return
        self._closed = True
        for attr in ("_anim_job", "_fade_job"):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.win.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)
        try:
            if self.win.winfo_exists():
                self.win.destroy()
        except Exception:
            pass


class FlatButton(tk.Frame):
    def __init__(
        self, master: tk.Misc, text: str, command: Optional[Callable[[], None]] = None,
        bg: str = Theme.BG_ELEVATED, hover_bg: str = Theme.BG_BTN_HOVER, fg: str = Theme.TEXT,
        border: str = Theme.BORDER, hover_border: Optional[str] = None,
        font: Optional[Tuple] = None, padx: int = 12, pady: int = 5, disabled: bool = False,
    ) -> None:
        super().__init__(master, bg=border, bd=0, highlightthickness=0)
        self._bg, self._hover_bg, self._fg = bg, hover_bg, fg
        self._border, self._hover_border = border, hover_border or Theme.BORDER_BRIGHT
        self._command, self._disabled, self._pressed = command, disabled, False
        self.label = tk.Label(self, text=text, bg=bg, fg=(Theme.TEXT_MUTED if disabled else fg), font=font, padx=padx, pady=pady, cursor=("arrow" if disabled else "hand2"))
        self.label.pack(fill="both", expand=True, padx=1, pady=1)
        for w in (self, self.label):
            w.bind("<Enter>", self._on_enter)
            w.bind("<Leave>", self._on_leave)
            w.bind("<ButtonPress-1>", self._on_press)
            w.bind("<ButtonRelease-1>", self._on_release)

    def _on_enter(self, _e: tk.Event) -> None:
        if not self._disabled:
            super().configure(bg=self._hover_border)
            self.label.configure(bg=self._hover_bg)

    def _on_leave(self, _e: tk.Event) -> None:
        super().configure(bg=self._border)
        self.label.configure(bg=self._bg)

    def _on_press(self, _e: tk.Event) -> None:
        if not self._disabled:
            self._pressed = True

    def _on_release(self, _e: tk.Event) -> None:
        if not self._disabled and self._pressed:
            self._pressed = False
            x, y = self.winfo_pointerxy()
            rx, ry = self.winfo_rootx(), self.winfo_rooty()
            if rx <= x <= rx + self.winfo_width() and ry <= y <= ry + self.winfo_height() and self._command:
                self._command()

    def set_text(self, text: str) -> None:
        self.label.configure(text=text)

    def set_style(
        self, text: Optional[str] = None, bg: Optional[str] = None, hover_bg: Optional[str] = None,
        fg: Optional[str] = None, border: Optional[str] = None, hover_border: Optional[str] = None,
        disabled: Optional[bool] = None,
    ) -> None:
        if bg is not None:
            self._bg = bg
        if hover_bg is not None:
            self._hover_bg = hover_bg
        if fg is not None:
            self._fg = fg
        if border is not None:
            self._border = border
        if hover_border is not None:
            self._hover_border = hover_border
        if disabled is not None:
            self._disabled = disabled
        if text is not None:
            self.label.configure(text=text)
        super().configure(bg=self._border)
        self.label.configure(bg=self._bg, fg=(Theme.TEXT_MUTED if self._disabled else self._fg), cursor=("arrow" if self._disabled else "hand2"))


def _configure_dark_ttk_styles(root: tk.Misc) -> None:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    for orient in ("Vertical", "Horizontal"):
        style.configure(f"Dark.{orient}.TScrollbar", troughcolor=Theme.BG_EDITOR, background="#2b374d", bordercolor=Theme.BG_EDITOR, arrowcolor=Theme.TEXT_MUTED, gripcount=0, relief="flat", width=9)
        style.map(f"Dark.{orient}.TScrollbar", background=[("active", "#415371"), ("pressed", Theme.ACCENT_BTN)])


def _fmt_size(nbytes: int) -> str:
    if nbytes >= 1024 * 1024:
        return f"{nbytes / (1024 * 1024):.1f} MB"
    if nbytes >= 1024:
        return f"{nbytes / 1024.0:.1f} KB"
    return f"{nbytes} B"


def _fmt_mtime(ts: float) -> str:
    dt = datetime.fromtimestamp(ts)
    today = datetime.now().date()
    if dt.date() == today:
        return f"Today {dt.strftime('%H:%M')}"
    if (today - dt.date()).days == 1:
        return f"Yesterday {dt.strftime('%H:%M')}"
    return dt.strftime("%Y-%m-%d")


def _is_hidden_entry(entry: os.DirEntry) -> bool:
    if entry.name.startswith("."):
        return True
    if os.name == "nt":
        try:
            st = entry.stat(follow_symlinks=False)
            if hasattr(st, "st_file_attributes") and (st.st_file_attributes & 0x2):
                return True
        except OSError:
            pass
    return False


# ---------------------------------------------------------------------------
# Persistent Settings (settings.ini)
# ---------------------------------------------------------------------------

def _default_settings_path() -> Path:
    if getattr(sys, "frozen", False):
        app_dir = Path(sys.executable).resolve().parent
    else:
        app_dir = Path(__file__).resolve().parent
    return app_dir / "settings.ini"


def _fallback_settings_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        return base / "PatchDeck" / "settings.ini"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "PatchDeck" / "settings.ini"
    base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    return base / "PatchDeck" / "settings.ini"


class SettingsManager:
    """Stdlib configparser-backed persistence for settings.ini."""

    DEFAULTS: Dict[str, Dict[str, str]] = {
        "general": {
            "create_backup": "true",
            "smart_match": "true",
            "keep_duplicates": "last",
            "include_unchanged": "false",
        },
        "diff": {
            "mode": "side",
            "context_only": "false",
        },
        "ui": {
            "sidebar_width": "345",
        },
        "explorer": {
            "filter_docs_only": "true",
            "show_hidden": "false",
            "sort_key": "name",
            "sort_asc": "true",
        },
        "paths": {
            "last_doc_dir": "",
            "recent_paths": "[]",
        },
    }

    def __init__(self, path: Optional[Path] = None) -> None:
        self._explicit_path = path is not None
        default_path = path if path is not None else _default_settings_path()
        fallback_path = _fallback_settings_path()
        if not self._explicit_path and not default_path.exists() and fallback_path.exists():
            self.path = fallback_path
        else:
            self.path = default_path
        self._parser = configparser.ConfigParser(interpolation=None)
        self._dirty = False
        self.load()

    @staticmethod
    def _is_valid_bool(raw: str) -> bool:
        return raw.strip().lower() in configparser.ConfigParser.BOOLEAN_STATES

    def load(self) -> None:
        self._parser = configparser.ConfigParser(interpolation=None)
        dirty = False
        if self.path.is_file():
            try:
                content = self.path.read_text(encoding="utf-8-sig")
                self._parser.read_string(content)
            except (configparser.Error, OSError, UnicodeDecodeError):
                self._parser = configparser.ConfigParser(interpolation=None)
                dirty = True
        else:
            dirty = True

        for section, items in self.DEFAULTS.items():
            if not self._parser.has_section(section):
                self._parser.add_section(section)
                dirty = True
            for key, default_val in items.items():
                if not self._parser.has_option(section, key):
                    self._parser.set(section, key, default_val)
                    dirty = True

        # Safely heal invalid manual edits back to defaults
        for section, key in (
            ("general", "create_backup"),
            ("general", "smart_match"),
            ("general", "include_unchanged"),
            ("diff", "context_only"),
            ("explorer", "filter_docs_only"),
            ("explorer", "show_hidden"),
            ("explorer", "sort_asc"),
        ):
            if not self._is_valid_bool(self._parser.get(section, key, fallback="")):
                self._parser.set(section, key, self.DEFAULTS[section][key])
                dirty = True

        for section, key, choices in (
            ("general", "keep_duplicates", {"last", "first"}),
            ("diff", "mode", {"side", "unified"}),
            ("explorer", "sort_key", {"name", "mtime", "size"}),
        ):
            if self._parser.get(section, key, fallback="").strip().lower() not in choices:
                self._parser.set(section, key, self.DEFAULTS[section][key])
                dirty = True

        try:
            sw = int(self._parser.get("ui", "sidebar_width", fallback="345").strip())
            clamped_sw = max(260, min(700, sw))
            if clamped_sw != sw:
                self._parser.set("ui", "sidebar_width", str(clamped_sw))
                dirty = True
        except ValueError:
            self._parser.set("ui", "sidebar_width", self.DEFAULTS["ui"]["sidebar_width"])
            dirty = True

        self._dirty = dirty
        if dirty:
            self.save()

    def _write_atomic(self, target: Path) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp_name: Optional[str] = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=str(target.parent),
                prefix=".settings_",
                suffix=".tmp",
                delete=False,
            ) as tmp:
                tmp_name = tmp.name
                self._parser.write(tmp)
                tmp.flush()
                try:
                    os.fsync(tmp.fileno())
                except OSError:
                    pass
            os.replace(tmp_name, target)
            tmp_name = None
        finally:
            if tmp_name is not None:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass

    def save(self, force: bool = False) -> bool:
        if not force and not self._dirty:
            return True
        try:
            self._write_atomic(self.path)
            self._dirty = False
            return True
        except OSError:
            if self._explicit_path:
                return False
            fb = _fallback_settings_path()
            if fb == self.path:
                return False
            try:
                self._write_atomic(fb)
                self.path = fb
                self._dirty = False
                return True
            except OSError:
                return False

    def get_bool(self, section: str, key: str, default: bool = False) -> bool:
        try:
            return self._parser.getboolean(section, key, fallback=default)
        except ValueError:
            return default

    def get_int(
        self,
        section: str,
        key: str,
        default: int = 0,
        min_val: Optional[int] = None,
        max_val: Optional[int] = None,
    ) -> int:
        try:
            val = int(self._parser.get(section, key, fallback=str(default)).strip())
        except (ValueError, configparser.Error):
            val = default
        if min_val is not None:
            val = max(min_val, val)
        if max_val is not None:
            val = min(max_val, val)
        return val

    def get_choice(self, section: str, key: str, choices: Tuple[str, ...], default: str) -> str:
        raw = self._parser.get(section, key, fallback=default).strip().lower()
        return raw if raw in choices else default

    def get_str(self, section: str, key: str, default: str = "") -> str:
        try:
            return self._parser.get(section, key, fallback=default).strip()
        except configparser.Error:
            return default

    def get_dir_path(self, section: str, key: str) -> Optional[Path]:
        raw = self.get_str(section, key, "")
        if not raw:
            return None
        try:
            p = Path(raw).expanduser().resolve()
            return p if p.is_dir() else None
        except OSError:
            return None

    def get_paths(self, section: str, key: str, max_items: int = 8) -> List[Path]:
        raw = self.get_str(section, key, "")
        if not raw:
            return []
        items: List[str] = []
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                items = [str(x) for x in parsed if isinstance(x, str)]
        except Exception:
            items = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        out: List[Path] = []
        for s in items:
            try:
                p = Path(s).expanduser().resolve()
                if p.exists() and p not in out:
                    out.append(p)
            except OSError:
                continue
            if len(out) >= max_items:
                break
        return out

    def _set_raw(self, section: str, key: str, value: str, save: bool = True) -> None:
        if not self._parser.has_section(section):
            self._parser.add_section(section)
        if self._parser.get(section, key, fallback=None) == value:
            return
        self._parser.set(section, key, value)
        self._dirty = True
        if save:
            self.save()

    def set_bool(self, section: str, key: str, value: bool, save: bool = True) -> None:
        self._set_raw(section, key, "true" if value else "false", save=save)

    def set_int(self, section: str, key: str, value: int, save: bool = True) -> None:
        self._set_raw(section, key, str(int(value)), save=save)

    def set_str(self, section: str, key: str, value: str, save: bool = True) -> None:
        self._set_raw(section, key, str(value), save=save)

    def set_paths(self, section: str, key: str, paths: List[Path], save: bool = True) -> None:
        self._set_raw(section, key, json.dumps([str(p) for p in paths], ensure_ascii=False), save=save)


# ---------------------------------------------------------------------------
# Compact, Zero-Flash Custom Dark File & Folder Explorer
# ---------------------------------------------------------------------------

class DarkFileExplorer(tk.Toplevel):
    MAX_VISIBLE_ROWS = 250
    MAX_DOC_SCAN_BYTES = 5 * 1024 * 1024

    def __init__(
        self,
        parent: tk.Misc,
        ui_font: str,
        mono_font: str,
        mode: str = "file",
        initial_dir: Optional[Path] = None,
        project_root: Optional[Path] = None,
        recent_paths: Optional[List[Path]] = None,
        settings: Optional[SettingsManager] = None,
    ) -> None:
        super().__init__(parent, bg=Theme.BG_DEEP, bd=0, highlightthickness=0)
        has_alpha = _prepare_hidden_modal(self)

        self._alive = True
        self.result: Optional[Path] = None
        self.mode = mode
        self.ui_font = ui_font
        self.mono_font = mono_font
        self.project_root = project_root
        self.recent_paths = list(recent_paths or [])
        self.settings = settings

        start = (initial_dir if (initial_dir and initial_dir.is_dir()) else Path.cwd()).resolve()
        self.current_dir = start
        self.history: List[Path] = [start]
        self.hist_idx = 0

        if mode == "file":
            self.filter_docs_only = (
                settings.get_bool("explorer", "filter_docs_only", True)
                if settings is not None else True
            )
        else:
            self.filter_docs_only = False
        self.show_hidden = (
            settings.get_bool("explorer", "show_hidden", False)
            if settings is not None else False
        )
        self.sort_key = (
            settings.get_choice("explorer", "sort_key", ("name", "mtime", "size"), "name")
            if settings is not None else "name"
        )
        self.sort_asc = (
            settings.get_bool("explorer", "sort_asc", True)
            if settings is not None else True
        )
        self.path_edit_mode = False
        self.search_var = tk.StringVar(value="")
        self.path_var = tk.StringVar(value=str(start))

        self.entries: List[Dict] = []
        self.selected_idx: Optional[int] = None
        self._row_refs: List[Dict] = []
        self._preview_cache: Dict[Path, Tuple[str, str]] = {}
        self._doc_parse_cache: Dict[Tuple[Path, int, float], Tuple[Optional[int], List[str]]] = {}
        self._rows_by_cache_key: Dict[Tuple[Path, int, float], List[int]] = {}
        self._doc_result_queue: queue.Queue = queue.Queue()
        self._scan_gen = 0
        self._doc_poll_job: Optional[str] = None
        self._search_job: Optional[str] = None
        self._creating_folder = False

        self.title("Open .md / .txt Specification" if mode == "file" else "Select Target Project Root Directory")
        self.minsize(700, 400)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        self._build_ui()
        self._bind_keys()
        self._load_directory(start, push_history=False)
        self.search_var.trace_add("write", self._on_search_changed)

        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        target_w = min(940, max(740, int(sw * 0.76)))
        target_h = min(520, max(420, int(sh * 0.68)))
        _reveal_modal_smooth(self, parent, target_w, target_h, has_alpha, focus_target=self)
        self.wait_window(self)

    def destroy(self) -> None:
        self._alive = False
        for attr in ("_search_job", "_doc_poll_job"):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)
        try:
            self.grab_release()
        except tk.TclError:
            pass
        super().destroy()

    def _build_ui(self) -> None:
        self.nav_bar = tk.Frame(self, bg=Theme.BG_SIDEBAR, padx=10, pady=8)
        self.nav_bar.pack(fill="x")
        tk.Frame(self, bg=Theme.BORDER, height=1).pack(fill="x")

        self.btn_back = FlatButton(self.nav_bar, "←", self._go_back, bg=Theme.BG_CARD, font=(self.ui_font, 9, "bold"), padx=8, pady=3)
        self.btn_back.pack(side="left", padx=(0, 3))
        self.btn_fwd = FlatButton(self.nav_bar, "→", self._go_forward, bg=Theme.BG_CARD, font=(self.ui_font, 9, "bold"), padx=8, pady=3)
        self.btn_fwd.pack(side="left", padx=(0, 3))
        FlatButton(self.nav_bar, "↑", self._go_up, bg=Theme.BG_CARD, font=(self.ui_font, 9, "bold"), padx=8, pady=3).pack(side="left", padx=(0, 3))
        FlatButton(self.nav_bar, "⌂", lambda: self._load_directory(Path.home()), bg=Theme.BG_CARD, font=(self.ui_font, 9), padx=8, pady=3).pack(side="left", padx=(0, 3))
        FlatButton(self.nav_bar, "↻", self._refresh_directory, bg=Theme.BG_CARD, font=(self.ui_font, 9), padx=8, pady=3).pack(side="left", padx=(0, 8))

        self.btn_path_edit = FlatButton(self.nav_bar, "✎", self._toggle_path_edit, bg=Theme.BG_CARD, font=(self.ui_font, 9), padx=8, pady=3)
        self.btn_path_edit.pack(side="right", padx=(6, 0))

        self.addr_wrap = tk.Frame(self.nav_bar, bg=Theme.BG_INPUT, highlightthickness=1, highlightbackground=Theme.BORDER, height=30)
        self.addr_wrap.pack(side="left", fill="x", expand=True)
        self.addr_wrap.pack_propagate(False)

        self.breadcrumb_frame = tk.Frame(self.addr_wrap, bg=Theme.BG_INPUT)
        self.breadcrumb_frame.pack(fill="both", expand=True, padx=4)
        self.path_entry = tk.Entry(
            self.addr_wrap, textvariable=self.path_var, bg=Theme.BG_INPUT, fg=Theme.TEXT,
            insertbackground=Theme.ACCENT, relief="flat", bd=0, font=(self.mono_font, 9),
        )
        self.path_entry.bind("<Return>", self._on_path_entry_submit)
        self.path_entry.bind("<Escape>", lambda _e: self._set_path_edit_mode(False))

        footer = tk.Frame(self, bg=Theme.BG_SIDEBAR, padx=12, pady=8)
        footer.pack(fill="x", side="bottom")
        tk.Frame(self, bg=Theme.BORDER, height=1).pack(fill="x", side="bottom")

        primary_lbl = "Open File" if self.mode == "file" else "Select Folder"
        self.btn_confirm = FlatButton(
            footer, primary_lbl, self._confirm,
            bg=(Theme.ACCENT_BTN if self.mode == "file" else Theme.GREEN_BTN),
            hover_bg=(Theme.ACCENT_BTN_HOVER if self.mode == "file" else Theme.GREEN_BTN_HOVER),
            fg="#ffffff", border=(Theme.ACCENT if self.mode == "file" else "#22c55e"),
            font=(self.ui_font, 9, "bold"), padx=16, pady=5,
        )
        self.btn_confirm.pack(side="right", padx=(8, 0))
        FlatButton(footer, "Cancel", self.destroy, font=(self.ui_font, 9), padx=12, pady=5).pack(side="right")

        if self.mode == "dir":
            FlatButton(footer, "+ New Folder", self._toggle_new_folder_bar, bg=Theme.BG_CARD, fg=Theme.ACCENT, border=Theme.ACCENT_DARK, font=(self.ui_font, 8, "bold"), padx=10, pady=5).pack(side="left", padx=(0, 10))

        self.sel_footer_lbl = tk.Label(footer, text="", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_SEC, font=(self.mono_font, 8), anchor="w")
        self.sel_footer_lbl.pack(side="left", fill="x", expand=True)

        self.new_folder_bar = tk.Frame(self, bg=Theme.BG_ELEVATED, padx=12, pady=6)
        tk.Label(self.new_folder_bar, text="New folder:", bg=Theme.BG_ELEVATED, fg=Theme.TEXT, font=(self.ui_font, 9)).pack(side="left", padx=(0, 6))
        self.new_folder_var = tk.StringVar(value="")
        nf_wrap = tk.Frame(self.new_folder_bar, bg=Theme.BG_INPUT, highlightthickness=1, highlightbackground=Theme.ACCENT)
        nf_wrap.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.new_folder_entry = tk.Entry(nf_wrap, textvariable=self.new_folder_var, bg=Theme.BG_INPUT, fg=Theme.TEXT, insertbackground=Theme.ACCENT, relief="flat", bd=0, font=(self.mono_font, 9))
        self.new_folder_entry.pack(fill="x", padx=6, pady=3)
        self.new_folder_entry.bind("<Return>", lambda _e: self._create_new_folder())
        self.new_folder_entry.bind("<Escape>", lambda _e: self._hide_new_folder_bar())
        FlatButton(self.new_folder_bar, "Create", self._create_new_folder, bg=Theme.GREEN_BTN, hover_bg=Theme.GREEN_BTN_HOVER, fg="#ffffff", border="#22c55e", font=(self.ui_font, 8, "bold"), padx=10, pady=3).pack(side="left", padx=(0, 4))
        FlatButton(self.new_folder_bar, "Cancel", self._hide_new_folder_bar, font=(self.ui_font, 8), padx=8, pady=3).pack(side="left")

        body = tk.Frame(self, bg=Theme.BG_DEEP)
        body.pack(fill="both", expand=True)

        places = tk.Frame(body, bg=Theme.BG_SIDEBAR, width=155)
        places.pack(side="left", fill="y")
        places.pack_propagate(False)
        tk.Frame(body, bg=Theme.BORDER, width=1).pack(side="left", fill="y")

        tk.Label(places, text="PLACES", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7, "bold"), anchor="w", padx=12, pady=8).pack(fill="x")
        quick: List[Tuple[str, Path]] = [("◈  Current", Path.cwd().resolve())]
        if self.project_root and self.project_root.is_dir() and self.project_root != Path.cwd().resolve():
            quick.append(("⬡  Project", self.project_root))
        home = Path.home()
        quick.append(("⌂  Home", home))
        for label, name in [("▣  Desktop", "Desktop"), ("▤  Documents", "Documents"), ("⇩  Downloads", "Downloads")]:
            if (home / name).is_dir():
                quick.append((label, home / name))
        for lbl, target in quick:
            self._add_place_item(places, lbl, target)

        rec_dirs: List[Path] = []
        for rp in self.recent_paths:
            d = rp if rp.is_dir() else rp.parent
            if d.is_dir() and d not in rec_dirs and d not in [t for _, t in quick]:
                rec_dirs.append(d)
        if rec_dirs:
            tk.Label(places, text="RECENT", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7, "bold"), anchor="w", padx=12, pady=6).pack(fill="x", pady=(4, 0))
            for rd in rec_dirs[:3]:
                nm = rd.name or str(rd)
                self._add_place_item(places, f"↺  {nm[:14] + '…' if len(nm) > 15 else nm}", rd)

        tk.Label(places, text="SYSTEM", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7, "bold"), anchor="w", padx=12, pady=6).pack(fill="x", pady=(4, 0))
        if os.name == "nt":
            for code in range(65, 91):
                drv = Path(f"{chr(code)}:\\")
                if drv.exists():
                    self._add_place_item(places, f"▤  ({chr(code)}:)", drv)
        else:
            self._add_place_item(places, "▤  Root (/)", Path("/"))

        tk.Frame(body, bg=Theme.BORDER, width=1).pack(side="right", fill="y")
        self.preview_panel = tk.Frame(body, bg=Theme.BG_SIDEBAR, width=245)
        self.preview_panel.pack(side="right", fill="y")
        self.preview_panel.pack_propagate(False)

        tk.Label(self.preview_panel, text="PREVIEW", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7, "bold"), anchor="w", padx=12, pady=8).pack(fill="x")
        self.prev_title = tk.Label(self.preview_panel, text="Select an item", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT, font=(self.ui_font, 9, "bold"), anchor="w", justify="left", wraplength=220, padx=12)
        self.prev_title.pack(fill="x")
        self.prev_meta = tk.Label(self.preview_panel, text="", bg=Theme.BG_SIDEBAR, fg=Theme.ACCENT, font=(self.ui_font, 7), anchor="w", justify="left", wraplength=220, padx=12, pady=3)
        self.prev_meta.pack(fill="x")

        prev_box = tk.Frame(self.preview_panel, bg=Theme.BG_EDITOR, highlightthickness=1, highlightbackground=Theme.BORDER, highlightcolor=Theme.BORDER)
        prev_box.pack(fill="both", expand=True, padx=10, pady=(4, 10))
        prev_vsb = ttk.Scrollbar(prev_box, orient="vertical", style="Dark.Vertical.TScrollbar")
        self.prev_text = tk.Text(
            prev_box, bg=Theme.BG_EDITOR, fg=Theme.TEXT_SEC, font=(self.mono_font, 8),
            relief="flat", bd=0, padx=6, pady=6, wrap="word", state="disabled",
            highlightthickness=0, selectbackground=Theme.SEL_BG,
            yscrollcommand=prev_vsb.set,
        )
        prev_vsb.configure(command=self.prev_text.yview)
        prev_vsb.pack(side="right", fill="y")
        self.prev_text.pack(side="left", fill="both", expand=True)
        self.prev_text.bind("<Button-4>", lambda _e: self.prev_text.yview_scroll(-3, "units"))
        self.prev_text.bind("<Button-5>", lambda _e: self.prev_text.yview_scroll(3, "units"))

        center = tk.Frame(body, bg=Theme.BG_DEEP)
        center.pack(side="left", fill="both", expand=True)

        sub = tk.Frame(center, bg=Theme.BG_CARD, padx=10, pady=6)
        sub.pack(fill="x")
        self.btn_hidden = FlatButton(sub, "Hidden: OFF", self._toggle_hidden, bg=Theme.BG_ELEVATED, fg=Theme.TEXT_MUTED, font=(self.ui_font, 8), padx=7, pady=2)
        self.btn_hidden.pack(side="right", padx=(5, 0))
        self._sync_hidden_button()
        if self.mode == "file":
            self.btn_ext_filter = FlatButton(sub, "*.md / *.txt", self._toggle_ext_filter, bg=Theme.ACCENT_DARK, fg=Theme.ACCENT_HOVER, border=Theme.ACCENT, font=(self.ui_font, 8, "bold"), padx=8, pady=2)
            self.btn_ext_filter.pack(side="right", padx=(5, 0))
            self._sync_ext_filter_button()

        sw = tk.Frame(sub, bg=Theme.BG_INPUT, highlightthickness=1, highlightbackground=Theme.BORDER)
        sw.pack(side="left", fill="x", expand=True)
        tk.Label(sw, text="⌕", bg=Theme.BG_INPUT, fg=Theme.TEXT_MUTED, font=(self.ui_font, 9)).pack(side="left", padx=(7, 3))
        self.search_entry = tk.Entry(sw, textvariable=self.search_var, bg=Theme.BG_INPUT, fg=Theme.TEXT, insertbackground=Theme.ACCENT, relief="flat", bd=0, font=(self.ui_font, 9))
        self.search_entry.pack(side="left", fill="x", expand=True, pady=3, padx=(0, 5))

        hdr = tk.Frame(center, bg=Theme.BG_ELEVATED, height=25, padx=10)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        tk.Frame(center, bg=Theme.BORDER, height=1).pack(fill="x")

        self._sort_btns: Dict[str, tk.Label] = {}
        sz_h = tk.Label(hdr, text="SIZE", width=8, bg=Theme.BG_ELEVATED, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7, "bold"), anchor="e", cursor="hand2")
        sz_h.pack(side="right")
        mt_h = tk.Label(hdr, text="MODIFIED", width=13, bg=Theme.BG_ELEVATED, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7, "bold"), anchor="e", cursor="hand2", padx=6)
        mt_h.pack(side="right")
        cnt_h = tk.Label(hdr, text="DETECTED", width=9, bg=Theme.BG_ELEVATED, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7, "bold"), anchor="e", padx=4)
        cnt_h.pack(side="right")
        nm_h = tk.Label(hdr, text="NAME  ▲", bg=Theme.BG_ELEVATED, fg=Theme.ACCENT, font=(self.ui_font, 7, "bold"), anchor="w", cursor="hand2")
        nm_h.pack(side="left", fill="x", expand=True)
        for k, w in (("name", nm_h), ("mtime", mt_h), ("size", sz_h)):
            w.bind("<Button-1>", lambda _e, key=k: self._set_sort(key))
            self._sort_btns[k] = w
        self._sync_sort_headers()

        self.list_scroll = SmoothScrollFrame(center, bg=Theme.BG_DEEP)
        self.list_scroll.pack(fill="both", expand=True)
        self.count_note = tk.Label(center, text="", bg=Theme.BG_CARD, fg=Theme.TEXT_MUTED, font=(self.ui_font, 8), anchor="w", padx=10, pady=3)

    def _sync_hidden_button(self) -> None:
        self.btn_hidden.set_style(
            text=f"Hidden: {'ON' if self.show_hidden else 'OFF'}",
            fg=(Theme.ACCENT if self.show_hidden else Theme.TEXT_MUTED),
            border=(Theme.ACCENT_DARK if self.show_hidden else Theme.BORDER),
        )

    def _sync_ext_filter_button(self) -> None:
        self.btn_ext_filter.set_style(
            text=("*.md / *.txt" if self.filter_docs_only else "All Files *.*"),
            bg=(Theme.ACCENT_DARK if self.filter_docs_only else Theme.BG_ELEVATED),
            fg=(Theme.ACCENT_HOVER if self.filter_docs_only else Theme.TEXT_SEC),
            border=(Theme.ACCENT if self.filter_docs_only else Theme.BORDER),
        )

    def _sync_sort_headers(self) -> None:
        arrow = "▲" if self.sort_asc else "▼"
        labels = {"name": "NAME", "mtime": "MODIFIED", "size": "SIZE"}
        for k, w in self._sort_btns.items():
            w.configure(
                text=(f"{labels[k]}  {arrow}" if k == self.sort_key else labels[k]),
                fg=(Theme.ACCENT if k == self.sort_key else Theme.TEXT_MUTED),
            )

    def _add_place_item(self, parent: tk.Misc, label: str, target: Path) -> None:
        item = tk.Label(parent, text=label, bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_SEC, font=(self.ui_font, 8), anchor="w", padx=12, pady=5, cursor="hand2")
        item.pack(fill="x")
        item.bind("<Enter>", lambda _e, w=item: w.configure(bg=Theme.BG_HOVER, fg=Theme.TEXT))
        item.bind("<Leave>", lambda _e, w=item: w.configure(bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_SEC))
        item.bind("<Button-1>", lambda _e, p=target: self._load_directory(p))

    def _bind_keys(self) -> None:
        self.bind("<Escape>", self._on_escape)
        self.bind("<Return>", self._on_enter)
        self.bind("<Up>", lambda e: self._move_selection(-1) if e.widget not in (self.path_entry, self.new_folder_entry) else None)
        self.bind("<Down>", lambda e: self._move_selection(1) if e.widget not in (self.path_entry, self.new_folder_entry) else None)
        self.bind("<BackSpace>", self._on_backspace)
        self.bind("<Alt-Left>", lambda _e: self._go_back())
        self.bind("<Alt-Right>", lambda _e: self._go_forward())
        self.bind("<Control-l>", lambda _e: self._set_path_edit_mode(True))

    def _on_escape(self, _e: tk.Event) -> None:
        if self._creating_folder:
            self._hide_new_folder_bar()
        elif self.path_edit_mode:
            self._set_path_edit_mode(False)
        else:
            self.destroy()

    def _on_backspace(self, event: tk.Event) -> None:
        if event.widget not in (self.search_entry, self.path_entry, self.new_folder_entry):
            self._go_up()

    def _on_enter(self, event: tk.Event) -> None:
        if event.widget in (self.path_entry, self.new_folder_entry):
            return
        if self.selected_idx is not None and 0 <= self.selected_idx < len(self.entries):
            ent = self.entries[self.selected_idx]
            if ent["is_dir"]:
                self._load_directory(ent["path"])
                return
            if self.mode == "file":
                self._confirm()
                return
        if self.mode == "dir":
            self._confirm()

    def _go_back(self) -> None:
        if self.hist_idx > 0:
            self.hist_idx -= 1
            self._load_directory(self.history[self.hist_idx], push_history=False)

    def _go_forward(self) -> None:
        if self.hist_idx + 1 < len(self.history):
            self.hist_idx += 1
            self._load_directory(self.history[self.hist_idx], push_history=False)

    def _go_up(self) -> None:
        if self.current_dir.parent != self.current_dir:
            self._load_directory(self.current_dir.parent)

    def _refresh_directory(self) -> None:
        self._preview_cache.clear()
        stale_keys = [k for k in self._doc_parse_cache if k[0].parent == self.current_dir]
        for k in stale_keys:
            self._doc_parse_cache.pop(k, None)
        self._load_directory(self.current_dir, push_history=False)

    def _toggle_path_edit(self) -> None:
        self._set_path_edit_mode(not self.path_edit_mode)

    def _set_path_edit_mode(self, enabled: bool) -> None:
        self.path_edit_mode = enabled
        if enabled:
            self.breadcrumb_frame.pack_forget()
            self.path_var.set(str(self.current_dir))
            self.path_entry.pack(fill="both", expand=True, padx=6)
            self.path_entry.focus_set()
            self.path_entry.select_range(0, "end")
            self.addr_wrap.configure(highlightbackground=Theme.ACCENT)
        else:
            self.path_entry.pack_forget()
            self.breadcrumb_frame.pack(fill="both", expand=True, padx=4)
            self.addr_wrap.configure(highlightbackground=Theme.BORDER)

    def _on_path_entry_submit(self, _e: tk.Event) -> None:
        raw = self.path_var.get().strip().strip('"').strip("'")
        if not raw:
            self._set_path_edit_mode(False)
            return
        p = Path(raw).expanduser()
        if p.is_file() and self.mode == "file":
            self.result = p.resolve()
            self.destroy()
            return
        if p.is_dir():
            self._set_path_edit_mode(False)
            self._load_directory(p.resolve())
        else:
            self.addr_wrap.configure(highlightbackground=Theme.ERR_BORDER)

    def _rebuild_breadcrumbs(self) -> None:
        for ch in self.breadcrumb_frame.winfo_children():
            ch.destroy()
        parts = self.current_dir.parts
        crumbs: List[Tuple[str, Path]] = []
        acc = Path(parts[0])
        crumbs.append((parts[0].rstrip("\\/") or "/", acc))
        for seg in parts[1:]:
            acc = acc / seg
            crumbs.append((seg, acc))
        if len(crumbs) > 5:
            tk.Label(self.breadcrumb_frame, text="…", bg=Theme.BG_INPUT, fg=Theme.TEXT_MUTED, font=(self.ui_font, 8)).pack(side="left", padx=2)
            crumbs = crumbs[-4:]
        for i, (label, path) in enumerate(crumbs):
            if i > 0:
                tk.Label(self.breadcrumb_frame, text="›", bg=Theme.BG_INPUT, fg=Theme.TEXT_MUTED, font=(self.ui_font, 8)).pack(side="left", padx=1)
            is_last = (i == len(crumbs) - 1)
            btn = tk.Label(self.breadcrumb_frame, text=label, bg=Theme.BG_INPUT, fg=(Theme.TEXT if is_last else Theme.TEXT_SEC), font=(self.ui_font, 8, "bold" if is_last else "normal"), padx=4, pady=2, cursor="hand2")
            btn.pack(side="left")
            btn.bind("<Enter>", lambda _e, w=btn: w.configure(bg=Theme.BG_HOVER, fg=Theme.ACCENT_HOVER))
            btn.bind("<Leave>", lambda _e, w=btn, last=is_last: w.configure(bg=Theme.BG_INPUT, fg=(Theme.TEXT if last else Theme.TEXT_SEC)))
            btn.bind("<Button-1>", lambda _e, t=path: self._load_directory(t))

    def _toggle_new_folder_bar(self) -> None:
        if self._creating_folder:
            self._hide_new_folder_bar()
        else:
            self._creating_folder = True
            self.new_folder_var.set("")
            self.new_folder_bar.pack(fill="x", after=self.nav_bar)
            self.new_folder_entry.focus_set()

    def _hide_new_folder_bar(self) -> None:
        self._creating_folder = False
        self.new_folder_bar.pack_forget()

    def _create_new_folder(self) -> None:
        name = self.new_folder_var.get().strip()
        if not name or any(bad in name for bad in ("/", "\\", ":", "*", "?", "<", ">", "|")):
            return
        new_p = self.current_dir / name
        try:
            new_p.mkdir(parents=False, exist_ok=True)
            self._hide_new_folder_bar()
            self._load_directory(new_p.resolve())
        except OSError:
            pass

    def _on_search_changed(self, *_args) -> None:
        if self._search_job is not None:
            self.after_cancel(self._search_job)
        self._search_job = self.after(100, self._render_entries)

    def _toggle_hidden(self) -> None:
        self.show_hidden = not self.show_hidden
        self._sync_hidden_button()
        if self.settings is not None:
            self.settings.set_bool("explorer", "show_hidden", self.show_hidden)
        self._load_directory(self.current_dir, push_history=False)

    def _toggle_ext_filter(self) -> None:
        self.filter_docs_only = not self.filter_docs_only
        self._sync_ext_filter_button()
        if self.settings is not None:
            self.settings.set_bool("explorer", "filter_docs_only", self.filter_docs_only)
        self._render_entries()

    def _set_sort(self, key: str) -> None:
        if self.sort_key == key:
            self.sort_asc = not self.sort_asc
        else:
            self.sort_key, self.sort_asc = key, (key == "name")
        self._sync_sort_headers()
        if self.settings is not None:
            self.settings.set_str("explorer", "sort_key", self.sort_key, save=False)
            self.settings.set_bool("explorer", "sort_asc", self.sort_asc, save=False)
            self.settings.save()
        self._render_entries()

    @staticmethod
    def _format_doc_count(count: Optional[int]) -> Tuple[str, str]:
        if count is None:
            return "—", Theme.TEXT_MUTED
        if count == 0:
            return "0 files", Theme.TEXT_MUTED
        return ("1 file" if count == 1 else f"{count} files"), Theme.ACCENT

    def _apply_row_doc_count(self, idx: int, count: Optional[int]) -> None:
        if not (0 <= idx < len(self._row_refs)):
            return
        ref = self._row_refs[idx]
        if not ref["is_doc"]:
            return
        lbl = ref["cnt"]
        if not lbl.winfo_exists():
            return
        ref["cnt_count"] = count
        txt, fg = self._format_doc_count(count)
        if idx == self.selected_idx:
            if count == 0:
                fg = Theme.TEXT_SEC
            elif count is not None and count > 0:
                fg = Theme.ACCENT_HOVER
        lbl.configure(text=txt, fg=fg)

    def _scan_docs_worker(self, gen: int, targets: List[Tuple[Path, int, float]]) -> None:
        for path, size, mtime in targets:
            if not self._alive or gen != self._scan_gen:
                return
            if size > self.MAX_DOC_SCAN_BYTES:
                res: Tuple[Optional[int], List[str]] = (None, [])
            else:
                try:
                    deduped, _ = dedupe_blocks(parse_markdown_raw(path), keep="last")
                    raw_paths = [b.raw_path for b in deduped]
                    res = (len(raw_paths), raw_paths)
                except Exception:
                    res = (None, [])
            self._doc_result_queue.put((gen, (path, size, mtime), res))
        self._doc_result_queue.put((gen, None, None))

    def _poll_doc_counts(self) -> None:
        self._doc_poll_job = None
        if not self._alive or not self.winfo_exists():
            return
        done_current = False
        try:
            while True:
                gen, cache_key, res = self._doc_result_queue.get_nowait()
                if cache_key is None:
                    if gen == self._scan_gen:
                        done_current = True
                    continue
                if res is not None:
                    self._doc_parse_cache[cache_key] = res
                    if gen == self._scan_gen:
                        for idx in self._rows_by_cache_key.get(cache_key, ()):
                            self._apply_row_doc_count(idx, res[0])
                        if self.selected_idx is not None and 0 <= self.selected_idx < len(self.entries):
                            sel = self.entries[self.selected_idx]
                            if (sel["path"], sel["size"], sel["mtime"]) == cache_key and sel["path"] not in self._preview_cache:
                                self._update_preview_for_path(sel["path"], sel["is_dir"], sel.get("size", 0), sel.get("mtime"))
        except queue.Empty:
            pass
        if not done_current and self._alive and self.winfo_exists():
            self._doc_poll_job = self.after(30, self._poll_doc_counts)

    def _load_directory(self, path: Path, push_history: bool = True) -> None:
        if not path.is_dir():
            return
        self.current_dir = path
        if push_history and self.history[self.hist_idx] != path:
            self.history = self.history[: self.hist_idx + 1]
            self.history.append(path)
            self.hist_idx += 1
        self.btn_back.set_style(disabled=(self.hist_idx <= 0))
        self.btn_fwd.set_style(disabled=(self.hist_idx + 1 >= len(self.history)))
        self._rebuild_breadcrumbs()

        self._raw_dir_entries: List[Dict] = []
        try:
            with os.scandir(path) as it:
                for de in it:
                    try:
                        if not self.show_hidden and _is_hidden_entry(de):
                            continue
                        is_dir = de.is_dir()
                        st = de.stat()
                        self._raw_dir_entries.append({
                            "name": de.name, "path": Path(de.path), "is_dir": is_dir,
                            "ext": ("" if is_dir else Path(de.name).suffix.lower()),
                            "size": (0 if is_dir else st.st_size), "mtime": st.st_mtime,
                        })
                    except OSError:
                        continue
        except OSError:
            pass

        self._render_entries()
        if self.mode == "dir":
            self.sel_footer_lbl.configure(text=str(self.current_dir))
            self._update_preview_for_path(self.current_dir, is_dir=True)
        else:
            self.sel_footer_lbl.configure(text="Select a .md or .txt file")

    def _render_entries(self) -> None:
        self._scan_gen += 1
        cur_gen = self._scan_gen
        if self._doc_poll_job is not None:
            try:
                self.after_cancel(self._doc_poll_job)
            except Exception:
                pass
            self._doc_poll_job = None

        for ch in self.list_scroll.inner.winfo_children():
            ch.destroy()
        self._row_refs.clear()
        self._rows_by_cache_key.clear()

        q = self.search_var.get().strip().lower()
        filtered = [
            e for e in getattr(self, "_raw_dir_entries", [])
            if (not q or q in e["name"].lower())
            and (e["is_dir"] or (self.mode != "dir" and (not self.filter_docs_only or e["ext"] in TEXT_DOC_EXTS)))
        ]
        dirs = [e for e in filtered if e["is_dir"]]
        files = [e for e in filtered if not e["is_dir"]]

        def _sort_fn(items: List[Dict]) -> List[Dict]:
            if self.sort_key == "name":
                return sorted(items, key=lambda x: x["name"].lower(), reverse=not self.sort_asc)
            if self.sort_key == "mtime":
                return sorted(items, key=lambda x: x["mtime"], reverse=not self.sort_asc)
            return sorted(items, key=lambda x: x["size"], reverse=not self.sort_asc)

        ordered = _sort_fn(dirs) + _sort_fn(files)
        total_n = len(ordered)
        self.entries = ordered[: self.MAX_VISIBLE_ROWS]
        self.selected_idx = None

        if total_n > self.MAX_VISIBLE_ROWS:
            self.count_note.configure(text=f"Showing first {self.MAX_VISIBLE_ROWS} of {total_n} — type in search to filter.")
            self.count_note.pack(fill="x", side="bottom")
        else:
            self.count_note.pack_forget()

        if not self.entries:
            tk.Label(self.list_scroll.inner, text="No matching items in this folder.", bg=Theme.BG_DEEP, fg=Theme.TEXT_MUTED, font=(self.ui_font, 9), pady=36).pack()
            self.list_scroll.scroll_to_top()
            return

        pending_docs: List[Tuple[Path, int, float]] = []
        queued_keys: Set[Tuple[Path, int, float]] = set()

        for i, ent in enumerate(self.entries):
            row = tk.Frame(self.list_scroll.inner, bg=Theme.BG_DEEP, cursor="hand2", padx=8, pady=5)
            row.pack(fill="x", pady=(0, 1))

            bar = tk.Frame(row, bg=Theme.BG_DEEP, width=3)
            bar.pack(side="left", fill="y", padx=(0, 7))

            sz_lbl = tk.Label(row, text=("" if ent["is_dir"] else _fmt_size(ent["size"])), width=8, bg=Theme.BG_DEEP, fg=Theme.TEXT_MUTED, font=(self.mono_font, 7), anchor="e", cursor="hand2")
            sz_lbl.pack(side="right")
            mt_lbl = tk.Label(row, text=_fmt_mtime(ent["mtime"]), width=13, bg=Theme.BG_DEEP, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7), anchor="e", cursor="hand2", padx=6)
            mt_lbl.pack(side="right")

            is_doc = (not ent["is_dir"]) and (ent["ext"] in TEXT_DOC_EXTS)
            cnt_txt, cnt_fg = "", Theme.TEXT_MUTED
            cnt_state: object = "skip"
            if is_doc:
                ck = (ent["path"], ent["size"], ent["mtime"])
                self._rows_by_cache_key.setdefault(ck, []).append(i)
                if ck in self._doc_parse_cache:
                    cnt_state = self._doc_parse_cache[ck][0]
                    cnt_txt, cnt_fg = self._format_doc_count(self._doc_parse_cache[ck][0])
                else:
                    cnt_state = "pending"
                    cnt_txt, cnt_fg = "…", Theme.TEXT_MUTED
                    if ck not in queued_keys:
                        queued_keys.add(ck)
                        pending_docs.append(ck)

            cnt_lbl = tk.Label(row, text=cnt_txt, width=9, bg=Theme.BG_DEEP, fg=cnt_fg, font=(self.mono_font, 7, "bold"), anchor="e", padx=4, cursor="hand2")
            cnt_lbl.pack(side="right")

            if ent["is_dir"]:
                chip_txt, chip_fg, chip_bg = "DIR", Theme.FOLDER_COLOR, "#152338"
            elif ent["ext"] in {".md", ".markdown"}:
                chip_txt, chip_fg, chip_bg = "MD", Theme.ACCENT, "#112a3d"
            elif ent["ext"] == ".txt":
                chip_txt, chip_fg, chip_bg = "TXT", Theme.TEXT_SEC, "#1d2534"
            else:
                chip_txt, chip_fg, chip_bg = (ent["ext"][1:4].upper() or "FILE"), Theme.TEXT_MUTED, "#181f2c"

            chip = tk.Label(row, text=chip_txt, width=4, bg=chip_bg, fg=chip_fg, font=(self.mono_font, 7, "bold"), pady=1, cursor="hand2")
            chip.pack(side="left", padx=(0, 8))

            nm_fg = Theme.TEXT if (ent["is_dir"] or ent["ext"] in TEXT_DOC_EXTS) else Theme.TEXT_SEC
            nm_lbl = tk.Label(row, text=ent["name"], bg=Theme.BG_DEEP, fg=nm_fg, font=(self.ui_font, 9), anchor="w", cursor="hand2")
            nm_lbl.pack(side="left", fill="x", expand=True)

            widgets = [row, bar, sz_lbl, mt_lbl, cnt_lbl, nm_lbl]
            self._row_refs.append({
                "row": row, "bar": bar, "widgets": widgets, "nm": nm_lbl,
                "cnt": cnt_lbl, "is_doc": is_doc, "cnt_count": cnt_state,
            })

            for w in (*widgets, chip):
                w.bind("<Button-1>", lambda _e, idx=i: self._select_entry(idx))
                w.bind("<Double-Button-1>", lambda _e, idx=i: self._activate_entry(idx))
                w.bind("<Enter>", lambda _e, idx=i: self._hover_entry(idx, True))
                w.bind("<Leave>", lambda _e, idx=i: self._hover_entry(idx, False))

        self.list_scroll.scroll_to_top()

        if pending_docs:
            threading.Thread(
                target=self._scan_docs_worker,
                args=(cur_gen, pending_docs),
                daemon=True,
            ).start()
            self._doc_poll_job = self.after(30, self._poll_doc_counts)

    def _style_entry_row(self, idx: int, selected: bool, hovered: bool = False) -> None:
        ref = self._row_refs[idx]
        bg = Theme.BG_SELECTED if selected else (Theme.BG_HOVER if hovered else Theme.BG_DEEP)
        for w in ref["widgets"]:
            w.configure(bg=bg)
        ref["bar"].configure(bg=(Theme.ACCENT if selected else bg))
        ref["nm"].configure(font=(self.ui_font, 9, "bold" if selected else "normal"))
        if ref["is_doc"]:
            cval = ref["cnt_count"]
            if cval in ("pending", None, 0):
                ref["cnt"].configure(fg=(Theme.TEXT_SEC if selected else Theme.TEXT_MUTED))
            else:
                ref["cnt"].configure(fg=(Theme.ACCENT_HOVER if selected else Theme.ACCENT))

    def _hover_entry(self, idx: int, entering: bool) -> None:
        if idx != self.selected_idx and 0 <= idx < len(self._row_refs):
            self._style_entry_row(idx, selected=False, hovered=entering)

    def _select_entry(self, idx: int) -> None:
        if idx == self.selected_idx:
            return
        old = self.selected_idx
        self.selected_idx = idx
        if old is not None and 0 <= old < len(self._row_refs):
            self._style_entry_row(old, selected=False)
        self._style_entry_row(idx, selected=True)
        ent = self.entries[idx]
        self.sel_footer_lbl.configure(text=str(ent["path"]))
        self._update_preview_for_path(ent["path"], ent["is_dir"], ent.get("size", 0), ent.get("mtime"))
        self.list_scroll.ensure_visible(self._row_refs[idx]["row"])

    def _move_selection(self, delta: int) -> None:
        if not self.entries:
            return
        self._select_entry(0 if self.selected_idx is None else max(0, min(len(self.entries) - 1, self.selected_idx + delta)))

    def _activate_entry(self, idx: int) -> None:
        ent = self.entries[idx]
        if ent["is_dir"]:
            self._load_directory(ent["path"])
        elif self.mode == "file":
            self.result = ent["path"].resolve()
            self.destroy()

    def _update_preview_for_path(self, path: Path, is_dir: bool, size: int = 0, mtime: Optional[float] = None) -> None:
        self.prev_title.configure(text=path.name or str(path))
        if path in self._preview_cache:
            meta, body = self._preview_cache[path]
        elif is_dir:
            ecos, src_cnt, tot_cnt, capped = summarize_project_dir(path, max_files=600)
            plus = "+" if capped else ""
            meta = f"{', '.join(ecos[:4]) if ecos else 'General folder'}\n{src_cnt}{plus} src • {tot_cnt}{plus} total"
            try:
                children = sorted(os.scandir(path), key=lambda d: (not d.is_dir(), d.name.lower()))
                body = "\n".join(("📁 " if d.is_dir() else "   ") + d.name for d in children[:22] if not d.name.startswith(".")) or "(Empty directory)"
            except OSError:
                body = "(Cannot read directory)"
            self._preview_cache[path] = (meta, body)
        else:
            meta_parts = [_fmt_size(size)] + ([_fmt_mtime(mtime)] if mtime is not None else [])
            if path.suffix.lower() in TEXT_DOC_EXTS:
                if size <= self.MAX_DOC_SCAN_BYTES:
                    cache_key: Optional[Tuple[Path, int, float]] = None
                    if mtime is not None:
                        cache_key = (path, size, mtime)
                    else:
                        try:
                            st = path.stat()
                            cache_key = (path, st.st_size, st.st_mtime)
                        except OSError:
                            pass

                    if cache_key is not None and cache_key in self._doc_parse_cache:
                        count, raw_paths = self._doc_parse_cache[cache_key]
                    else:
                        try:
                            deduped, _ = dedupe_blocks(parse_markdown_raw(path), keep="last")
                            raw_paths = [b.raw_path for b in deduped]
                            count = len(raw_paths)
                        except Exception:
                            count, raw_paths = None, []
                        if cache_key is not None:
                            self._doc_parse_cache[cache_key] = (count, raw_paths)
                            for row_idx in self._rows_by_cache_key.get(cache_key, ()):
                                self._apply_row_doc_count(row_idx, count)

                    if count is None:
                        body = "(Could not preview file)"
                    else:
                        meta_parts.append(f"{count} code file(s)")
                        try:
                            snippet = "\n".join(path.read_text(encoding="utf-8-sig", errors="replace").splitlines()[:18])
                        except OSError:
                            snippet = "(Could not read preview text)"
                        if raw_paths:
                            target_list = "\n".join(f"• {raw_p}" for raw_p in raw_paths)
                            body = f"Detected ({count}):\n{target_list}\n\n{'─' * 20}\n{snippet}"
                        else:
                            body = snippet
                else:
                    body = f"(Large file >{self.MAX_DOC_SCAN_BYTES // (1024 * 1024)} MB — open to parse)"
            else:
                try:
                    raw = path.read_bytes()[:4096]
                    body = "(Binary file)" if b"\x00" in raw else "\n".join(raw.decode("utf-8-sig", errors="replace").splitlines()[:24])
                except OSError:
                    body = "(Cannot read file)"
            meta = " • ".join(meta_parts)
            self._preview_cache[path] = (meta, body)

        self.prev_meta.configure(text=meta)
        self.prev_text.configure(state="normal")
        self.prev_text.delete("1.0", "end")
        self.prev_text.insert("1.0", body)
        self.prev_text.yview_moveto(0.0)
        self.prev_text.configure(state="disabled")

    def _confirm(self) -> None:
        if self.mode == "dir":
            if self.selected_idx is not None and 0 <= self.selected_idx < len(self.entries) and self.entries[self.selected_idx]["is_dir"]:
                self.result = self.entries[self.selected_idx]["path"].resolve()
            else:
                self.result = self.current_dir.resolve()
            self.destroy()
            return
        if self.selected_idx is not None and 0 <= self.selected_idx < len(self.entries):
            ent = self.entries[self.selected_idx]
            if ent["is_dir"]:
                self._load_directory(ent["path"])
                return
            self.result = ent["path"].resolve()
            self.destroy()


# ---------------------------------------------------------------------------
# Zero-Flash Dark Modal Dialogs
# ---------------------------------------------------------------------------

class DarkConfirmDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, title: str, message: str, ui_font: str, confirm_text: str = "Confirm", cancel_text: str = "Cancel", accent_bg: str = Theme.GREEN_BTN, accent_hover: str = Theme.GREEN_BTN_HOVER) -> None:
        super().__init__(parent, bg=Theme.BG_CARD, bd=0, highlightthickness=0)
        has_alpha = _prepare_hidden_modal(self)
        self.result = False
        self.title(title)
        self.resizable(False, False)

        outer = tk.Frame(self, bg=Theme.BG_CARD, padx=22, pady=18)
        outer.pack(fill="both", expand=True)
        tk.Label(outer, text=title, bg=Theme.BG_CARD, fg=Theme.TEXT, font=(ui_font, 12, "bold"), anchor="w").pack(fill="x", pady=(0, 8))
        tk.Label(outer, text=message, bg=Theme.BG_CARD, fg=Theme.TEXT_SEC, font=(ui_font, 9), justify="left", wraplength=440, anchor="w").pack(fill="x", pady=(0, 18))

        btns = tk.Frame(outer, bg=Theme.BG_CARD)
        btns.pack(fill="x")
        FlatButton(btns, cancel_text, self._cancel, font=(ui_font, 9), padx=14, pady=6).pack(side="right")
        FlatButton(btns, confirm_text, self._ok, bg=accent_bg, hover_bg=accent_hover, fg="#ffffff", border=accent_hover, font=(ui_font, 9, "bold"), padx=16, pady=6).pack(side="right", padx=(0, 8))
        self.bind("<Escape>", lambda _e: self._cancel())
        self.bind("<Return>", lambda _e: self._ok())
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        _reveal_modal_smooth(self, parent, 495, 215, has_alpha, fit_content=True)
        self.wait_window(self)

    def _ok(self) -> None:
        self.result = True
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()

    def _cancel(self) -> None:
        self.result = False
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


class SubtreePickerDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, ui_font: str, options: List[Tuple[str, int, int]], total_blocks: int, current: Optional[str]) -> None:
        super().__init__(parent, bg=Theme.BG_CARD, bd=0, highlightthickness=0)
        has_alpha = _prepare_hidden_modal(self)
        self.result: Optional[str] = None
        self.title("Select Target Subtree")
        self.resizable(False, False)

        body = tk.Frame(self, bg=Theme.BG_CARD, padx=22, pady=18)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="Multiple Matching Project Trees", bg=Theme.BG_CARD, fg=Theme.TEXT, font=(ui_font, 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(body, text="Choose which subtree should receive matching updates:", bg=Theme.BG_CARD, fg=Theme.TEXT_SEC, font=(ui_font, 9), anchor="w").pack(fill="x", pady=(4, 12))

        for sr, fhits, dhits in options:
            parts = ([f"{fhits}/{total_blocks} file(s)"] if fhits else []) + ([f"{dhits}/{total_blocks} dir(s)"] if (dhits and dhits > fhits) else [])
            is_cur = (current == sr)
            FlatButton(
                body, f"📁  {sr}/   —   matches {', '.join(parts)}", command=lambda v=sr: self._pick(v),
                bg=(Theme.BG_SELECTED if is_cur else Theme.BG_ELEVATED), hover_bg=Theme.BG_BTN_HOVER, fg=Theme.TEXT,
                border=(Theme.ACCENT if is_cur else Theme.BORDER), font=(ui_font, 9, "bold" if is_cur else "normal"),
                padx=12, pady=7,
            ).pack(fill="x", pady=3)

        FlatButton(
            body, "Use project root as-is (do not target a subfolder)", command=lambda: self._pick(""),
            bg=(Theme.BG_SELECTED if current == "" else Theme.BG_ELEVATED), hover_bg=Theme.BG_BTN_HOVER, fg=Theme.TEXT_SEC,
            border=(Theme.ACCENT if current == "" else Theme.BORDER), font=(ui_font, 9), padx=12, pady=7,
        ).pack(fill="x", pady=(8, 4))
        FlatButton(body, "Cancel", self.destroy, font=(ui_font, 9), padx=14, pady=5).pack(anchor="e", pady=(10, 0))
        self.bind("<Escape>", lambda _e: self.destroy())
        _reveal_modal_smooth(self, parent, 500, min(440, 175 + len(options) * 44), has_alpha, fit_content=True)
        self.wait_window(self)

    def _pick(self, val: str) -> None:
        self.result = val
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


class EditCodeDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, rel_target: str, initial_code: str, ui_font: str, mono_font: str) -> None:
        super().__init__(parent, bg=Theme.BG_CARD, bd=0, highlightthickness=0)
        has_alpha = _prepare_hidden_modal(self)
        self.result: Optional[str] = None
        self.title(f"Edit Proposed Code — {rel_target}")

        hdr = tk.Frame(self, bg=Theme.BG_ELEVATED, padx=16, pady=10)
        hdr.pack(fill="x")
        tk.Label(hdr, text=f"Editing Proposed: {rel_target}", bg=Theme.BG_ELEVATED, fg=Theme.TEXT, font=(ui_font, 10, "bold")).pack(side="left")
        tk.Label(hdr, text="Ctrl+S to save & update diff without touching disk.", bg=Theme.BG_ELEVATED, fg=Theme.TEXT_MUTED, font=(ui_font, 8)).pack(side="right")

        footer = tk.Frame(self, bg=Theme.BG_CARD, padx=14, pady=10)
        footer.pack(fill="x", side="bottom")
        FlatButton(footer, "Save & Update Diff", self._save, bg=Theme.ACCENT_BTN, hover_bg=Theme.ACCENT_BTN_HOVER, fg="#ffffff", border=Theme.ACCENT, font=(ui_font, 9, "bold"), padx=16, pady=6).pack(side="right", padx=(8, 0))
        FlatButton(footer, "Cancel", self.destroy, font=(ui_font, 9), padx=14, pady=6).pack(side="right")

        ed_wrap = tk.Frame(self, bg=Theme.BG_EDITOR)
        ed_wrap.pack(fill="both", expand=True, padx=12, pady=10)
        vsb = ttk.Scrollbar(ed_wrap, orient="vertical", style="Dark.Vertical.TScrollbar")
        hsb = ttk.Scrollbar(ed_wrap, orient="horizontal", style="Dark.Horizontal.TScrollbar")
        self.text = tk.Text(
            ed_wrap, bg=Theme.BG_EDITOR, fg=Theme.TEXT, insertbackground=Theme.ACCENT,
            selectbackground=Theme.SEL_BG, selectforeground=Theme.SEL_FG, font=(mono_font, 10),
            wrap="none", undo=True, relief="flat", bd=0, padx=10, pady=8,
            yscrollcommand=vsb.set, xscrollcommand=hsb.set,
        )
        vsb.configure(command=self.text.yview)
        hsb.configure(command=self.text.xview)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        self.text.pack(side="left", fill="both", expand=True)
        self.text.insert("1.0", initial_code)

        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Control-s>", lambda _e: self._save())
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        _reveal_modal_smooth(self, parent, min(880, int(sw * 0.78)), min(560, int(sh * 0.74)), has_alpha, focus_target=self.text)
        self.wait_window(self)

    def _save(self) -> None:
        raw = self.text.get("1.0", "end-1c")
        self.result = (raw if (raw.endswith("\n") or not raw) else raw + "\n")
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


class RestoreBackupDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, project_root: Path, ui_font: str, on_restored: Callable[[int, int, List[str]], None]) -> None:
        super().__init__(parent, bg=Theme.BG_CARD, bd=0, highlightthickness=0)
        has_alpha = _prepare_hidden_modal(self)
        self.project_root, self.on_restored, self.selected_idx = project_root, on_restored, 0
        self.backups = list_backups(project_root)
        self.title("Restore Backup Snapshot")

        hdr = tk.Frame(self, bg=Theme.BG_ELEVATED, padx=18, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="Restore from .apply_backups/", bg=Theme.BG_ELEVATED, fg=Theme.TEXT, font=(ui_font, 11, "bold")).pack(anchor="w")
        tk.Label(hdr, text=str(project_root), bg=Theme.BG_ELEVATED, fg=Theme.TEXT_MUTED, font=(ui_font, 8)).pack(anchor="w")

        footer = tk.Frame(self, bg=Theme.BG_CARD, padx=16, pady=10)
        footer.pack(fill="x", side="bottom")
        if not self.backups:
            tk.Label(self, text="No backup snapshots found in this project.", bg=Theme.BG_CARD, fg=Theme.TEXT_SEC, font=(ui_font, 10)).pack(pady=48)
            FlatButton(footer, "Close", self.destroy, font=(ui_font, 9), padx=16, pady=6).pack(side="right")
            _reveal_modal_smooth(self, parent, 520, 240, has_alpha)
            return

        self.remove_created_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            self, text="Also delete newly created files recorded in the selected snapshot",
            variable=self.remove_created_var, bg=Theme.BG_CARD, fg=Theme.TEXT_SEC,
            activebackground=Theme.BG_CARD, activeforeground=Theme.TEXT, selectcolor=Theme.BG_INPUT,
            font=(ui_font, 9), bd=0, highlightthickness=0, padx=16,
        ).pack(side="bottom", anchor="w", pady=(4, 0))

        FlatButton(footer, "Restore Selected", self._do_restore, bg=Theme.WARN_BORDER, hover_bg="#d97706", fg="#ffffff", border="#f59e0b", font=(ui_font, 9, "bold"), padx=16, pady=6).pack(side="right", padx=(8, 0))
        FlatButton(footer, "Cancel", self.destroy, font=(ui_font, 9), padx=14, pady=6).pack(side="right")

        sf = SmoothScrollFrame(self, bg=Theme.BG_CARD)
        sf.pack(fill="both", expand=True, padx=14, pady=10)
        self.rows_widgets: List[Tuple[tk.Frame, tk.Label, tk.Label]] = []
        for i, (bdir, man) in enumerate(self.backups):
            row = tk.Frame(sf.inner, bg=Theme.BG_ELEVATED, highlightthickness=1, highlightbackground=Theme.BORDER, highlightcolor=Theme.BORDER, cursor="hand2")
            row.pack(fill="x", pady=3)
            parts = ([f"{len(man['replaced'])} replaced"] if man["replaced"] else []) + ([f"{len(man['created'])} created"] if man["created"] else [])
            src = f"  •  {man['source_doc']}" if man["source_doc"] else ""
            l1 = tk.Label(row, text=f"{bdir.name}{src}", bg=Theme.BG_ELEVATED, fg=Theme.TEXT, font=(ui_font, 9, "bold"), anchor="w", padx=12, pady=4, cursor="hand2")
            l1.pack(fill="x")
            l2 = tk.Label(row, text=", ".join(parts) or "Empty snapshot", bg=Theme.BG_ELEVATED, fg=Theme.TEXT_SEC, font=(ui_font, 8), anchor="w", padx=12, pady=2, cursor="hand2")
            l2.pack(fill="x", pady=(0, 4))
            for w in (row, l1, l2):
                w.bind("<Button-1>", lambda _e, idx=i: self._select(idx))
            self.rows_widgets.append((row, l1, l2))

        self._select(0)
        self.bind("<Escape>", lambda _e: self.destroy())
        _reveal_modal_smooth(self, parent, 560, min(480, 230 + len(self.backups) * 56), has_alpha)

    def _select(self, idx: int) -> None:
        self.selected_idx = idx
        for i, (row, l1, l2) in enumerate(self.rows_widgets):
            bg = Theme.BG_SELECTED if i == idx else Theme.BG_ELEVATED
            border = Theme.ACCENT if i == idx else Theme.BORDER
            row.configure(bg=bg, highlightbackground=border, highlightcolor=border)
            l1.configure(bg=bg)
            l2.configure(bg=bg)

    def _do_restore(self) -> None:
        bdir, man = self.backups[self.selected_idx]
        res = restore_backup(self.project_root, bdir, man, remove_created=self.remove_created_var.get())
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()
        self.on_restored(*res)


class VerifyCommandsDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, commands: List[str], ui_font: str, mono_font: str, summary_text: str) -> None:
        super().__init__(parent, bg=Theme.BG_CARD, bd=0, highlightthickness=0)
        has_alpha = _prepare_hidden_modal(self)
        self.title("Applied — Verify Commands")
        self.resizable(False, False)

        body = tk.Frame(self, bg=Theme.BG_CARD, padx=20, pady=18)
        body.pack(fill="both", expand=True)
        tk.Label(body, text="Changes Applied Successfully", bg=Theme.BG_CARD, fg=Theme.OK_FG, font=(ui_font, 12, "bold"), anchor="w").pack(fill="x")
        tk.Label(body, text=summary_text, bg=Theme.BG_CARD, fg=Theme.TEXT_SEC, font=(ui_font, 9), anchor="w", justify="left", wraplength=480).pack(fill="x", pady=(4, 14))

        if commands:
            tk.Label(body, text="Suggested verify command(s):", bg=Theme.BG_CARD, fg=Theme.TEXT, font=(ui_font, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 6))
            for cmd in commands:
                row = tk.Frame(body, bg=Theme.BG_EDITOR, highlightthickness=1, highlightbackground=Theme.BORDER, highlightcolor=Theme.BORDER)
                row.pack(fill="x", pady=3)
                tk.Label(row, text=f"$ {cmd}", bg=Theme.BG_EDITOR, fg=Theme.ACCENT, font=(mono_font, 9), anchor="w", padx=10, pady=6).pack(side="left", fill="x", expand=True)
                FlatButton(row, "Copy", lambda c=cmd: (self.clipboard_clear(), self.clipboard_append(c)), font=(ui_font, 8), padx=10, pady=3).pack(side="right", padx=6, pady=4)

        FlatButton(body, "Done", self._close, bg=Theme.ACCENT_BTN, hover_bg=Theme.ACCENT_BTN_HOVER, fg="#ffffff", border=Theme.ACCENT, font=(ui_font, 9, "bold"), padx=18, pady=6).pack(anchor="e", pady=(14, 0))
        self.bind("<Escape>", lambda _e: self._close())
        self.bind("<Return>", lambda _e: self._close())
        self.protocol("WM_DELETE_WINDOW", self._close)
        _reveal_modal_smooth(self, parent, 520, 175 + len(commands) * 44, has_alpha, fit_content=True)
        self.wait_window(self)

    def _close(self) -> None:
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


# ---------------------------------------------------------------------------
# Main GUI Application
# ---------------------------------------------------------------------------

BaseTk = TkinterDnD.Tk if HAS_TKDND else tk.Tk


class PatchDeckApp:
    MAX_ROOT_SCAN_WAIT_MS = 2000.0

    def __init__(
        self,
        root: tk.Tk,
        has_alpha: bool = False,
        cli_doc: Optional[Path] = None,
        cli_root: Optional[Path] = None,
        ui_font: Optional[str] = None,
        font_families: Optional[Dict[str, str]] = None,
        splash: Optional[SplashScreen] = None,
    ) -> None:
        self.root = root
        self._startup_has_alpha = has_alpha
        self._splash = splash
        self._cli_doc = cli_doc
        self._closing = False

        # Load (or initialize with defaults) persistent settings.ini
        self.settings = SettingsManager()

        self.root.title("PatchDeck — Markdown Project Updater")
        self.root.configure(bg=Theme.BG_DEEP)
        self.root.minsize(980, 620)
        self.root.geometry("1280x780")

        _configure_dark_ttk_styles(self.root)

        avail_fonts = font_families if font_families is not None else _get_font_families(root)
        self.ui_font = ui_font or _pick_font(
            root,
            ("Segoe UI Variable Text", "Segoe UI", "SF Pro Text", "Inter", "Helvetica Neue", "Ubuntu", "Noto Sans", "DejaVu Sans", "Arial"),
            "Arial",
            available=avail_fonts,
        )
        self.mono_font = _pick_font(
            root,
            ("JetBrains Mono", "Cascadia Code", "Cascadia Mono", "Fira Code", "SF Mono", "Menlo", "Consolas", "DejaVu Sans Mono", "Liberation Mono", "Ubuntu Mono", "Courier New"),
            "Courier",
            available=avail_fonts,
        )
        self.code_font_obj = tkfont.Font(root=root, family=self.mono_font, size=10)

        # DPI-proportional size for sidebar vector checkbox & Material file icons
        try:
            ui_line_h = tkfont.Font(root=root, family=self.ui_font, size=9).metrics("linespace")
        except Exception:
            ui_line_h = 16
        self._sb_icon_sz = max(16, min(22, int(ui_line_h)))

        self.doc_path: Optional[Path] = None
        self.raw_blocks: List[FileBlock] = []
        self.project_root: Path = (cli_root if (cli_root and cli_root.is_dir()) else Path.cwd()).resolve()
        self.has_explicit_root: bool = bool(cli_root and cli_root.is_dir())
        self.recent_paths: List[Path] = self.settings.get_paths("paths", "recent_paths", max_items=8)
        self.last_doc_dir: Optional[Path] = self.settings.get_dir_path("paths", "last_doc_dir")
        self.use_smart: bool = self.settings.get_bool("general", "smart_match", True)
        self.keep_duplicates: str = self.settings.get_choice("general", "keep_duplicates", ("last", "first"), "last")
        self.forced_subroot: Optional[str] = None
        self.include_unchanged: bool = self.settings.get_bool("general", "include_unchanged", False)
        self.create_backup: bool = self.settings.get_bool("general", "create_backup", True)
        self.sidebar_width: int = self.settings.get_int("ui", "sidebar_width", 345, min_val=260, max_val=700)

        self.plans: List[PlannedChange] = []
        self.dominant_prefix = ""
        self.duplicates: List[Tuple[str, List[int]]] = []
        self.collisions: List[Tuple[str, List[str]]] = []
        self.subroot_options: List[Tuple[str, int, int]] = []
        self.selected_idx: Optional[int] = None
        self.filter_mode = "all"
        self.search_var = tk.StringVar(value="")
        self._search_job: Optional[str] = None
        self.search_var.trace_add("write", self._on_sidebar_search_changed)

        self.diff_mode: str = self.settings.get_choice("diff", "mode", ("side", "unified"), "side")
        self.context_only: bool = self.settings.get_bool("diff", "context_only", False)
        self.current_rows: List[DiffRow] = []
        self.current_hunks: List[int] = []
        self.current_hunk_pos = -1
        self._syncing_scroll = False
        self._row_refs: Dict[int, Dict] = {}
        self._diff_cache: Dict[Tuple, Dict] = {}
        self._warn_banner_visible = False

        # In-place drag-over & welcome animation state (no extra overlay layer!)
        self._welcome_dash_offset = 0
        self._welcome_hover = False
        self._welcome_dash_job: Optional[str] = None
        self._dnd_dragging = False
        self._dnd_saw_btn_down = False
        self._dnd_last_event_ts = 0.0
        self._leave_dnd_job: Optional[str] = None
        self._dnd_watchdog_job: Optional[str] = None
        self._pre_drag_status: Optional[Tuple[str, str]] = None
        self._toast_job: Optional[str] = None
        self._post_apply_job: Optional[str] = None
        self._win_dnd_hook: Optional[_WindowsDropHook] = None

        self._init_job: Optional[str] = None
        self._startup_poll_job: Optional[str] = None
        self._reveal_job: Optional[str] = None
        self._scan_poll_job: Optional[str] = None
        self._startup_lock = threading.Lock()
        self._startup_state: Dict = {
            "doc_done": False,
            "scan_done": False,
            "ecos": [],
            "effective_root": self.project_root,
            "doc_path": None,
            "raw_blocks": [],
            "plans": [],
            "dom_pfx": "",
            "dups": [],
            "collisions": [],
            "subroots": [],
            "doc_error": None,
        }
        self._startup_doc_applied = False
        self._startup_scan_applied = False
        self._startup_wait_t0 = 0.0

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # Stage UI construction via event loop so splash loading bar animates smoothly
        self._init_job = self.root.after(15, self._init_step_shell)

    # ------------------------------------------------------------------
    # Staged Non-Blocking Startup & Splash Dismissal
    # ------------------------------------------------------------------

    def _init_step_shell(self) -> None:
        self._init_job = None
        if self._closing or not self.root.winfo_exists():
            return
        if self._splash is not None:
            self._splash.set_status("Building interface...")
        self._build_shell_layout()
        self._init_job = self.root.after(15, self._init_step_workspace)

    def _init_step_workspace(self) -> None:
        self._init_job = None
        if self._closing or not self.root.winfo_exists():
            return
        if self._splash is not None:
            self._splash.set_status("Preparing diff workspace...")
        self._build_workspace_layout()
        self._init_job = self.root.after(15, self._init_step_finalize)

    def _init_step_finalize(self) -> None:
        self._init_job = None
        if self._closing or not self.root.winfo_exists():
            return
        self._bind_shortcuts()
        self._update_clear_button()

        has_cli_doc = bool(self._cli_doc is not None and self._cli_doc.is_file())
        if self._splash is not None:
            self._splash.set_status(
                "Loading specification..." if has_cli_doc else "Scanning project files..."
            )

        self._startup_wait_t0 = time.perf_counter()
        worker = threading.Thread(
            target=self._run_startup_worker,
            args=(
                self.project_root,
                self.has_explicit_root,
                self._cli_doc if has_cli_doc else None,
                self.use_smart,
                self.keep_duplicates,
                self.include_unchanged,
            ),
            daemon=True,
        )
        worker.start()
        self._startup_poll_job = self.root.after(20, self._poll_startup_ready)

    def _run_startup_worker(
        self,
        initial_root: Path,
        has_explicit_root: bool,
        cli_doc: Optional[Path],
        use_smart: bool,
        keep_duplicates: str,
        include_unchanged: bool,
    ) -> None:
        effective_root = initial_root
        doc_payload: Dict = {"doc_done": True}

        if cli_doc is not None:
            try:
                blocks = parse_markdown_raw(cli_doc)
                if blocks:
                    if not has_explicit_root and _looks_like_project_dir_path(cli_doc.parent):
                        effective_root = cli_doc.parent
                    deduped, dups = dedupe_blocks(blocks, keep=keep_duplicates)
                    plans, dom_pfx, collisions, subroots = resolve_changes(
                        deduped,
                        effective_root,
                        use_smart_mapping=use_smart,
                        keep_duplicates=keep_duplicates,
                        forced_subroot=None,
                        include_unchanged=include_unchanged,
                    )
                    doc_payload = {
                        "doc_done": True,
                        "effective_root": effective_root,
                        "doc_path": cli_doc,
                        "raw_blocks": blocks,
                        "plans": plans,
                        "dom_pfx": dom_pfx,
                        "dups": dups,
                        "collisions": collisions,
                        "subroots": subroots,
                        "doc_error": None,
                    }
                else:
                    doc_payload = {
                        "doc_done": True,
                        "doc_error": f"No file code blocks detected in {cli_doc.name}.",
                    }
            except Exception as exc:
                doc_payload = {
                    "doc_done": True,
                    "doc_error": f"Could not parse {cli_doc.name}: {exc}",
                }

        with self._startup_lock:
            self._startup_state.update(doc_payload)

        try:
            ecos, _, _, _ = summarize_project_dir(effective_root, max_files=800)
        except Exception:
            ecos = []

        with self._startup_lock:
            self._startup_state["ecos"] = ecos
            self._startup_state["effective_root"] = effective_root
            self._startup_state["scan_done"] = True

    def _poll_startup_ready(self) -> None:
        self._startup_poll_job = None
        if self._closing or not self.root.winfo_exists():
            return

        with self._startup_lock:
            doc_done = bool(self._startup_state["doc_done"])
            scan_done = bool(self._startup_state["scan_done"])
            snapshot = dict(self._startup_state) if (doc_done or scan_done) else None

        if doc_done and not self._startup_doc_applied and snapshot is not None:
            self._startup_doc_applied = True
            if snapshot["doc_path"] is not None or snapshot["doc_error"]:
                if self._splash is not None:
                    self._splash.set_status("Finalizing workspace...")
                self._apply_startup_doc(snapshot)

        if scan_done and not self._startup_scan_applied and snapshot is not None:
            self._startup_scan_applied = True
            if self.project_root == snapshot["effective_root"]:
                self._refresh_root_button(ecos=snapshot["ecos"])

        wait_ms = (time.perf_counter() - self._startup_wait_t0) * 1000.0
        min_ok = (
            self._splash is None
            or self._splash.elapsed_ms() >= SplashScreen.MIN_DISPLAY_MS
        )
        scan_ready_or_capped = scan_done or (wait_ms >= self.MAX_ROOT_SCAN_WAIT_MS)

        if doc_done and scan_ready_or_capped and min_ok:
            self._reveal_maximized()
            return

        self._startup_poll_job = self.root.after(20, self._poll_startup_ready)

    def _poll_late_root_scan(self) -> None:
        self._scan_poll_job = None
        if self._closing or not self.root.winfo_exists() or self._startup_scan_applied:
            return
        with self._startup_lock:
            scan_done = bool(self._startup_state["scan_done"])
            ecos = list(self._startup_state["ecos"])
            eff_root = self._startup_state["effective_root"]
        if scan_done:
            self._startup_scan_applied = True
            if self.project_root == eff_root:
                self._refresh_root_button(ecos=ecos)
            return
        self._scan_poll_job = self.root.after(120, self._poll_late_root_scan)

    def _apply_startup_doc(self, res: Dict) -> None:
        if res["doc_path"] is not None:
            self.doc_path = res["doc_path"]
            self.raw_blocks = res["raw_blocks"]
            self.forced_subroot = None
            self.project_root = res["effective_root"]
            self._remember_recent(self.doc_path)
            self._refresh_root_button(ecos=res["ecos"] if res["scan_done"] else [])
            self.welcome_frame.pack_forget()
            self.workspace_frame.pack(fill="both", expand=True)
            self._show_bottom_bar(with_actions=True)
            self._apply_plan_results(
                res["plans"],
                res["dom_pfx"],
                res["dups"],
                res["collisions"],
                res["subroots"],
                prev_rel=None,
            )
            self._update_clear_button()
            self.root.title(f"PatchDeck — {self.doc_path.name}")
            self._set_status(f"Parsed {len(self.plans)} file(s) from {self.doc_path.name}", Theme.ACCENT)
        elif res["doc_error"]:
            msg = str(res["doc_error"])
            self._set_status(
                msg,
                Theme.ERR_FG if msg.startswith("Could not") else Theme.WARN_FG,
                show_if_empty=True,
            )

    def _reveal_maximized(self) -> None:
        if self._closing or not self.root.winfo_exists():
            return
        if self._splash is not None:
            self._splash.set_status("Ready")

        self.root.update_idletasks()
        _enable_win_dark_titlebar(self.root, Theme.BG_SIDEBAR, Theme.BORDER_BRIGHT)
        _maximize_window(self.root)
        try:
            if self.root.state() == "withdrawn":
                self.root.deiconify()
        except tk.TclError:
            self.root.deiconify()
        self.root.update_idletasks()
        if self.doc_path is None:
            self._paint_welcome_dropzone()
        self._setup_drag_and_drop()
        if self._splash is not None:
            self._splash.lift_top()

        def _show() -> None:
            self._reveal_job = None
            if self._closing or not self.root.winfo_exists():
                return
            _enable_win_dark_titlebar(self.root, Theme.BG_SIDEBAR, Theme.BORDER_BRIGHT)
            if self.doc_path is None:
                self._paint_welcome_dropzone()
                self._start_welcome_pulse()
            if self._startup_has_alpha:
                try:
                    self.root.attributes("-alpha", 1.0)
                except Exception:
                    pass
            self.root.lift()
            if self._splash is not None:
                self._splash.lift_top()
                self._splash.fade_out_and_close(on_done=self._after_splash_closed)
            else:
                self._after_splash_closed()

        self._reveal_job = self.root.after(30, _show)

    def _after_splash_closed(self) -> None:
        self._splash = None
        if self._closing or not self.root.winfo_exists():
            return
        self.root.lift()
        try:
            self.root.focus_force()
        except tk.TclError:
            pass
        if self.doc_path is None:
            self._start_welcome_pulse()
        if not self._startup_scan_applied:
            self._scan_poll_job = self.root.after(120, self._poll_late_root_scan)

    # ------------------------------------------------------------------
    # Bottom Bar Visibility & Persistent Setting Button Sync Helpers
    # ------------------------------------------------------------------

    def _show_bottom_bar(self, with_actions: bool = True) -> None:
        if with_actions:
            if not self.btn_approve_all.winfo_manager():
                self.btn_approve_all.pack(side="right", padx=(6, 14), pady=7, before=self.status_label)
        else:
            if self.btn_approve_all.winfo_manager():
                self.btn_approve_all.pack_forget()
            if self.btn_dups.winfo_manager():
                self.btn_dups.pack_forget()
        if not self.bottom_bar.winfo_manager():
            self.bottom_bar.pack(fill="x", side="bottom", before=self.main_container)

    def _hide_bottom_bar(self) -> None:
        if self.bottom_bar.winfo_manager():
            self.bottom_bar.pack_forget()

    def _sync_smart_button(self) -> None:
        self.btn_smart.set_style(
            text=f"Smart Match: {'ON' if self.use_smart else 'OFF'}",
            fg=(Theme.ACCENT if self.use_smart else Theme.TEXT_MUTED),
            border=(Theme.ACCENT_DARK if self.use_smart else Theme.BORDER),
        )

    def _sync_backup_button(self) -> None:
        self.btn_backup.set_style(
            text=f"Backup: {'ON' if self.create_backup else 'OFF'}",
            fg=(Theme.OK_FG if self.create_backup else Theme.WARN_FG),
            border=(Theme.OK_BORDER if self.create_backup else Theme.WARN_BORDER),
        )

    def _sync_fold_button(self) -> None:
        self.btn_fold.set_style(
            text=("Changes Only" if self.context_only else "Full File"),
            bg=(Theme.ACCENT_DARK if self.context_only else Theme.BG_CARD),
            fg=(Theme.ACCENT_HOVER if self.context_only else Theme.TEXT_SEC),
            border=(Theme.ACCENT if self.context_only else Theme.BORDER),
        )

    def _apply_diff_mode_layout(self) -> None:
        self.btn_diff_mode.set_text("Side-by-Side" if self.diff_mode == "side" else "Unified")
        if self.diff_mode == "unified":
            self.left_wrap.grid_remove()
            self.mid_divider.grid_remove()
            self.right_wrap.grid_configure(column=0, columnspan=3)
            self.editors_grid.columnconfigure(0, weight=1, uniform="")
            self.editors_grid.columnconfigure(2, weight=0, uniform="")
            self.pane_hdrs.pack_forget()
        else:
            self.right_wrap.grid_configure(column=2, columnspan=1)
            self.left_wrap.grid()
            self.mid_divider.grid()
            self.editors_grid.columnconfigure(0, weight=1, uniform="split")
            self.editors_grid.columnconfigure(2, weight=1, uniform="split")
            if not self.pane_hdrs.winfo_manager():
                self.pane_hdrs.pack(fill="x", before=self.diff_body)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_shell_layout(self) -> None:
        # Top Header Toolbar
        self.topbar = tk.Frame(self.root, bg=Theme.BG_SIDEBAR, height=56)
        self.topbar.pack(fill="x", side="top")
        self.topbar.pack_propagate(False)
        self.topbar_border = tk.Frame(self.root, bg=Theme.BORDER, height=1)
        self.topbar_border.pack(fill="x", side="top")

        # Bottom Status / Action Bar (border + bar) — hidden in empty state until a file is loaded
        self.bottom_bar = tk.Frame(self.root, bg=Theme.BG_SIDEBAR)
        tk.Frame(self.bottom_bar, bg=Theme.BORDER, height=1).pack(fill="x", side="top")
        self.statusbar = tk.Frame(self.bottom_bar, bg=Theme.BG_SIDEBAR, height=46)
        self.statusbar.pack(fill="x", side="top")
        self.statusbar.pack_propagate(False)

        self.btn_approve_all = FlatButton(
            self.statusbar, "✓ Approve All (0)", self.approve_all_changes,
            bg=Theme.BG_ELEVATED, hover_bg=Theme.BG_ELEVATED, fg=Theme.TEXT_MUTED,
            border=Theme.BORDER, font=(self.ui_font, 9, "bold"), padx=18, pady=6, disabled=True,
        )
        self.btn_approve_all.pack(side="right", padx=(6, 14), pady=7)

        self.btn_dups = FlatButton(
            self.statusbar, f"Duplicates: Keep {self.keep_duplicates.title()}", self.toggle_keep_duplicates,
            bg=Theme.BG_CARD, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.WARN_FG,
            border=Theme.WARN_BORDER, font=(self.ui_font, 8), padx=10, pady=4,
        )

        self.status_label = tk.Label(
            self.statusbar, text=self._default_status_hint(),
            bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_SEC, font=(self.ui_font, 9), anchor="w", padx=14,
        )
        self.status_label.pack(side="left", fill="x", expand=True)

        # Safe right-side toolbar settings (nothing destructive near close X!)
        self.btn_restore = FlatButton(
            self.topbar, "↩ Restore", self.open_restore_dialog,
            bg=Theme.BG_CARD, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.TEXT_SEC,
            border=Theme.BORDER, font=(self.ui_font, 9), padx=11, pady=5,
        )
        self.btn_restore.pack(side="right", padx=(4, 14))

        self.btn_smart = FlatButton(
            self.topbar, "Smart Match: ON", self.toggle_smart_mode,
            bg=Theme.BG_CARD, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.ACCENT,
            border=Theme.ACCENT_DARK, font=(self.ui_font, 9), padx=11, pady=5,
        )
        self.btn_smart.pack(side="right", padx=5)
        self._sync_smart_button()

        self.btn_backup = FlatButton(
            self.topbar, "Backup: ON", self.toggle_backup_mode,
            bg=Theme.BG_CARD, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.OK_FG,
            border=Theme.OK_BORDER, font=(self.ui_font, 9), padx=11, pady=5,
        )
        self.btn_backup.pack(side="right", padx=5)
        self._sync_backup_button()

        # Left side of topbar
        brand = tk.Frame(self.topbar, bg=Theme.BG_SIDEBAR)
        brand.pack(side="left", padx=(14, 16))
        logo_cv = tk.Canvas(brand, width=26, height=26, bg=Theme.BG_SIDEBAR, highlightthickness=0)
        logo_cv.pack(side="left", padx=(0, 8))
        _draw_rounded_rect(logo_cv, 2, 2, 24, 24, 6, fill=Theme.ACCENT_DARK, outline=Theme.ACCENT, width=1.5)
        logo_cv.create_line(8, 9, 13, 13, 8, 17, fill=Theme.ACCENT_HOVER, width=2, capstyle=tk.ROUND, joinstyle=tk.ROUND)
        logo_cv.create_line(14, 17, 19, 17, fill=Theme.BADGE_NEW, width=2, capstyle=tk.ROUND)
        tk.Label(brand, text="PatchDeck", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT, font=(self.ui_font, 12, "bold")).pack(side="left")

        self.btn_open_doc = FlatButton(
            self.topbar, "Open .md / .txt", self.browse_markdown_file,
            bg=Theme.ACCENT_BTN, hover_bg=Theme.ACCENT_BTN_HOVER, fg="#ffffff",
            border=Theme.ACCENT, font=(self.ui_font, 9, "bold"), padx=12, pady=5,
        )
        self.btn_open_doc.pack(side="left", padx=(0, 8))

        init_root_name = self.project_root.name or str(self.project_root)
        if len(init_root_name) > 22:
            init_root_name = init_root_name[:19] + "..."
        self.btn_project_root = FlatButton(
            self.topbar, f"📁 {init_root_name}", self.browse_project_root,
            bg=Theme.BG_CARD, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.TEXT,
            border=Theme.BORDER, font=(self.ui_font, 9), padx=11, pady=5,
        )
        self.btn_project_root.pack(side="left", padx=(0, 8))

        # Clear button on the left side of the top bar (resets workspace for a new spec/project)
        self.btn_clear = FlatButton(
            self.topbar, "✕ Clear", self.clear_workspace,
            bg=Theme.BG_CARD, hover_bg=Theme.CLEAR_HOVER_BG, fg=Theme.TEXT_MUTED,
            border=Theme.BORDER, hover_border=Theme.CLEAR_HOVER_BORDER,
            font=(self.ui_font, 9), padx=10, pady=5, disabled=True,
        )
        self.btn_clear.pack(side="left", padx=(0, 8))

        self.btn_subtree = FlatButton(
            self.topbar, "Subtree", self.open_subtree_picker,
            bg=Theme.WARN_BG, hover_bg="#3d2c12", fg=Theme.WARN_FG,
            border=Theme.WARN_BORDER, font=(self.ui_font, 9, "bold"), padx=10, pady=5,
        )

        # Center area (bottom_bar remains unpacked until a .md / .txt file is loaded)
        self.main_container = tk.Frame(self.root, bg=Theme.BG_DEEP)
        self.main_container.pack(fill="both", expand=True)

        self._build_welcome_screen()
        self.welcome_frame.pack(fill="both", expand=True)

    def _build_workspace_layout(self) -> None:
        self._build_workspace()

    def _build_welcome_screen(self) -> None:
        self.welcome_frame = tk.Frame(self.main_container, bg=Theme.BG_DEEP)
        self.welcome_canvas = tk.Canvas(self.welcome_frame, bg=Theme.BG_DEEP, highlightthickness=0, bd=0, cursor="hand2")
        self.welcome_canvas.pack(fill="both", expand=True)
        self.welcome_canvas.bind("<Configure>", lambda _e: self._paint_welcome_dropzone())
        self.welcome_canvas.bind("<Motion>", self._on_welcome_motion)
        self.welcome_canvas.bind("<Leave>", self._on_welcome_leave)
        self.welcome_canvas.bind("<Button-1>", self._on_welcome_click)

    def _paint_welcome_dropzone(self) -> None:
        c = self.welcome_canvas
        w = max(c.winfo_width(), 200)
        h = max(c.winfo_height(), 200)
        c.delete("all")

        dragging = self._dnd_dragging
        hover = self._welcome_hover or dragging

        cw, ch = max(320, min(600, w - 90)), max(230, min(330, h - 90))
        cx, cy = w / 2.0, h / 2.0
        x1, y1, x2, y2 = cx - cw / 2.0, cy - ch / 2.0, cx + cw / 2.0, cy + ch / 2.0
        self._welcome_bounds = (x1, y1, x2, y2)

        # In-place layered box shadow / ambient glow (no extra overlay layer)
        if dragging:
            _draw_rounded_rect(c, x1 - 20, y1 - 14, x2 + 20, y2 + 26, 36, fill="#08101a", outline="")
            for pad, r_add, col in (
                (22, 18, "#0c1929"),
                (16, 14, "#0c243a"),
                (11, 10, "#0d3250"),
                (7, 7, "#0c4266"),
                (3, 3, "#0d5780"),
            ):
                _draw_rounded_rect(
                    c, x1 - pad, y1 - pad + 2, x2 + pad, y2 + pad + 2,
                    20 + r_add, fill=col, outline="",
                )
        elif hover:
            for pad, r_add, col in (
                (12, 10, "#0d1b2c"),
                (7, 6, "#0d2a44"),
                (3, 3, "#0c3c5c"),
            ):
                _draw_rounded_rect(
                    c, x1 - pad, y1 - pad + 1, x2 + pad, y2 + pad + 1,
                    20 + r_add, fill=col, outline="",
                )
        else:
            _draw_rounded_rect(c, x1 - 6, y1 - 6, x2 + 6, y2 + 6, 24, fill="#132033", outline="")

        card_fill = "#132238" if dragging else ("#121a2b" if hover else "#0f1522")
        _draw_rounded_rect(c, x1, y1, x2, y2, 20, fill=card_fill, outline="")

        if dragging:
            _draw_rounded_rect(c, x1 + 6, y1 + 6, x2 - 6, y2 - 6, 16, fill="", outline="#154769", width=4.0)
        _draw_rounded_dashed_border(
            c, x1 + 6, y1 + 6, x2 - 6, y2 - 6, 16,
            fill=(Theme.TEAL if dragging else Theme.ACCENT),
            width=(2.8 if dragging else (2.5 if hover else 2.0)),
            dash=(10, 7),
            dashoffset=self._welcome_dash_offset,
        )

        iy = cy - 52
        if dragging:
            c.create_oval(cx - 40, iy - 40, cx + 40, iy + 40, fill="#102c44", outline="")
        c.create_oval(
            cx - 34, iy - 34, cx + 34, iy + 34,
            fill=("#173654" if dragging else "#15253d"),
            outline=(Theme.ACCENT if dragging else Theme.ACCENT_DARK),
            width=(2.0 if dragging else 1.5),
        )
        c.create_rectangle(
            cx - 11, iy - 16, cx + 11, iy + 14,
            outline=(Theme.TEAL if dragging else Theme.ACCENT_HOVER), width=2,
        )
        arrow_col = Theme.TEAL if dragging else Theme.ACCENT
        c.create_line(cx, iy + 7, cx, iy - 8, fill=arrow_col, width=2.2, capstyle=tk.ROUND)
        c.create_line(cx - 6, iy - 2, cx, iy - 8, cx + 6, iy - 2, fill=arrow_col, width=2.2, capstyle=tk.ROUND, joinstyle=tk.ROUND)

        title = "Release to load your file" if dragging else "Drop your .md or .txt file here"
        subtitle = (
            "Supports .md / .markdown / .txt specs  —  or a project folder"
            if dragging
            else "Or click anywhere in this zone to browse  •  Ctrl+O"
        )
        badge_text = (
            "Ready to parse & open side-by-side Git diff preview"
            if dragging
            else "Python  •  JS / TS  •  LaTeX / BibTeX  •  Rust  •  Go  •  C/C++  •  +More"
        )

        c.create_text(cx, cy + 16, text=title, fill=("#ffffff" if dragging else Theme.TEXT), font=(self.ui_font, 16, "bold"))
        c.create_text(cx, cy + 44, text=subtitle, fill=(Theme.ACCENT_HOVER if dragging else Theme.TEXT_SEC), font=(self.ui_font, 10))

        pw, ph = min(cw - 60, 440), 28
        _draw_rounded_rect(
            c, cx - pw / 2.0, cy + 68, cx + pw / 2.0, cy + 68 + ph, 12,
            fill=("#132c42" if dragging else "#172235"),
            outline=(Theme.ACCENT_DARK if dragging else Theme.BORDER),
            width=1,
        )
        c.create_text(
            cx, cy + 68 + ph / 2.0, text=badge_text,
            fill=(Theme.TEAL if dragging else Theme.ACCENT),
            font=(self.ui_font, 8, "bold"),
        )

        if y2 + 28 < h - 20:
            if dragging:
                note = "Move cursor outside the window or press Esc to cancel"
                note_fg = Theme.TEXT_SEC
            elif HAS_TKDND:
                note = "Native drag & drop active — drop a .md / .txt file or a project folder anywhere"
                note_fg = Theme.TEXT_MUTED
            elif os.name == "nt":
                note = "Windows drop enabled — or click above to open dark file explorer  •  pip install tkinterdnd2 for hover preview"
                note_fg = Theme.TEXT_MUTED
            else:
                note = "Click above or press Ctrl+O to open dark file explorer  •  pip install tkinterdnd2 for native OS drag & drop"
                note_fg = Theme.TEXT_MUTED
            c.create_text(cx, y2 + 28, text=note, fill=note_fg, font=(self.ui_font, 9))

    def _start_welcome_pulse(self) -> None:
        if self._welcome_dash_job is not None:
            return

        def _tick() -> None:
            if self._closing or not self.welcome_frame.winfo_ismapped():
                self._welcome_dash_job = None
                return
            if self._dnd_dragging:
                self._welcome_dash_offset = (self._welcome_dash_offset - 2) % 17
                self._paint_welcome_dropzone()
            elif self._welcome_hover:
                self._welcome_dash_offset = (self._welcome_dash_offset - 1) % 17
                self._paint_welcome_dropzone()
            self._welcome_dash_job = self.root.after(48, _tick)

        self._welcome_dash_job = self.root.after(48, _tick)

    def _on_welcome_motion(self, event: tk.Event) -> None:
        b = getattr(self, "_welcome_bounds", (0, 0, 0, 0))
        inside = b[0] <= event.x <= b[2] and b[1] <= event.y <= b[3]
        if inside != self._welcome_hover:
            self._welcome_hover = inside
            self._paint_welcome_dropzone()

    def _on_welcome_leave(self, _e: tk.Event) -> None:
        if self._welcome_hover:
            self._welcome_hover = False
            self._paint_welcome_dropzone()

    def _on_welcome_click(self, event: tk.Event) -> None:
        b = getattr(self, "_welcome_bounds", (0, 0, 0, 0))
        if b[0] <= event.x <= b[2] and b[1] <= event.y <= b[3]:
            self.browse_markdown_file()

    def _build_workspace(self) -> None:
        self.workspace_frame = tk.Frame(self.main_container, bg=Theme.BG_DEEP)

        self.global_banner = tk.Frame(self.workspace_frame, bg=Theme.WARN_BG, padx=14, pady=6)
        self.global_banner_lbl = tk.Label(self.global_banner, text="", bg=Theme.WARN_BG, fg=Theme.WARN_FG, font=(self.ui_font, 9), anchor="w")
        self.global_banner_lbl.pack(side="left", fill="x", expand=True)
        self.global_banner_btn = FlatButton(self.global_banner, "Choose Subtree...", self.open_subtree_picker, bg="#3f2d10", hover_bg="#573d14", fg=Theme.WARN_FG, border=Theme.WARN_BORDER, font=(self.ui_font, 8, "bold"), padx=10, pady=3)
        self.global_banner_btn.pack(side="right", padx=(8, 0))

        self.paned = tk.PanedWindow(self.workspace_frame, orient="horizontal", bg=Theme.BORDER, sashwidth=4, sashrelief="flat", bd=0, showhandle=False)
        self.paned.pack(fill="both", expand=True)

        self.sidebar = tk.Frame(self.paned, bg=Theme.BG_SIDEBAR, width=self.sidebar_width)
        self.paned.add(self.sidebar, minsize=260, width=self.sidebar_width)

        sb_hdr = tk.Frame(self.sidebar, bg=Theme.BG_SIDEBAR, padx=12, pady=10)
        sb_hdr.pack(fill="x")
        tk.Label(sb_hdr, text="CHANGES", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_SEC, font=(self.ui_font, 8, "bold")).pack(side="left")
        self.sb_counts_lbl = tk.Label(sb_hdr, text="", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 8, "bold"))
        self.sb_counts_lbl.pack(side="right")

        self.doc_info_lbl = tk.Label(self.sidebar, text="", bg=Theme.BG_SIDEBAR, fg=Theme.ACCENT, font=(self.ui_font, 8), anchor="w", padx=12)
        self.doc_info_lbl.pack(fill="x", pady=(0, 6))

        search_wrap = tk.Frame(self.sidebar, bg=Theme.BG_INPUT, highlightthickness=1, highlightbackground=Theme.BORDER, highlightcolor=Theme.BORDER)
        search_wrap.pack(fill="x", padx=10, pady=(0, 8))
        tk.Label(search_wrap, text="⌕", bg=Theme.BG_INPUT, fg=Theme.TEXT_MUTED, font=(self.ui_font, 10)).pack(side="left", padx=(8, 4))
        self.search_entry = tk.Entry(search_wrap, textvariable=self.search_var, bg=Theme.BG_INPUT, fg=Theme.TEXT, insertbackground=Theme.ACCENT, relief="flat", bd=0, font=(self.ui_font, 9))
        self.search_entry.pack(side="left", fill="x", expand=True, pady=5, padx=(0, 6))

        pills_row = tk.Frame(self.sidebar, bg=Theme.BG_SIDEBAR, padx=10)
        pills_row.pack(fill="x", pady=(0, 6))
        self._filter_btns: Dict[str, FlatButton] = {}
        for key, lbl in (("all", "All"), ("changed", "Changed"), ("new", "New"), ("warn", "Warn")):
            b = FlatButton(
                pills_row, lbl, command=lambda k=key: self.set_filter(k),
                bg=(Theme.ACCENT_DARK if key == "all" else Theme.BG_CARD),
                hover_bg=Theme.BG_BTN_HOVER,
                fg=(Theme.ACCENT_HOVER if key == "all" else Theme.TEXT_SEC),
                border=(Theme.ACCENT if key == "all" else Theme.BORDER),
                font=(self.ui_font, 8, "bold"), padx=8, pady=2,
            )
            b.pack(side="left", padx=(0, 5))
            self._filter_btns[key] = b

        sel_row = tk.Frame(self.sidebar, bg=Theme.BG_SIDEBAR, padx=10)
        sel_row.pack(fill="x", pady=(0, 6))
        FlatButton(sel_row, "Check All Changed", self.select_all_changed, bg=Theme.BG_SIDEBAR, hover_bg=Theme.BG_CARD, fg=Theme.TEXT_MUTED, border=Theme.BG_SIDEBAR, hover_border=Theme.BORDER, font=(self.ui_font, 8), padx=5, pady=2).pack(side="left")
        FlatButton(sel_row, "Check All", self.select_all, bg=Theme.BG_SIDEBAR, hover_bg=Theme.BG_CARD, fg=Theme.TEXT_MUTED, border=Theme.BG_SIDEBAR, hover_border=Theme.BORDER, font=(self.ui_font, 8), padx=5, pady=2).pack(side="left", padx=(3, 0))
        FlatButton(sel_row, "Uncheck All", self.select_none, bg=Theme.BG_SIDEBAR, hover_bg=Theme.BG_CARD, fg=Theme.TEXT_MUTED, border=Theme.BG_SIDEBAR, hover_border=Theme.BORDER, font=(self.ui_font, 8), padx=5, pady=2).pack(side="left", padx=(3, 0))

        tk.Frame(self.sidebar, bg=Theme.BORDER, height=1).pack(fill="x")

        self.sb_scroll = SmoothScrollFrame(self.sidebar, bg=Theme.BG_SIDEBAR)
        self.sb_scroll.pack(fill="both", expand=True)

        self.editor_pane = tk.Frame(self.paned, bg=Theme.BG_EDITOR)
        self.paned.add(self.editor_pane, minsize=560)

        self.file_hdr = tk.Frame(self.editor_pane, bg=Theme.BG_CARD, padx=14, pady=9)
        self.file_hdr.pack(fill="x")

        fh_right = tk.Frame(self.file_hdr, bg=Theme.BG_CARD)
        fh_right.pack(side="right", padx=(10, 0))
        self.btn_approve_one = FlatButton(fh_right, "✓ Approve & Write", self.approve_current_file, bg=Theme.GREEN_BTN, hover_bg=Theme.GREEN_BTN_HOVER, fg="#ffffff", border="#22c55e", font=(self.ui_font, 9, "bold"), padx=12, pady=4)
        self.btn_approve_one.pack(side="right", padx=(6, 0))
        self.btn_skip_one = FlatButton(fh_right, "Skip", self.toggle_current_included, bg=Theme.BG_ELEVATED, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.TEXT_SEC, border=Theme.BORDER, font=(self.ui_font, 9), padx=10, pady=4)
        self.btn_skip_one.pack(side="right", padx=(6, 0))
        self.btn_edit_after = FlatButton(fh_right, "Edit", self.edit_current_after, bg=Theme.BG_ELEVATED, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.TEXT_SEC, border=Theme.BORDER, font=(self.ui_font, 9), padx=10, pady=4)
        self.btn_edit_after.pack(side="right")

        fh_left = tk.Frame(self.file_hdr, bg=Theme.BG_CARD)
        fh_left.pack(side="left", fill="x", expand=True)
        self.fh_badge = tk.Label(fh_left, text="M", bg=Theme.BG_ELEVATED, fg=Theme.BADGE_MOD, font=(self.mono_font, 9, "bold"), padx=6, pady=2)
        self.fh_badge.pack(side="left", padx=(0, 8))
        self.fh_path = tk.Label(fh_left, text="Select a file", bg=Theme.BG_CARD, fg=Theme.TEXT, font=(self.mono_font, 10, "bold"), anchor="w")
        self.fh_path.pack(side="left")
        self.fh_stats_add = tk.Label(fh_left, text="", bg=Theme.BG_CARD, fg=Theme.DIFF_ADD_FG, font=(self.mono_font, 9, "bold"))
        self.fh_stats_add.pack(side="left", padx=(10, 4))
        self.fh_stats_del = tk.Label(fh_left, text="", bg=Theme.BG_CARD, fg=Theme.DIFF_DEL_FG, font=(self.mono_font, 9, "bold"))
        self.fh_stats_del.pack(side="left")

        self.diff_toolbar = tk.Frame(self.editor_pane, bg=Theme.BG_SIDEBAR, padx=14, pady=5)
        self.diff_toolbar.pack(fill="x")
        self.btn_fold = FlatButton(self.diff_toolbar, "Full File", self.toggle_context_fold, bg=Theme.BG_CARD, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.TEXT_SEC, border=Theme.BORDER, font=(self.ui_font, 8), padx=8, pady=2)
        self.btn_fold.pack(side="right", padx=(6, 0))
        self._sync_fold_button()
        self.btn_diff_mode = FlatButton(self.diff_toolbar, "Side-by-Side", self.toggle_diff_mode, bg=Theme.ACCENT_DARK, hover_bg="#0e5a84", fg=Theme.ACCENT_HOVER, border=Theme.ACCENT, font=(self.ui_font, 8, "bold"), padx=9, pady=2)
        self.btn_diff_mode.pack(side="right", padx=(6, 0))
        self.btn_next_hunk = FlatButton(self.diff_toolbar, "↓ Next", lambda: self.jump_hunk(1), font=(self.ui_font, 8), padx=8, pady=2)
        self.btn_next_hunk.pack(side="right", padx=(4, 0))
        self.btn_prev_hunk = FlatButton(self.diff_toolbar, "↑ Prev", lambda: self.jump_hunk(-1), font=(self.ui_font, 8), padx=8, pady=2)
        self.btn_prev_hunk.pack(side="right", padx=(8, 0))
        self.hunk_lbl = tk.Label(self.diff_toolbar, text="", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 8))
        self.hunk_lbl.pack(side="right")
        self.fh_meta = tk.Label(self.diff_toolbar, text="", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 8), anchor="w")
        self.fh_meta.pack(side="left", fill="x", expand=True)

        self.warn_slot = tk.Frame(self.editor_pane, bg=Theme.BG_EDITOR)
        self.warn_slot.pack(fill="x")
        self.file_warn_banner = tk.Frame(self.warn_slot, bg=Theme.WARN_BG, padx=14, pady=5)
        self.file_warn_lbl = tk.Label(self.file_warn_banner, text="", bg=Theme.WARN_BG, fg=Theme.WARN_FG, font=(self.ui_font, 8, "bold"), anchor="w")
        self.file_warn_lbl.pack(fill="x")

        tk.Frame(self.editor_pane, bg=Theme.BORDER, height=1).pack(fill="x")

        self.diff_container = tk.Frame(self.editor_pane, bg=Theme.BG_EDITOR)
        self.diff_container.pack(fill="both", expand=True)

        self.pane_hdrs = tk.Frame(self.diff_container, bg=Theme.BG_ELEVATED, height=26)
        self.pane_hdrs.pack(fill="x")
        self.pane_hdrs.pack_propagate(False)
        self.pane_hdrs.columnconfigure(0, weight=1, uniform="ed")
        self.pane_hdrs.columnconfigure(2, weight=1, uniform="ed")
        self.left_pane_hdr = tk.Label(self.pane_hdrs, text="  BEFORE  —  On Disk", bg=Theme.BG_ELEVATED, fg=Theme.DIFF_DEL_FG, font=(self.ui_font, 8, "bold"), anchor="w")
        self.left_pane_hdr.grid(row=0, column=0, sticky="nsew")
        tk.Frame(self.pane_hdrs, bg=Theme.BORDER, width=2).grid(row=0, column=1, sticky="ns")
        self.right_pane_hdr = tk.Label(self.pane_hdrs, text="  AFTER  —  Proposed from Markdown", bg=Theme.BG_ELEVATED, fg=Theme.DIFF_ADD_FG, font=(self.ui_font, 8, "bold"), anchor="w")
        self.right_pane_hdr.grid(row=0, column=2, sticky="nsew")

        self.diff_body = tk.Frame(self.diff_container, bg=Theme.BG_EDITOR)
        self.diff_body.pack(fill="both", expand=True)

        right_rail = tk.Frame(self.diff_body, bg=Theme.BG_EDITOR)
        right_rail.pack(side="right", fill="y")
        self._vscroll = ttk.Scrollbar(right_rail, orient="vertical", style="Dark.Vertical.TScrollbar", command=self._on_vscroll_cmd)
        self._vscroll.pack(side="right", fill="y")
        self.ruler = tk.Canvas(right_rail, width=12, bg="#0d1118", highlightthickness=0, bd=0, cursor="hand2")
        self.ruler.pack(side="left", fill="y")
        self.ruler.bind("<Button-1>", self._on_ruler_click)
        self.ruler.bind("<B1-Motion>", self._on_ruler_click)
        self.ruler.bind("<Configure>", lambda _e: self._draw_ruler())

        self._hscroll = ttk.Scrollbar(self.diff_body, orient="horizontal", style="Dark.Horizontal.TScrollbar", command=self._on_hscroll_cmd)
        self._hscroll.pack(side="bottom", fill="x")

        self.editors_grid = tk.Frame(self.diff_body, bg=Theme.BG_EDITOR)
        self.editors_grid.pack(side="left", fill="both", expand=True)
        self.editors_grid.rowconfigure(0, weight=1)
        self.editors_grid.columnconfigure(0, weight=1, uniform="split")
        self.editors_grid.columnconfigure(2, weight=1, uniform="split")

        self.left_wrap = tk.Frame(self.editors_grid, bg=Theme.BG_EDITOR)
        self.left_wrap.grid(row=0, column=0, sticky="nsew")
        self.left_gutter = self._make_gutter_widget(self.left_wrap)
        self.left_gutter.pack(side="left", fill="y")
        self.left_text = self._make_code_widget(self.left_wrap)
        self.left_text.pack(side="left", fill="both", expand=True)

        self.mid_divider = tk.Frame(self.editors_grid, bg=Theme.BORDER, width=2)
        self.mid_divider.grid(row=0, column=1, sticky="ns")

        self.right_wrap = tk.Frame(self.editors_grid, bg=Theme.BG_EDITOR)
        self.right_wrap.grid(row=0, column=2, sticky="nsew")
        self.right_gutter = self._make_gutter_widget(self.right_wrap)
        self.right_gutter.pack(side="left", fill="y")
        self.right_text = self._make_code_widget(self.right_wrap)
        self.right_text.pack(side="left", fill="both", expand=True)

        for g in (self.left_gutter, self.right_gutter):
            g.tag_configure("g_add", background=Theme.DIFF_ADD_GUTTER, foreground=Theme.DIFF_ADD_FG)
            g.tag_configure("g_del", background=Theme.DIFF_DEL_GUTTER, foreground=Theme.DIFF_DEL_FG)
            g.tag_configure("g_phantom", background=Theme.DIFF_PHANTOM_BG, foreground=Theme.DIFF_PHANTOM_BG)
            g.tag_configure("g_fold", background=Theme.DIFF_FOLD_BG, foreground=Theme.DIFF_FOLD_FG)
            g.tag_configure("g_norm", background=Theme.BG_GUTTER, foreground=Theme.TEXT_MUTED)

        for t in (self.left_text, self.right_text):
            t.tag_configure("diff_phantom", background=Theme.DIFF_PHANTOM_BG)
            t.tag_configure("diff_del", background=Theme.DIFF_DEL_BG)
            t.tag_configure("diff_add", background=Theme.DIFF_ADD_BG)
            t.tag_configure("diff_word_del", background=Theme.DIFF_DEL_WORD)
            t.tag_configure("diff_word_add", background=Theme.DIFF_ADD_WORD)
            t.tag_configure("diff_fold", background=Theme.DIFF_FOLD_BG, foreground=Theme.DIFF_FOLD_FG, justify="center")
            t.tag_configure("syn_kw", foreground=Theme.SYN_KW)
            t.tag_configure("syn_str", foreground=Theme.SYN_STR)
            t.tag_configure("syn_com", foreground=Theme.SYN_COM)
            t.tag_configure("syn_num", foreground=Theme.SYN_NUM)
            t.tag_configure("syn_fn", foreground=Theme.SYN_FN)
            t.tag_configure("syn_type", foreground=Theme.SYN_TYPE)
            t.tag_configure("syn_attr", foreground=Theme.SYN_ATTR)
            t.tag_raise("diff_del", "diff_phantom")
            t.tag_raise("diff_add", "diff_phantom")
            t.tag_raise("diff_word_del", "diff_del")
            t.tag_raise("diff_word_add", "diff_add")
            t.tag_raise("diff_fold", "diff_word_add")
            for st in _SYN_TAG_MAP.values():
                t.tag_raise(st)
            t.tag_raise("sel")

        # Apply persisted diff mode (side-by-side vs unified)
        self._apply_diff_mode_layout()

        self._ctx_menu = tk.Menu(self.root, tearoff=0, bg=Theme.BG_CARD, fg=Theme.TEXT, activebackground=Theme.BG_SELECTED, activeforeground=Theme.TEXT, bd=1)
        self._ctx_menu.add_command(label="Copy Selection", command=self._copy_active_selection)
        self._ctx_menu.add_command(label="Copy Full Proposed Code", command=self._copy_full_proposed)

    def _make_gutter_widget(self, parent: tk.Misc) -> tk.Text:
        w = tk.Text(
            parent, width=7, bg=Theme.BG_GUTTER, fg=Theme.TEXT_MUTED, font=self.code_font_obj,
            relief="flat", bd=0, highlightthickness=0, padx=4, pady=6, spacing1=1, spacing2=0, spacing3=1,
            wrap="none", state="disabled", cursor="arrow", takefocus=0,
        )
        w.configure(yscrollcommand=lambda f, l, src=w: self._on_yscroll_from(src, f, l))
        self._bind_editor_wheel(w)
        return w

    def _make_code_widget(self, parent: tk.Misc) -> tk.Text:
        w = tk.Text(
            parent, bg=Theme.BG_EDITOR, fg=Theme.TEXT, selectbackground=Theme.SEL_BG, selectforeground=Theme.SEL_FG,
            font=self.code_font_obj, relief="flat", bd=0, highlightthickness=0,
            padx=10, pady=6, spacing1=1, spacing2=0, spacing3=1,
            wrap="none", state="disabled", cursor="xterm", tabs=(self.code_font_obj.measure("    "),),
        )
        w.configure(
            yscrollcommand=lambda f, l, src=w: self._on_yscroll_from(src, f, l),
            xscrollcommand=lambda f, l, src=w: self._on_xscroll_from(src, f, l),
        )
        self._bind_editor_wheel(w)
        w.bind("<Button-3>", lambda e, widget=w: self._show_ctx_menu(e, widget))
        if sys.platform == "darwin":
            w.bind("<Button-2>", lambda e, widget=w: self._show_ctx_menu(e, widget))
        return w

    def _bind_editor_wheel(self, widget: tk.Misc) -> None:
        widget.bind("<MouseWheel>", self._on_editor_wheel)
        widget.bind("<Shift-MouseWheel>", self._on_editor_hwheel)
        widget.bind("<Button-4>", lambda _e: self._scroll_editors_units(-3, "y"))
        widget.bind("<Button-5>", lambda _e: self._scroll_editors_units(3, "y"))

    # ------------------------------------------------------------------
    # Clear / Reset Workspace
    # ------------------------------------------------------------------

    def _update_clear_button(self) -> None:
        has_content = bool(self.doc_path or self.raw_blocks or self.plans or self.has_explicit_root)
        if has_content:
            self.btn_clear.set_style(
                bg=Theme.BG_CARD, hover_bg=Theme.CLEAR_HOVER_BG,
                fg=Theme.CLEAR_FG, border=Theme.BORDER,
                hover_border=Theme.CLEAR_HOVER_BORDER, disabled=False,
            )
        else:
            self.btn_clear.set_style(
                bg=Theme.BG_CARD, hover_bg=Theme.BG_CARD,
                fg=Theme.TEXT_MUTED, border=Theme.BORDER,
                hover_border=Theme.BORDER, disabled=True,
            )

    def clear_workspace(self) -> None:
        if any(p.manually_edited and not p.applied for p in self.plans):
            ok = DarkConfirmDialog(
                self.root,
                "Clear Workspace?",
                "You have unsaved manual edits in the proposed code.\nClear the workspace and discard them?",
                self.ui_font,
                confirm_text="Clear Workspace",
                accent_bg=Theme.ERR_BORDER,
                accent_hover="#dc2626",
            ).result
            if not ok:
                return

        self._set_dnd_dragging(False)
        self.doc_path = None
        self.raw_blocks = []
        self.plans = []
        self.dominant_prefix = ""
        self.duplicates = []
        self.collisions = []
        self.subroot_options = []
        self.forced_subroot = None
        self.selected_idx = None
        self.has_explicit_root = False
        self.project_root = Path.cwd().resolve()
        self._diff_cache.clear()
        self.current_rows = []
        self.current_hunks = []
        self.current_hunk_pos = -1

        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
            self._search_job = None
        self.search_var.set("")
        self.filter_mode = "all"
        for k, b in self._filter_btns.items():
            act = (k == "all")
            b.set_style(
                bg=(Theme.ACCENT_DARK if act else Theme.BG_CARD),
                fg=(Theme.ACCENT_HOVER if act else Theme.TEXT_SEC),
                border=(Theme.ACCENT if act else Theme.BORDER),
            )

        for child in self.sb_scroll.inner.winfo_children():
            child.destroy()
        self._row_refs.clear()
        self.sb_scroll.scroll_to_top()
        self.sb_counts_lbl.configure(text="")
        self.doc_info_lbl.configure(text="")

        for w in (self.left_gutter, self.left_text, self.right_gutter, self.right_text):
            _apply_grouped_tags(w, "", {})
        self.fh_path.configure(text="Select a file")
        self.fh_badge.configure(text="—", fg=Theme.TEXT_MUTED)
        self.fh_stats_add.configure(text="")
        self.fh_stats_del.configure(text="")
        self.fh_meta.configure(text="")
        self.hunk_lbl.configure(text="")
        self._draw_ruler()

        self.global_banner.pack_forget()
        if self._warn_banner_visible:
            self.file_warn_banner.pack_forget()
            self._warn_banner_visible = False
        self.btn_subtree.pack_forget()
        self.btn_dups.pack_forget()

        if self._toast_job is not None:
            self.root.after_cancel(self._toast_job)
            self._toast_job = None
        self._pre_drag_status = None
        self.status_label.configure(text=self._default_status_hint(), fg=Theme.TEXT_SEC)
        self._hide_bottom_bar()

        if self.workspace_frame.winfo_ismapped():
            self.workspace_frame.pack_forget()
            self.welcome_frame.pack(fill="both", expand=True)

        self._welcome_hover = False
        self._welcome_dash_offset = 0
        self.root.update_idletasks()
        self._paint_welcome_dropzone()
        self._start_welcome_pulse()

        self._update_approve_all_button()
        self._update_clear_button()
        self.root.title("PatchDeck — Markdown Project Updater")
        init_name = self.project_root.name or str(self.project_root)
        if len(init_name) > 22:
            init_name = init_name[:19] + "..."
        self.btn_project_root.set_text(f"📁 {init_name}")
        self.root.after(80, self._refresh_root_button)

    # ------------------------------------------------------------------
    # Synchronized Editor Scrolling & Overview Ruler
    # ------------------------------------------------------------------

    def _all_y_widgets(self) -> Tuple[tk.Text, ...]:
        return (self.right_gutter, self.right_text) if self.diff_mode == "unified" else (self.left_gutter, self.left_text, self.right_gutter, self.right_text)

    def _on_yscroll_from(self, source: tk.Text, first: str, last: str) -> None:
        if self._syncing_scroll:
            return
        self._syncing_scroll = True
        try:
            ff, fl = float(first), float(last)
            self._vscroll.set(first, last)
            for w in self._all_y_widgets():
                if w is not source:
                    w.yview_moveto(ff)
            self._update_ruler_viewport(ff, fl)
        finally:
            self._syncing_scroll = False

    def _on_xscroll_from(self, source: tk.Text, first: str, last: str) -> None:
        if self._syncing_scroll:
            return
        self._syncing_scroll = True
        try:
            self._hscroll.set(first, last)
            if self.diff_mode == "side":
                (self.right_text if source is self.left_text else self.left_text).xview_moveto(float(first))
        finally:
            self._syncing_scroll = False

    def _on_vscroll_cmd(self, *args) -> None:
        self._syncing_scroll = True
        try:
            for w in self._all_y_widgets():
                w.yview(*args)
            f, l = self.right_text.yview()
            self._vscroll.set(str(f), str(l))
            self._update_ruler_viewport(f, l)
        finally:
            self._syncing_scroll = False

    def _on_hscroll_cmd(self, *args) -> None:
        self._syncing_scroll = True
        try:
            for w in ((self.right_text,) if self.diff_mode == "unified" else (self.left_text, self.right_text)):
                w.xview(*args)
            f, l = self.right_text.xview()
            self._hscroll.set(str(f), str(l))
        finally:
            self._syncing_scroll = False

    def _scroll_editors_units(self, units: int, axis: str) -> str:
        self._syncing_scroll = True
        try:
            if axis == "y":
                for w in self._all_y_widgets():
                    w.yview_scroll(units, "units")
                f, l = self.right_text.yview()
                self._vscroll.set(str(f), str(l))
                self._update_ruler_viewport(f, l)
            else:
                for w in ((self.right_text,) if self.diff_mode == "unified" else (self.left_text, self.right_text)):
                    w.xview_scroll(units, "units")
                f, l = self.right_text.xview()
                self._hscroll.set(str(f), str(l))
        finally:
            self._syncing_scroll = False
        return "break"

    def _on_editor_wheel(self, event: tk.Event) -> str:
        units = (-int(event.delta) if event.delta else 0) if sys.platform == "darwin" else (int(-event.delta / 120) * 3 if abs(event.delta) >= 120 else (-1 if event.delta > 0 else 1))
        return self._scroll_editors_units(units, "y")

    def _on_editor_hwheel(self, event: tk.Event) -> str:
        units = (-int(event.delta) if event.delta else 0) if sys.platform == "darwin" else (int(-event.delta / 120) * 4 if abs(event.delta) >= 120 else (-2 if event.delta > 0 else 2))
        return self._scroll_editors_units(units, "x")

    def _draw_ruler(self) -> None:
        self.ruler.delete("all")
        h, w = max(1, self.ruler.winfo_height()), max(1, self.ruler.winfo_width())
        total = max(1, len(self.current_rows))
        for idx, r in enumerate(self.current_rows):
            if r.kind in ("equal", "fold"):
                continue
            y = (idx / total) * h
            th = max(2.0, h / total)
            col = Theme.DIFF_ADD_FG if r.kind == "insert" else (Theme.DIFF_DEL_FG if r.kind == "delete" else Theme.BADGE_MOD)
            self.ruler.create_rectangle(2, y, w - 2, min(h, y + th), fill=col, outline="")
        f, l = self.right_text.yview()
        self._update_ruler_viewport(f, l)

    def _update_ruler_viewport(self, first: float, last: float) -> None:
        self.ruler.delete("vp")
        h, w = max(1, self.ruler.winfo_height()), max(1, self.ruler.winfo_width())
        y1 = first * h
        self.ruler.create_rectangle(0, y1, w, max(y1 + 10, last * h), fill="", outline="#526785", width=1, tags="vp")

    def _on_ruler_click(self, event: tk.Event) -> None:
        frac = max(0.0, min(1.0, event.y / max(1, self.ruler.winfo_height())))
        f, l = self.right_text.yview()
        self._on_vscroll_cmd("moveto", max(0.0, min(1.0, frac - max(0.0, l - f) / 2.0)))

    # ------------------------------------------------------------------
    # Drag and Drop Handling (In-Place Highlight — Zero Extra Overlay Layer)
    # ------------------------------------------------------------------

    def _setup_drag_and_drop(self) -> None:
        if HAS_TKDND and DND_FILES is not None:
            targets = (
                self.root,
                self.welcome_canvas,
                self.topbar,
                self.workspace_frame,
                self.sidebar,
                self.sb_scroll.canvas,
                self.sb_scroll.inner,
                self.left_gutter,
                self.left_text,
                self.right_gutter,
                self.right_text,
                self.statusbar,
                self.status_label,
            )
            for widget in targets:
                try:
                    widget.drop_target_register(DND_FILES)
                    widget.dnd_bind("<<DropEnter>>", self._on_dnd_enter)
                    widget.dnd_bind("<<DropPosition>>", self._on_dnd_enter)
                    widget.dnd_bind("<<DropLeave>>", self._on_dnd_leave)
                    widget.dnd_bind("<<Drop>>", self._on_dnd_drop)
                except Exception:
                    pass
            self.root.bind("<Motion>", self._on_normal_activity_during_drag, add="+")
            self.root.bind("<ButtonPress>", self._on_force_end_drag, add="+")
            self.root.bind("<ButtonRelease>", self._on_force_end_drag, add="+")
            self.root.bind("<FocusIn>", self._on_normal_activity_during_drag, add="+")
        elif os.name == "nt":
            self._win_dnd_hook = _WindowsDropHook(self.root, self._handle_dropped_paths)

    def _pointer_inside_root(self) -> bool:
        try:
            px, py = self.root.winfo_pointerxy()
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            rw, rh = self.root.winfo_width(), self.root.winfo_height()
            if not (rx <= px <= rx + rw and ry <= py <= ry + rh):
                return False
            return self.root.winfo_containing(px, py) is not None
        except Exception:
            return False

    def _on_dnd_enter(self, _e: tk.Event) -> None:
        if self._leave_dnd_job is not None:
            try:
                self.root.after_cancel(self._leave_dnd_job)
            except Exception:
                pass
            self._leave_dnd_job = None
        self._dnd_last_event_ts = time.perf_counter()
        if _any_win_mouse_button_down():
            self._dnd_saw_btn_down = True
        self._set_dnd_dragging(True)

    def _on_dnd_leave(self, _e: tk.Event) -> None:
        if self._leave_dnd_job is not None:
            try:
                self.root.after_cancel(self._leave_dnd_job)
            except Exception:
                pass
        self._leave_dnd_job = self.root.after(120, self._check_dnd_after_leave)

    def _check_dnd_after_leave(self) -> None:
        self._leave_dnd_job = None
        if self._closing or not self.root.winfo_exists():
            return
        if not self._pointer_inside_root() or (self._dnd_saw_btn_down and not _any_win_mouse_button_down()):
            self._set_dnd_dragging(False)

    def _dnd_watchdog(self) -> None:
        self._dnd_watchdog_job = None
        if self._closing or not self.root.winfo_exists() or not self._dnd_dragging:
            return
        if not self._pointer_inside_root():
            self._set_dnd_dragging(False)
            return
        if self._dnd_saw_btn_down and not _any_win_mouse_button_down():
            self._set_dnd_dragging(False)
            return
        self._dnd_watchdog_job = self.root.after(140, self._dnd_watchdog)

    def _on_normal_activity_during_drag(self, _e: tk.Event) -> None:
        if self._dnd_dragging and (time.perf_counter() - self._dnd_last_event_ts) > 0.12:
            self._set_dnd_dragging(False)

    def _on_force_end_drag(self, _e: tk.Event) -> None:
        if self._dnd_dragging:
            self._set_dnd_dragging(False)

    def _on_dnd_drop(self, event: tk.Event) -> str:
        self._set_dnd_dragging(False)
        self._handle_dropped_paths(_parse_dnd_paths(getattr(event, "data", ""), self.root))
        return "copy"

    def _set_dnd_dragging(self, active: bool) -> None:
        if active == self._dnd_dragging:
            if active and self._dnd_watchdog_job is None and not self._closing and self.root.winfo_exists():
                self._dnd_watchdog_job = self.root.after(140, self._dnd_watchdog)
            return
        self._dnd_dragging = active

        if active:
            if self.doc_path is None:
                self._paint_welcome_dropzone()
                self._start_welcome_pulse()
            else:
                self.topbar_border.configure(bg=Theme.TEAL)
                self.btn_open_doc.set_style(
                    bg=Theme.ACCENT_BTN_HOVER, border=Theme.TEAL, hover_border=Theme.TEAL,
                )
                self._pre_drag_status = (
                    self.status_label.cget("text"),
                    self.status_label.cget("fg"),
                )
                self.status_label.configure(
                    text="Release to load dropped .md / .txt file or project folder...",
                    fg=Theme.TEAL,
                )
            if self._dnd_watchdog_job is None and not self._closing and self.root.winfo_exists():
                self._dnd_watchdog_job = self.root.after(140, self._dnd_watchdog)
        else:
            for attr in ("_dnd_watchdog_job", "_leave_dnd_job"):
                job = getattr(self, attr)
                if job is not None:
                    try:
                        self.root.after_cancel(job)
                    except Exception:
                        pass
                    setattr(self, attr, None)
            self._dnd_saw_btn_down = False
            self.topbar_border.configure(bg=Theme.BORDER)
            self.btn_open_doc.set_style(
                bg=Theme.ACCENT_BTN, border=Theme.ACCENT, hover_border=Theme.BORDER_BRIGHT,
            )
            if self._pre_drag_status is not None:
                prev_txt, prev_fg = self._pre_drag_status
                self._pre_drag_status = None
                self.status_label.configure(text=prev_txt, fg=prev_fg)
            if self.doc_path is None:
                self._paint_welcome_dropzone()

    def _handle_dropped_paths(self, paths: List[Path]) -> None:
        if not paths:
            return
        spec = next((p for p in paths if p.is_file() and p.suffix.lower() in TEXT_DOC_EXTS), None)
        folder = next((p for p in paths if p.is_dir()), None)
        if folder is not None:
            self.project_root = folder
            self.has_explicit_root = True
            self.forced_subroot = None
            self._remember_recent(folder)
            self._refresh_root_button()
            self._update_clear_button()
            if spec is None:
                self._set_status(f"Project root set to {folder}", Theme.ACCENT)
                if self.raw_blocks:
                    self._recompute_plans(preserve_selection=True)
                return
        if spec is not None:
            self.load_markdown_file(spec)
        else:
            self._set_status(
                f"Unsupported drop '{paths[0].name}' — drop a .md, .markdown, .txt file, or folder.",
                Theme.ERR_FG,
                show_if_empty=True,
            )

    # ------------------------------------------------------------------
    # Shortcuts / Clipboard / Custom Dark File Explorer
    # ------------------------------------------------------------------

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-o>", lambda _e: self.browse_markdown_file())
        self.root.bind("<Command-o>", lambda _e: self.browse_markdown_file())
        self.root.bind("<F7>", lambda _e: self.jump_hunk(1))
        self.root.bind("<Shift-F7>", lambda _e: self.jump_hunk(-1))
        self.root.bind("<Escape>", lambda _e: self._set_dnd_dragging(False))

    def _show_ctx_menu(self, event: tk.Event, widget: tk.Text) -> None:
        self._ctx_widget = widget
        try:
            self._ctx_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self._ctx_menu.grab_release()

    def _copy_active_selection(self) -> None:
        try:
            sel = getattr(self, "_ctx_widget", self.right_text).get(tk.SEL_FIRST, tk.SEL_LAST)
            self.root.clipboard_clear()
            self.root.clipboard_append(sel)
            self._set_status("Copied selection to clipboard.", Theme.TEXT_SEC)
        except tk.TclError:
            pass

    def _copy_full_proposed(self) -> None:
        p = self._current_plan()
        if p is not None:
            self.root.clipboard_clear()
            self.root.clipboard_append(p.block.code)
            self._set_status(f"Copied full proposed code for {p.rel_target}.", Theme.TEXT_SEC)

    def _remember_recent(self, path: Path) -> None:
        d = path if path.is_dir() else path.parent
        if d in self.recent_paths:
            self.recent_paths.remove(d)
        self.recent_paths.insert(0, d)
        self.recent_paths = self.recent_paths[:8]
        self.settings.set_paths("paths", "recent_paths", self.recent_paths, save=False)
        if not path.is_dir() and d.is_dir():
            self.last_doc_dir = d
            self.settings.set_str("paths", "last_doc_dir", str(d), save=False)
        self.settings.save()

    def browse_markdown_file(self) -> None:
        if self.doc_path and self.doc_path.parent.is_dir():
            init_dir = self.doc_path.parent
        elif self.last_doc_dir and self.last_doc_dir.is_dir():
            init_dir = self.last_doc_dir
        else:
            init_dir = Path.cwd()
        dlg = DarkFileExplorer(
            self.root, self.ui_font, self.mono_font, mode="file",
            initial_dir=init_dir, project_root=self.project_root,
            recent_paths=self.recent_paths, settings=self.settings,
        )
        if dlg.result is not None and dlg.result.is_file():
            self._remember_recent(dlg.result)
            self.load_markdown_file(dlg.result)

    def browse_project_root(self) -> None:
        dlg = DarkFileExplorer(
            self.root, self.ui_font, self.mono_font, mode="dir",
            initial_dir=self.project_root, project_root=self.project_root,
            recent_paths=self.recent_paths, settings=self.settings,
        )
        if dlg.result is not None and dlg.result.is_dir():
            self.project_root = dlg.result
            self.has_explicit_root = True
            self.forced_subroot = None
            self._remember_recent(dlg.result)
            self._refresh_root_button()
            self._update_clear_button()
            if self.raw_blocks:
                self._recompute_plans(preserve_selection=False)
            self._set_status(f"Project root: {self.project_root}", Theme.ACCENT)

    def load_markdown_file(self, doc_path: Path) -> None:
        self._set_dnd_dragging(False)
        try:
            blocks = parse_markdown_raw(doc_path)
        except Exception as exc:
            self._set_status(f"Could not parse {doc_path.name}: {exc}", Theme.ERR_FG, show_if_empty=True)
            return
        if not blocks:
            self._set_status(f"No file code blocks detected in {doc_path.name}.", Theme.WARN_FG, show_if_empty=True)
            return

        self.doc_path = doc_path
        self.raw_blocks = blocks
        self.forced_subroot = None
        self._remember_recent(doc_path)
        if not self.has_explicit_root and _looks_like_project_dir_path(doc_path.parent):
            self.project_root = doc_path.parent
        self._refresh_root_button()

        if self.welcome_frame.winfo_ismapped():
            self.welcome_frame.pack_forget()
            self.workspace_frame.pack(fill="both", expand=True)

        self._show_bottom_bar(with_actions=True)
        self._recompute_plans(preserve_selection=False)
        self._update_clear_button()
        self.root.title(f"PatchDeck — {doc_path.name}")
        self._set_status(f"Parsed {len(self.plans)} file(s) from {doc_path.name}", Theme.ACCENT)

    def _refresh_root_button(self, ecos: Optional[List[str]] = None) -> None:
        if not self.root.winfo_exists():
            return
        if ecos is None:
            ecos, _, _, _ = summarize_project_dir(self.project_root, max_files=800)
        eco_tag = f" [{', '.join(ecos[:2])}]" if ecos else ""
        name = self.project_root.name or str(self.project_root)
        if len(name) > 22:
            name = name[:19] + "..."
        self.btn_project_root.set_text(f"📁 {name}{eco_tag}")

    def _recompute_plans(self, preserve_selection: bool = False) -> None:
        if not self.raw_blocks:
            return
        prev_rel = self.plans[self.selected_idx].rel_target if (preserve_selection and self.selected_idx is not None and 0 <= self.selected_idx < len(self.plans)) else None
        deduped, dups = dedupe_blocks(self.raw_blocks, keep=self.keep_duplicates)
        plans, dom_pfx, collisions, subroots = resolve_changes(
            deduped, self.project_root, use_smart_mapping=self.use_smart,
            keep_duplicates=self.keep_duplicates, forced_subroot=self.forced_subroot,
            include_unchanged=self.include_unchanged,
        )
        self._apply_plan_results(plans, dom_pfx, dups, collisions, subroots, prev_rel=prev_rel)

    def _apply_plan_results(
        self,
        plans: List[PlannedChange],
        dom_pfx: str,
        dups: List[Tuple[str, List[int]]],
        collisions: List[Tuple[str, List[str]]],
        subroots: List[Tuple[str, int, int]],
        prev_rel: Optional[str] = None,
    ) -> None:
        self.plans, self.dominant_prefix, self.duplicates, self.collisions, self.subroot_options = plans, dom_pfx, dups, collisions, subroots
        self._diff_cache.clear()

        if self.use_smart and (subroots or self.forced_subroot):
            self.btn_subtree.set_text(f"Subtree: {self.forced_subroot}/" if self.forced_subroot else "Choose Subtree")
            self.btn_subtree.pack(side="left", padx=(0, 8))
        else:
            self.btn_subtree.pack_forget()

        if dups or collisions:
            self.btn_dups.set_text(f"Duplicates: Keep {self.keep_duplicates.title()}")
            self.btn_dups.pack(side="right", padx=(6, 4), pady=9, after=self.btn_approve_all)
        else:
            self.btn_dups.pack_forget()

        n_amb = sum(1 for p in plans if p.ambiguous_matches)
        if n_amb:
            trees = ", ".join(f"{sr}/" for sr, _, _ in subroots[:3])
            self.global_banner_lbl.configure(text=f"⚠  {n_amb} file(s) match multiple project subtrees ({trees}) — choose target subtree.")
            self.global_banner_btn.pack(side="right", padx=(8, 0))
            self.global_banner.pack(fill="x", before=self.paned)
        elif dups or collisions:
            self.global_banner_lbl.configure(text=f"⚠  {len(dups) + len(collisions)} duplicate/collision path(s) resolved using Keep {self.keep_duplicates.title()}.")
            self.global_banner_btn.pack_forget()
            self.global_banner.pack(fill="x", before=self.paned)
        else:
            self.global_banner.pack_forget()

        if self.doc_path:
            pfx_txt = f" • {self.dominant_prefix}/" if (self.use_smart and self.dominant_prefix) else ""
            self.doc_info_lbl.configure(text=f"📄 {self.doc_path.name}  •  {'Smart' if self.use_smart else 'Strict'}{pfx_txt}")

        new_sel = next((i for i, p in enumerate(plans) if p.rel_target == prev_rel), None) if prev_rel is not None else None
        if new_sel is None and plans:
            new_sel = next((i for i, p in enumerate(plans) if p.action != "UNCHANGED"), 0)
        self.selected_idx = new_sel

        self._rebuild_sidebar()
        self._update_approve_all_button()
        self._render_selected_diff()

    def _current_plan(self) -> Optional[PlannedChange]:
        return self.plans[self.selected_idx] if (self.selected_idx is not None and 0 <= self.selected_idx < len(self.plans)) else None

    # ------------------------------------------------------------------
    # Sidebar (Aligned Checkbox + Material Extension Icons + Indented Dir)
    # ------------------------------------------------------------------

    def _on_sidebar_search_changed(self, *_args) -> None:
        if not self.raw_blocks:
            return
        if self._search_job is not None:
            self.root.after_cancel(self._search_job)
        self._search_job = self.root.after(100, self._rebuild_sidebar)

    def set_filter(self, mode: str) -> None:
        if self.filter_mode == mode:
            return
        self.filter_mode = mode
        for k, b in self._filter_btns.items():
            act = (k == mode)
            b.set_style(bg=(Theme.ACCENT_DARK if act else Theme.BG_CARD), fg=(Theme.ACCENT_HOVER if act else Theme.TEXT_SEC), border=(Theme.ACCENT if act else Theme.BORDER))
        self._rebuild_sidebar()

    def _plan_matches_filter(self, p: PlannedChange) -> bool:
        q = self.search_var.get().strip().lower()
        if q and q not in p.rel_target.lower() and q not in p.block.raw_path.lower():
            return False
        if self.filter_mode == "changed":
            return p.action in {"REPLACE", "CREATE"}
        if self.filter_mode == "new":
            return p.action == "CREATE"
        if self.filter_mode == "warn":
            return bool(p.syntax_warning or p.block.truncated or p.ambiguous_matches)
        return True

    def _update_sidebar_counts(self) -> None:
        n_mod = sum(1 for p in self.plans if p.action == "REPLACE")
        n_new = sum(1 for p in self.plans if p.action == "CREATE")
        n_app = sum(1 for p in self.plans if p.applied)
        parts = ([f"{n_mod} M"] if n_mod else []) + ([f"{n_new} A"] if n_new else []) + ([f"{n_app} ✓"] if n_app else [])
        self.sb_counts_lbl.configure(text="  ".join(parts) or f"{len(self.plans)} total")

    def _badge_for_plan(self, p: PlannedChange) -> Tuple[str, str]:
        if p.applied:
            return ("✓", Theme.BADGE_APPLIED)
        if p.action == "CREATE":
            return ("A", Theme.BADGE_NEW)
        if p.action == "REPLACE":
            return ("M", Theme.BADGE_MOD)
        return ("=", Theme.BADGE_SAME)

    def _rebuild_sidebar(self) -> None:
        for child in self.sb_scroll.inner.winfo_children():
            child.destroy()
        self._row_refs.clear()
        self._update_sidebar_counts()

        visible = [(i, p) for i, p in enumerate(self.plans) if self._plan_matches_filter(p)]
        if not visible:
            tk.Label(self.sb_scroll.inner, text="No files match filter.", bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 9), pady=28).pack()
            self.sb_scroll.scroll_to_top()
            return

        sz = self._sb_icon_sz
        dir_indent = (sz + 6) * 2

        for i, p in visible:
            row = tk.Frame(self.sb_scroll.inner, bg=Theme.BG_SIDEBAR, cursor="hand2", padx=8, pady=6)
            row.pack(fill="x", pady=(0, 1))

            bar = tk.Frame(row, bg=Theme.BG_SIDEBAR, width=3)
            bar.pack(side="left", fill="y", padx=(0, 6))

            mid = tk.Frame(row, bg=Theme.BG_SIDEBAR, cursor="hand2")
            mid.pack(side="left", fill="x", expand=True)

            norm = p.rel_target
            dir_part, base_name = (norm.rsplit("/", 1)[0] + "/", norm.rsplit("/", 1)[1]) if "/" in norm else ("", norm)

            # Single aligned filename line: [checkbox] [Material icon] filename [!]    +add -del M
            top_line = tk.Frame(mid, bg=Theme.BG_SIDEBAR, cursor="hand2")
            top_line.pack(fill="x")

            right = tk.Frame(top_line, bg=Theme.BG_SIDEBAR, cursor="hand2")
            right.pack(side="right", padx=(6, 2))
            badge_lbl = tk.Label(right, text="M", bg=Theme.BG_SIDEBAR, fg=Theme.BADGE_MOD, font=(self.mono_font, 9, "bold"), width=2, cursor="hand2")
            badge_lbl.pack(side="right")
            stats_f = tk.Frame(right, bg=Theme.BG_SIDEBAR, cursor="hand2")
            stats_f.pack(side="left", padx=(0, 5))
            del_lbl = tk.Label(stats_f, text="", bg=Theme.BG_SIDEBAR, fg=Theme.DIFF_DEL_FG, font=(self.mono_font, 8), cursor="hand2")
            del_lbl.pack(side="right")
            add_lbl = tk.Label(stats_f, text="", bg=Theme.BG_SIDEBAR, fg=Theme.DIFF_ADD_FG, font=(self.mono_font, 8), cursor="hand2")
            add_lbl.pack(side="right", padx=(0, 3))

            chk_cv = tk.Canvas(top_line, width=sz, height=sz, bg=Theme.BG_SIDEBAR, highlightthickness=0, bd=0, cursor="hand2")
            chk_cv.pack(side="left", padx=(0, 6))
            chk_cv.bind("<Button-1>", lambda _e, idx=i: self._toggle_plan_included(idx))

            icon_cv = tk.Canvas(top_line, width=sz, height=sz, bg=Theme.BG_SIDEBAR, highlightthickness=0, bd=0, cursor="hand2")
            icon_cv.pack(side="left", padx=(0, 6))
            _draw_material_file_icon(icon_cv, sz, p.rel_target, Theme.BG_SIDEBAR)

            name_lbl = tk.Label(top_line, text=base_name, bg=Theme.BG_SIDEBAR, fg=Theme.TEXT, font=(self.ui_font, 9), anchor="w", cursor="hand2")
            name_lbl.pack(side="left")
            warn_lbl = tk.Label(top_line, text="", bg=Theme.BG_SIDEBAR, fg=Theme.WARN_FG, font=(self.ui_font, 9, "bold"), cursor="hand2")
            warn_lbl.pack(side="left", padx=(4, 0))

            dir_lbl: Optional[tk.Label] = None
            if dir_part:
                dir_lbl = tk.Label(mid, text=dir_part, bg=Theme.BG_SIDEBAR, fg=Theme.TEXT_MUTED, font=(self.ui_font, 7), anchor="w", cursor="hand2")
                dir_lbl.pack(fill="x", padx=(dir_indent, 4), pady=(1, 0))

            bg_widgets = [row, bar, mid, top_line, chk_cv, icon_cv, right, stats_f, add_lbl, del_lbl, badge_lbl, name_lbl, warn_lbl]
            if dir_lbl is not None:
                bg_widgets.append(dir_lbl)

            self._row_refs[i] = {
                "row": row, "bar": bar, "chk": chk_cv, "icon": icon_cv,
                "name": name_lbl, "warn": warn_lbl, "add": add_lbl, "del": del_lbl,
                "badge": badge_lbl, "bg_widgets": bg_widgets,
            }
            self._update_sidebar_row(i)

            for w in bg_widgets:
                if w is not chk_cv:
                    w.bind("<Button-1>", lambda _e, idx=i: self._select_file(idx))
                w.bind("<Enter>", lambda _e, idx=i: self._hover_sidebar_row(idx, True))
                w.bind("<Leave>", lambda _e, idx=i: self._hover_sidebar_row(idx, False))

        self.sb_scroll._sync_region()

    def _update_sidebar_row(self, idx: int, hovered: bool = False) -> None:
        ref = self._row_refs.get(idx)
        if ref is None or idx >= len(self.plans):
            return
        p = self.plans[idx]
        is_sel = (idx == self.selected_idx)
        bg = Theme.BG_SELECTED if is_sel else (Theme.BG_HOVER if hovered else Theme.BG_SIDEBAR)
        for w in ref["bg_widgets"]:
            w.configure(bg=bg)
        ref["bar"].configure(bg=(Theme.ACCENT if is_sel else bg))
        _draw_sidebar_checkbox(ref["chk"], self._sb_icon_sz, p.included, hovered=(hovered or is_sel))
        ref["icon"].itemconfigure("cutout", fill=bg)
        ref["name"].configure(
            fg=(Theme.TEXT if (p.included or p.applied or is_sel) else Theme.TEXT_MUTED),
            font=(self.ui_font, 9, "bold" if is_sel else "normal"),
        )
        if p.syntax_warning or p.block.truncated or p.ambiguous_matches:
            ref["warn"].configure(text="!", fg=(Theme.ERR_FG if p.block.truncated else Theme.WARN_FG))
        else:
            ref["warn"].configure(text="")
        ref["add"].configure(text=(f"+{p.added_lines}" if p.added_lines else ""))
        ref["del"].configure(text=(f"-{p.removed_lines}" if p.removed_lines else ""))
        btxt, bfg = self._badge_for_plan(p)
        ref["badge"].configure(text=btxt, fg=bfg)

    def _hover_sidebar_row(self, idx: int, entering: bool) -> None:
        if idx != self.selected_idx:
            self._update_sidebar_row(idx, hovered=entering)

    def _select_file(self, idx: int) -> None:
        if idx == self.selected_idx:
            return
        old_idx = self.selected_idx
        self.selected_idx = idx
        if old_idx is not None:
            self._update_sidebar_row(old_idx)
        self._update_sidebar_row(idx)
        self._render_selected_diff()

    def _toggle_plan_included(self, idx: int) -> None:
        p = self.plans[idx]
        p.included = not p.included
        self._update_sidebar_row(idx)
        self._update_approve_all_button()
        if idx == self.selected_idx:
            self._update_file_header_buttons(p)

    def select_all_changed(self) -> None:
        for i, p in enumerate(self.plans):
            if p.action != "UNCHANGED" and not p.included:
                p.included = True
                self._update_sidebar_row(i)
        self._update_approve_all_button()
        cur = self._current_plan()
        if cur:
            self._update_file_header_buttons(cur)

    def select_all(self) -> None:
        for i, p in enumerate(self.plans):
            if not p.included:
                p.included = True
                self._update_sidebar_row(i)
        self._update_approve_all_button()
        cur = self._current_plan()
        if cur:
            self._update_file_header_buttons(cur)

    def select_none(self) -> None:
        for i, p in enumerate(self.plans):
            if p.included:
                p.included = False
                self._update_sidebar_row(i)
        self._update_approve_all_button()
        cur = self._current_plan()
        if cur:
            self._update_file_header_buttons(cur)

    def _update_approve_all_button(self) -> None:
        n_checked = sum(1 for p in self.plans if p.included)
        n_pending = sum(1 for p in self.plans if not p.applied and p.action != "UNCHANGED")
        if n_checked > 0:
            lbl = f"✓ Approve All ({n_checked})" if (n_checked == n_pending and n_pending > 0) else f"✓ Approve Selected ({n_checked})"
            self.btn_approve_all.set_style(text=lbl, bg=Theme.GREEN_BTN, hover_bg=Theme.GREEN_BTN_HOVER, fg="#ffffff", border="#22c55e", disabled=False)
        elif n_pending > 0:
            self.btn_approve_all.set_style(text=f"✓ Approve All ({n_pending})", bg=Theme.GREEN_BTN, hover_bg=Theme.GREEN_BTN_HOVER, fg="#ffffff", border="#22c55e", disabled=False)
        else:
            lbl = "✓ All Up to Date" if self.plans else "✓ Approve All (0)"
            self.btn_approve_all.set_style(text=lbl, bg=Theme.BG_ELEVATED, hover_bg=Theme.BG_ELEVATED, fg=Theme.TEXT_MUTED, border=Theme.BORDER, disabled=True)

    # ------------------------------------------------------------------
    # Fast Cached Diff Rendering (Side-by-Side & Unified + Grouped Tags)
    # ------------------------------------------------------------------

    def toggle_diff_mode(self) -> None:
        self.diff_mode = "unified" if self.diff_mode == "side" else "side"
        self._apply_diff_mode_layout()
        self.settings.set_str("diff", "mode", self.diff_mode)
        self._render_selected_diff()

    def toggle_context_fold(self) -> None:
        self.context_only = not self.context_only
        self._sync_fold_button()
        self.settings.set_bool("diff", "context_only", self.context_only)
        self._render_selected_diff()

    def _update_file_header_buttons(self, p: PlannedChange) -> None:
        if p.applied:
            self.btn_approve_one.set_style(text="✓ Applied", bg=Theme.BG_ELEVATED, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.BADGE_APPLIED, border=Theme.BADGE_APPLIED, disabled=False)
        elif p.action == "UNCHANGED":
            self.btn_approve_one.set_style(text="Rewrite Anyway", bg=Theme.BG_ELEVATED, hover_bg=Theme.BG_BTN_HOVER, fg=Theme.TEXT_SEC, border=Theme.BORDER, disabled=False)
        else:
            self.btn_approve_one.set_style(text="✓ Approve & Write", bg=Theme.GREEN_BTN, hover_bg=Theme.GREEN_BTN_HOVER, fg="#ffffff", border="#22c55e", disabled=False)
        self.btn_skip_one.set_text("Skip" if p.included else "Include")

    def _build_cached_diff_payload(self, p: PlannedChange) -> Dict:
        old_text = p.old_text if (p.old_text is not None or not p.target_path.is_file()) else _read_disk_text(p.target_path)[0]
        if p.old_text is None and old_text is not None:
            p.old_text = old_text
        key = (p.rel_target, self.diff_mode, self.context_only, id(p.block.code), hash(p.block.code), hash(old_text) if old_text is not None else None)
        cached = self._diff_cache.get(key)
        if cached is not None:
            return cached

        old_lines = old_text.splitlines() if old_text is not None else []
        new_lines = p.block.code.splitlines()
        syn_family = _syntax_family_for_path(p.rel_target)

        if self.diff_mode == "side":
            rows, hunks = _build_side_by_side_rows(old_lines, new_lines, context_only=self.context_only)
            sf = syn_family if len(rows) <= 2200 else None
            lgw = max(3, len(str(max((r.old_no or 0 for r in rows), default=1))))
            rgw = max(3, len(str(max((r.new_no or 0 for r in rows), default=1))))

            l_gut, r_gut, l_txt, r_txt = [], [], [], []
            lg_t: Dict[str, List[str]] = {}
            rg_t: Dict[str, List[str]] = {}
            lt_t: Dict[str, List[str]] = {}
            rt_t: Dict[str, List[str]] = {}
            pad_l, pad_r = " " * (lgw + 2), " " * (rgw + 2)

            for idx, r in enumerate(rows, start=1):
                if r.kind == "fold":
                    l_gut.append(pad_l)
                    r_gut.append(pad_r)
                    l_txt.append(r.old_txt)
                    r_txt.append(r.new_txt)
                    _append_line_tag_run(lg_t, "g_fold", idx)
                    _append_line_tag_run(rg_t, "g_fold", idx)
                    _append_line_tag_run(lt_t, "diff_fold", idx)
                    _append_line_tag_run(rt_t, "diff_fold", idx)
                    continue
                if r.kind == "equal":
                    l_gut.append(f"{r.old_no:>{lgw}d}  ")
                    r_gut.append(f"{r.new_no:>{rgw}d}  ")
                    l_txt.append(r.old_txt)
                    r_txt.append(r.new_txt)
                    _append_line_tag_run(lg_t, "g_norm", idx)
                    _append_line_tag_run(rg_t, "g_norm", idx)
                    if sf:
                        for tag, s, e in _compute_syntax_spans(r.old_txt, sf):
                            lt_t.setdefault(tag, []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                            rt_t.setdefault(tag, []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                    continue
                if r.old_no is not None:
                    l_gut.append(f"{r.old_no:>{lgw}d} -")
                    l_txt.append(r.old_txt)
                    _append_line_tag_run(lg_t, "g_del", idx)
                    _append_line_tag_run(lt_t, "diff_del", idx)
                    for s, e in r.old_spans:
                        lt_t.setdefault("diff_word_del", []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                    if sf:
                        for tag, s, e in _compute_syntax_spans(r.old_txt, sf):
                            lt_t.setdefault(tag, []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                else:
                    l_gut.append(pad_l)
                    l_txt.append("")
                    _append_line_tag_run(lg_t, "g_phantom", idx)
                    _append_line_tag_run(lt_t, "diff_phantom", idx)
                if r.new_no is not None:
                    r_gut.append(f"{r.new_no:>{rgw}d} +")
                    r_txt.append(r.new_txt)
                    _append_line_tag_run(rg_t, "g_add", idx)
                    _append_line_tag_run(rt_t, "diff_add", idx)
                    for s, e in r.new_spans:
                        rt_t.setdefault("diff_word_add", []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                    if sf:
                        for tag, s, e in _compute_syntax_spans(r.new_txt, sf):
                            rt_t.setdefault(tag, []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                else:
                    r_gut.append(pad_r)
                    r_txt.append("")
                    _append_line_tag_run(rg_t, "g_phantom", idx)
                    _append_line_tag_run(rt_t, "diff_phantom", idx)

            payload = {
                "rows": rows, "hunks": hunks,
                "old_exists": old_text is not None, "old_len": len(old_lines), "new_len": len(new_lines),
                "lgw": lgw + 3, "rgw": rgw + 3,
                "l_gut": "\n".join(l_gut) + "\n", "r_gut": "\n".join(r_gut) + "\n",
                "l_txt": "\n".join(l_txt) + "\n", "r_txt": "\n".join(r_txt) + "\n",
                "lg_t": lg_t, "rg_t": rg_t, "lt_t": lt_t, "rt_t": rt_t,
            }
        else:
            rows, hunks = _build_unified_rows(old_lines, new_lines, context_only=self.context_only)
            sf = syn_family if len(rows) <= 2200 else None
            ow = max(3, len(str(max((r.old_no or 0 for r in rows), default=1))))
            nw = max(3, len(str(max((r.new_no or 0 for r in rows), default=1))))
            g_lines, t_lines = [], []
            g_t: Dict[str, List[str]] = {}
            t_t: Dict[str, List[str]] = {}
            for idx, r in enumerate(rows, start=1):
                if r.kind == "fold":
                    g_lines.append(" " * (ow + nw + 3))
                    t_lines.append(r.new_txt)
                    _append_line_tag_run(g_t, "g_fold", idx)
                    _append_line_tag_run(t_t, "diff_fold", idx)
                elif r.kind == "delete":
                    g_lines.append(f"{r.old_no:>{ow}d} {' ':>{nw}} -")
                    t_lines.append(r.old_txt)
                    _append_line_tag_run(g_t, "g_del", idx)
                    _append_line_tag_run(t_t, "diff_del", idx)
                    for s, e in r.old_spans:
                        t_t.setdefault("diff_word_del", []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                    if sf:
                        for tag, s, e in _compute_syntax_spans(r.old_txt, sf):
                            t_t.setdefault(tag, []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                elif r.kind == "insert":
                    g_lines.append(f"{' ':>{ow}} {r.new_no:>{nw}d} +")
                    t_lines.append(r.new_txt)
                    _append_line_tag_run(g_t, "g_add", idx)
                    _append_line_tag_run(t_t, "diff_add", idx)
                    for s, e in r.new_spans:
                        t_t.setdefault("diff_word_add", []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                    if sf:
                        for tag, s, e in _compute_syntax_spans(r.new_txt, sf):
                            t_t.setdefault(tag, []).extend((f"{idx}.{s}", f"{idx}.{e}"))
                else:
                    g_lines.append(f"{r.old_no:>{ow}d} {r.new_no:>{nw}d}  ")
                    t_lines.append(r.new_txt)
                    _append_line_tag_run(g_t, "g_norm", idx)
                    if sf:
                        for tag, s, e in _compute_syntax_spans(r.new_txt, sf):
                            t_t.setdefault(tag, []).extend((f"{idx}.{s}", f"{idx}.{e}"))
            payload = {
                "rows": rows, "hunks": hunks,
                "old_exists": old_text is not None, "old_len": len(old_lines), "new_len": len(new_lines),
                "rgw": ow + nw + 4, "r_gut": "\n".join(g_lines) + "\n", "r_txt": "\n".join(t_lines) + "\n",
                "rg_t": g_t, "rt_t": t_t,
            }

        self._diff_cache[key] = payload
        return payload

    def _render_selected_diff(self) -> None:
        p = self._current_plan()
        if p is None:
            self.fh_path.configure(text="No file selected")
            self.fh_badge.configure(text="—", fg=Theme.TEXT_MUTED)
            self.fh_stats_add.configure(text="")
            self.fh_stats_del.configure(text="")
            self.fh_meta.configure(text="")
            if self._warn_banner_visible:
                self.file_warn_banner.pack_forget()
                self._warn_banner_visible = False
            for w in (self.left_gutter, self.left_text, self.right_gutter, self.right_text):
                _apply_grouped_tags(w, "", {})
            self.current_rows, self.current_hunks, self.current_hunk_pos = [], [], -1
            self.hunk_lbl.configure(text="")
            self._draw_ruler()
            return

        btxt, bfg = self._badge_for_plan(p)
        self.fh_badge.configure(text=btxt, fg=bfg)
        self.fh_path.configure(text=p.rel_target)
        self.fh_stats_add.configure(text=(f"+{p.added_lines}" if p.added_lines else ""))
        self.fh_stats_del.configure(text=(f"-{p.removed_lines}" if p.removed_lines else ""))
        self.fh_meta.configure(text=f"Line {p.block.line_no} ({p.block.raw_path})  •  {p.reason}")
        self._update_file_header_buttons(p)

        warns: List[str] = []
        is_err = False
        if p.block.truncated:
            warns.append("Unclosed fence at EOF — markdown may be truncated.")
            is_err = True
        if p.ambiguous_matches:
            warns.append(p.reason)
        if p.syntax_warning:
            warns.append(f"Syntax: {p.syntax_warning}")
        if p.block.status_hint == "NEW" and p.action in {"REPLACE", "UNCHANGED"} and not p.applied:
            warns.append("Markdown marked NEW, but file already exists on disk.")
        elif p.block.status_hint == "UPDATED" and p.action == "CREATE":
            warns.append("Markdown marked UPDATED, but file was not found on disk.")
        if warns:
            bg, fg = (Theme.ERR_BG, Theme.ERR_FG) if is_err else (Theme.WARN_BG, Theme.WARN_FG)
            self.file_warn_banner.configure(bg=bg)
            self.file_warn_lbl.configure(text="⚠  " + "   |   ".join(warns), bg=bg, fg=fg)
            if not self._warn_banner_visible:
                self.file_warn_banner.pack(fill="x")
                self._warn_banner_visible = True
        elif self._warn_banner_visible:
            self.file_warn_banner.pack_forget()
            self._warn_banner_visible = False

        payload = self._build_cached_diff_payload(p)
        self.current_rows = payload["rows"]
        self.current_hunks = payload["hunks"]
        self.current_hunk_pos = 0 if self.current_hunks else -1
        self.hunk_lbl.configure(text=(f"{len(self.current_hunks)} hunk(s)  " if self.current_hunks else "No diffs  "))

        if not payload["old_exists"]:
            self.left_pane_hdr.configure(text="  BEFORE  —  (New File — does not exist on disk)")
        else:
            self.left_pane_hdr.configure(text=f"  BEFORE  —  On Disk ({payload['old_len']} lines)")
        self.right_pane_hdr.configure(text=f"  AFTER  —  Proposed from Markdown ({payload['new_len']} lines)")

        self._syncing_scroll = True
        try:
            if self.diff_mode == "side":
                self.left_gutter.configure(width=payload["lgw"])
                self.right_gutter.configure(width=payload["rgw"])
                _apply_grouped_tags(self.left_gutter, payload["l_gut"], payload["lg_t"])
                _apply_grouped_tags(self.left_text, payload["l_txt"], payload["lt_t"])
                _apply_grouped_tags(self.right_gutter, payload["r_gut"], payload["rg_t"])
                _apply_grouped_tags(self.right_text, payload["r_txt"], payload["rt_t"])
            else:
                self.right_gutter.configure(width=payload["rgw"])
                _apply_grouped_tags(self.right_gutter, payload["r_gut"], payload["rg_t"])
                _apply_grouped_tags(self.right_text, payload["r_txt"], payload["rt_t"])

            for w in self._all_y_widgets():
                w.yview_moveto(0.0)
            self.left_text.xview_moveto(0.0)
            self.right_text.xview_moveto(0.0)
            f, l = self.right_text.yview()
            self._vscroll.set(str(f), str(l))
            self._hscroll.set("0", "1")
        finally:
            self._syncing_scroll = False

        self._draw_ruler()

    def jump_hunk(self, delta: int) -> None:
        if not self.current_hunks:
            return
        self.current_hunk_pos = (self.current_hunk_pos + delta) % len(self.current_hunks)
        target_row = self.current_hunks[self.current_hunk_pos]
        self._on_vscroll_cmd("moveto", max(0.0, (target_row - 3) / max(1, len(self.current_rows))))
        self.hunk_lbl.configure(text=f"Hunk {self.current_hunk_pos + 1}/{len(self.current_hunks)}  ")

    # ------------------------------------------------------------------
    # Actions (Edit, Approve One, Approve All, Smart/Backup/Subtree, Restore)
    # ------------------------------------------------------------------

    def edit_current_after(self) -> None:
        p = self._current_plan()
        if p is None or self.selected_idx is None:
            return
        dlg = EditCodeDialog(self.root, p.rel_target, p.block.code, self.ui_font, self.mono_font)
        if dlg.result is None or dlg.result == p.block.code:
            return
        p.block.code = dlg.result
        p.applied = False
        p.manually_edited = True
        p.syntax_warning = validate_block_syntax(p.block.code, p.rel_target, p.block.language)
        if p.target_path.is_file():
            old_text, strict_ok = _read_disk_text(p.target_path)
            p.old_text, p.old_strict_ok = old_text, strict_ok
            if strict_ok and old_text == p.block.code.replace("\r\n", "\n").replace("\r", "\n"):
                p.action, p.included, p.added_lines, p.removed_lines, p.reason = "UNCHANGED", False, 0, 0, "Identical to disk [edited]"
            else:
                p.action, p.included, p.reason = "REPLACE", True, "Edited manually"
                p.added_lines, p.removed_lines = _compute_line_stats(old_text, p.block.code)
        else:
            p.action, p.included, p.added_lines, p.removed_lines, p.reason = "CREATE", True, len(p.block.code.splitlines()), 0, "Edited manually"
        self._diff_cache.clear()
        self._update_sidebar_row(self.selected_idx)
        self._update_sidebar_counts()
        self._update_approve_all_button()
        self._render_selected_diff()
        self._set_status(f"Updated proposed code for {p.rel_target} (not yet written).", Theme.ACCENT)

    def toggle_current_included(self) -> None:
        if self.selected_idx is not None:
            self._toggle_plan_included(self.selected_idx)

    def _confirm_warnings_if_needed(self, target_plans: List[PlannedChange]) -> bool:
        notes: List[str] = []
        n_amb = sum(1 for p in target_plans if p.ambiguous_matches)
        n_trunc = sum(1 for p in target_plans if p.block.truncated)
        n_syn = sum(1 for p in target_plans if p.syntax_warning)
        if n_amb:
            notes.append(f"• {n_amb} file(s) have ambiguous multi-tree matches.")
        if n_trunc:
            notes.append(f"• {n_trunc} file(s) had an unclosed fence at EOF (possible truncation).")
        if n_syn:
            notes.append(f"• {n_syn} file(s) have syntax/balance warnings.")
        if not self.create_backup:
            notes.append("• Automatic backup is OFF — overwritten files cannot be undone.")
        if not notes:
            return True
        return DarkConfirmDialog(
            self.root, "Confirm Write with Warnings",
            "Please review before writing:\n\n" + "\n".join(notes),
            self.ui_font, confirm_text="Write Anyway",
            accent_bg=Theme.WARN_BORDER, accent_hover="#d97706",
        ).result

    def approve_current_file(self) -> None:
        p = self._current_plan()
        if p is None or self.selected_idx is None:
            return
        cur_idx = self.selected_idx
        if not self._confirm_warnings_if_needed([p]):
            return
        src_name = self.doc_path.name if self.doc_path else ""
        replaced, created, bdir, errors, _applied = apply_selected_plans([p], self.project_root, create_backup=self.create_backup, source_doc=src_name)
        if errors:
            self._set_status(f"Error writing {p.rel_target}: {errors[0]}", Theme.ERR_FG)
            return

        self._diff_cache.clear()
        self._update_sidebar_row(cur_idx)
        self._update_sidebar_counts()
        self._update_approve_all_button()
        kind = "Created" if created else "Updated"
        self._set_status(f"✓ {kind} {p.rel_target}" + (f" (backup: {bdir.name})" if bdir else ""), Theme.OK_FG)

        next_idx = next((i for i in range(cur_idx + 1, len(self.plans)) if not self.plans[i].applied and self.plans[i].action != "UNCHANGED" and self.plans[i].included), None)
        if next_idx is None:
            next_idx = next((i for i, pl in enumerate(self.plans) if not pl.applied and pl.action != "UNCHANGED" and pl.included), None)
        if next_idx is not None and next_idx != cur_idx:
            self._select_file(next_idx)
            ref = self._row_refs.get(next_idx)
            if ref is not None:
                self.sb_scroll.ensure_visible(ref["row"])
        else:
            self._render_selected_diff()

    def approve_all_changes(self) -> None:
        targets = [p for p in self.plans if p.included]
        if not targets:
            targets = [p for p in self.plans if not p.applied and p.action != "UNCHANGED"]
            if not targets:
                return
            for i, p in enumerate(self.plans):
                if p in targets:
                    p.included = True
                    self._update_sidebar_row(i)
        if not self._confirm_warnings_if_needed(targets):
            return
        src_name = self.doc_path.name if self.doc_path else ""
        replaced, created, bdir, errors, applied_rels = apply_selected_plans(targets, self.project_root, create_backup=self.create_backup, source_doc=src_name)
        self._diff_cache.clear()
        for i in self._row_refs:
            self._update_sidebar_row(i)
        self._update_sidebar_counts()
        self._update_approve_all_button()
        self._render_selected_diff()

        if errors:
            self._set_status(f"Applied {replaced + created} file(s) with {len(errors)} error(s): {errors[0]}", Theme.ERR_FG)
            return
        bak_note = f"\nBackup saved to: .apply_backups/{bdir.name}" if bdir else "\nNo backup created."
        self._set_status(f"✓ Approved all — {replaced} replaced, {created} created.", Theme.OK_FG)
        cmds = suggest_verify_commands(self.project_root, applied_rels, forced_subroot=self.forced_subroot)
        summary = f"Replaced: {replaced}  •  Created: {created}{bak_note}"

        # Flush main window repaint first, then open VerifyCommandsDialog cleanly outside ButtonRelease-1
        self.root.update_idletasks()
        if self._post_apply_job is not None:
            try:
                self.root.after_cancel(self._post_apply_job)
            except Exception:
                pass

        def _open_verify() -> None:
            self._post_apply_job = None
            if self._closing or not self.root.winfo_exists():
                return
            VerifyCommandsDialog(self.root, cmds, self.ui_font, self.mono_font, summary)

        self._post_apply_job = self.root.after(20, _open_verify)

    def toggle_smart_mode(self) -> None:
        self.use_smart = not self.use_smart
        self.forced_subroot = None
        self._sync_smart_button()
        self.settings.set_bool("general", "smart_match", self.use_smart)
        if self.raw_blocks:
            self._recompute_plans(preserve_selection=True)

    def toggle_backup_mode(self) -> None:
        self.create_backup = not self.create_backup
        self._sync_backup_button()
        self.settings.set_bool("general", "create_backup", self.create_backup)

    def toggle_keep_duplicates(self) -> None:
        self.keep_duplicates = "first" if self.keep_duplicates == "last" else "last"
        self.btn_dups.set_text(f"Duplicates: Keep {self.keep_duplicates.title()}")
        self.settings.set_str("general", "keep_duplicates", self.keep_duplicates)
        if self.raw_blocks:
            self._recompute_plans(preserve_selection=True)

    def open_subtree_picker(self) -> None:
        if not self.subroot_options:
            return
        deduped, _ = dedupe_blocks(self.raw_blocks, keep=self.keep_duplicates)
        dlg = SubtreePickerDialog(self.root, self.ui_font, self.subroot_options, len(deduped), self.forced_subroot)
        if dlg.result is not None:
            self.forced_subroot = dlg.result
            self._recompute_plans(preserve_selection=False)

    def open_restore_dialog(self) -> None:
        def _after(restored: int, removed: int, errors: List[str]) -> None:
            if errors:
                self._set_status(
                    f"Restore finished with {len(errors)} error(s): {errors[0]}",
                    Theme.ERR_FG,
                    show_if_empty=True,
                )
            else:
                self._set_status(
                    f"↩ Restored {restored} file(s)" + (f", {removed} removed." if removed else "."),
                    Theme.OK_FG,
                    show_if_empty=True,
                )
            if self.raw_blocks:
                self._recompute_plans(preserve_selection=True)
        RestoreBackupDialog(self.root, self.project_root, self.ui_font, _after)

    # ------------------------------------------------------------------
    # Status / Teardown
    # ------------------------------------------------------------------

    def _default_status_hint(self) -> str:
        if HAS_TKDND:
            return "Ready  •  Drag & drop any .md / .txt spec or project folder  •  F7 / Shift+F7 jump hunks"
        if os.name == "nt":
            return "Ready  •  Drop a .md / .txt file onto window or press Ctrl+O  •  pip install tkinterdnd2 for hover zone"
        return "Ready  •  Click drop zone or press Ctrl+O  •  pip install tkinterdnd2 for native OS drag & drop"

    def _set_status(self, msg: str, color: str = Theme.TEXT_SEC, show_if_empty: bool = False) -> None:
        self._pre_drag_status = None
        self.status_label.configure(text=msg, fg=color)
        if self._toast_job is not None:
            self.root.after_cancel(self._toast_job)
            self._toast_job = None

        if self.doc_path is not None:
            self._show_bottom_bar(with_actions=True)
        elif show_if_empty:
            self._show_bottom_bar(with_actions=False)
        else:
            return

        def _reset_toast() -> None:
            self._toast_job = None
            if self._closing or not self.root.winfo_exists():
                return
            self.status_label.configure(text=self._default_status_hint(), fg=Theme.TEXT_SEC)
            if self.doc_path is None:
                self._hide_bottom_bar()

        self._toast_job = self.root.after(9000, _reset_toast)

    def _on_close(self) -> None:
        self._closing = True
        try:
            if (
                hasattr(self, "paned")
                and hasattr(self, "workspace_frame")
                and self.workspace_frame.winfo_ismapped()
            ):
                sash_x = self.paned.sash_coord(0)[0]
                if 260 <= sash_x <= 700:
                    self.sidebar_width = int(sash_x)
                    self.settings.set_int("ui", "sidebar_width", self.sidebar_width)
        except Exception:
            pass
        for attr in (
            "_welcome_dash_job", "_leave_dnd_job", "_dnd_watchdog_job", "_toast_job",
            "_post_apply_job", "_search_job", "_init_job", "_startup_poll_job",
            "_reveal_job", "_scan_poll_job",
        ):
            job = getattr(self, attr, None)
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except Exception:
                    pass
                setattr(self, attr, None)
        if self._splash is not None:
            self._splash.destroy_immediately()
            self._splash = None
        self.root.destroy()


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="PatchDeck — Dark-Theme Tkinter Markdown-to-Project Updater")
    parser.add_argument("project_root", nargs="?", help="Optional target project root directory.")
    parser.add_argument("-f", "--file", dest="doc_file", help="Optional .md / .txt file to load immediately.")
    return parser.parse_args(argv)


def main() -> None:
    _enable_win_dpi_awareness()
    args = parse_args(sys.argv[1:])
    cli_root = Path(args.project_root).expanduser().resolve() if args.project_root else None
    cli_doc = Path(args.doc_file).expanduser().resolve() if args.doc_file else None

    root = BaseTk()
    # Hide immediately BEFORE Tk can flash the default 200x200 window
    root.withdraw()
    has_alpha = False
    try:
        root.attributes("-alpha", 0.0)
        has_alpha = True
    except Exception:
        pass

    # Query installed font families ONCE so splash & main window share them instantly
    font_families = _get_font_families(root)
    ui_font = _pick_font(
        root,
        ("Segoe UI Variable Text", "Segoe UI", "SF Pro Text", "Inter", "Helvetica Neue", "Ubuntu", "Noto Sans", "DejaVu Sans", "Arial"),
        "Arial",
        available=font_families,
    )

    splash = SplashScreen(root, ui_font=ui_font)
    PatchDeckApp(
        root,
        has_alpha=has_alpha,
        cli_doc=cli_doc,
        cli_root=cli_root,
        ui_font=ui_font,
        font_families=font_families,
        splash=splash,
    )
    root.mainloop()


if __name__ == "__main__":
    main()
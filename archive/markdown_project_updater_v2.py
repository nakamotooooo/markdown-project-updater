#!/usr/bin/env python3
"""
Interactive Markdown-to-Project Updater
Supports Python, JavaScript/TypeScript, LaTeX/BibTeX, Rust, Go, C/C++, C#/.NET,
Java/Kotlin, Ruby, PHP, Swift, Dart, SQL, HTML/CSS, IaC, and more.

Run in the directory containing your .md / .txt update specifications.
Supports Up/Down arrow navigation + Enter confirmation on Windows, macOS, and Linux,
plus optional non-interactive flags (--file, --dry-run, --yes, --restore).
"""

from __future__ import annotations

import argparse
import ast
import difflib
import json
import os
import re
import shutil
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

try:
    import tomllib  # Python 3.11+
except ImportError:
    tomllib = None  # type: ignore[assignment]


# ---------------------------------------------------------------------------
# Ecosystem / Filesystem / Parser Constants
# ---------------------------------------------------------------------------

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
    ".hypothesis",
    ".ipynb_checkpoints",
    ".eggs",
    ".uv_cache",
    "venv",
    ".venv",
    "node_modules",
    ".next",
    ".nuxt",
    ".svelte-kit",
    ".astro",
    ".turbo",
    ".parcel-cache",
    ".pnpm-store",
    ".yarn",
    ".angular",
    ".vite",
    ".vercel",
    ".netlify",
    ".gradle",
    ".idea",
    ".dart_tool",
    ".terraform",
    "build",
    "dist",
    "__MACOSX",
    ".apply_backups",
}

_JVM_RUST_MARKERS = (
    "Cargo.toml",
    "pom.xml",
    "build.sbt",
    "build.gradle",
    "build.gradle.kts",
)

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
    "sconstruct",
    "sconscript",
    "conanfile",
    "cmakelists",
    "berksfile",
    "capfile",
    "guardfile",
    "thorfile",
    "pupfile",
    "pipfile",
    "tiltfile",
    "latexmkrc",
    "codeowners",
    "build",
    "workspace",
    "license",
    "licence",
    "readme",
    "changelog",
    "changes",
    "authors",
    "contributors",
    "maintainers",
    "acknowledgments",
    "citation",
    "copying",
    "install",
    "news",
    "patents",
    "security",
    "notice",
    "todo",
    "faq",
    "manifest",
}

# Subset safe to infer bare (without `File:` prefix or `/`) from a code comment header
_COMMENT_EXTLESS_ALLOWED = {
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
    "sconstruct",
    "sconscript",
    "conanfile",
    "cmakelists",
    "berksfile",
    "capfile",
    "guardfile",
    "thorfile",
    "pupfile",
    "pipfile",
    "tiltfile",
    "latexmkrc",
    "codeowners",
}

KNOWN_DOTFILES_CI = {
    ".ds_store",
    ".xresources",
    ".xdefaults",
    ".xauthority",
    ".rprofile",
    ".renviron",
    ".rbuildignore",
    ".brewfile",
    ".ctags",
    ".latexmkrc",
    ".chktexrc",
    ".indentconfig.yaml",
    ".gitignore",
    ".gitattributes",
    ".gitmodules",
    ".editorconfig",
    ".dockerignore",
    ".env",
    ".npmrc",
    ".nvmrc",
    ".yarnrc",
    ".browserslistrc",
    ".babelrc",
    ".eslintrc",
    ".prettierrc",
    ".stylelintrc",
    ".swcrc",
    ".pylintrc",
    ".flake8",
    ".coveragerc",
    ".htaccess",
    ".htpasswd",
    ".clang-format",
    ".clang-tidy",
    ".rubocop.yml",
    ".golangci.yml",
}

KNOWN_FILE_EXTS = {
    # Python / Data / Notebooks
    ".py", ".pyw", ".pyi", ".pyx", ".pxd", ".pxi", ".pyt", ".mojo", ".hy", ".sage",
    ".ipynb", ".mplstyle", ".rpy",
    # JavaScript / TypeScript / Web / Templates
    ".js", ".jsx", ".mjs", ".cjs", ".es6", ".ts", ".tsx", ".mts", ".cts",
    ".coffee", ".litcoffee",
    ".html", ".htm", ".xhtml", ".css", ".scss", ".sass", ".less", ".styl", ".stylus",
    ".postcss", ".pcss", ".webmanifest",
    ".vue", ".svelte", ".astro", ".mdx", ".marko", ".eta", ".edge", ".latte",
    ".jinja", ".jinja2", ".j2", ".njk", ".nunjucks", ".hbs", ".handlebars",
    ".mustache", ".ejs", ".pug", ".jade", ".haml", ".slim", ".liquid", ".twig",
    ".tpl", ".tmpl", ".eex", ".heex", ".leex",
    # Config / Data / Serialization
    ".json", ".jsonc", ".json5", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".conf",
    ".cnf", ".config", ".env", ".properties", ".in", ".ac", ".am", ".m4",
    ".csv", ".tsv", ".psv", ".ndjson", ".jsonl",
    ".xml", ".xslt", ".xsl", ".xsd", ".dtd", ".rng", ".wsdl", ".svg", ".mathml",
    ".rss", ".atom", ".ics", ".vcf",
    # Docs / LaTeX / BibTeX / Academic / Markup
    ".md", ".markdown", ".mkd", ".txt", ".rst", ".adoc", ".asciidoc", ".org", ".wiki",
    ".tex", ".ltx", ".bib", ".bst", ".bbx", ".cbx", ".dbx", ".lbx", ".cls", ".sty",
    ".dtx", ".ins", ".clo", ".fd", ".ldf", ".lco", ".mkiv", ".mkxl", ".tikz", ".pgf",
    ".texi", ".txi", ".texinfo", ".xmpdata", ".rnw", ".snw", ".qmd", ".rmd", ".typ",
    ".asy", ".mp", ".gp", ".gnuplot", ".ris", ".enw", ".csl", ".ist", ".man", ".me", ".ms",
    # Database / API / Schema
    ".sql", ".psql", ".plsql", ".tsql", ".mysql", ".cql", ".cypher",
    ".graphql", ".gql", ".graphqls", ".proto", ".prisma", ".avsc", ".thrift",
    ".capnp", ".fbs", ".smithy", ".tsp", ".openapi", ".asyncapi", ".raml", ".rest", ".http",
    # Shell / Scripting
    ".sh", ".bash", ".zsh", ".fish", ".csh", ".tcsh", ".ksh", ".ash", ".dash",
    ".bat", ".cmd", ".ps1", ".psm1", ".psd1", ".awk", ".sed", ".jq", ".yq", ".vbs",
    ".tcl", ".tk",
    # C / C++ / CUDA / OpenCL / Obj-C / Swift
    ".c", ".h", ".i", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx", ".tpp", ".ipp",
    ".inl", ".ixx", ".cppm", ".cu", ".cuh", ".cl", ".modulemap", ".pch",
    ".swift", ".m", ".mm", ".plist", ".xcconfig", ".entitlements", ".pbxproj",
    ".podspec", ".storyboard", ".xib", ".xcstrings",
    # .NET / C# / F# / VB
    ".cs", ".csx", ".fs", ".fsx", ".fsi", ".vb", ".razor", ".cshtml", ".vbhtml",
    ".csproj", ".vbproj", ".fsproj", ".sln", ".slnx", ".props", ".targets",
    ".nuspec", ".resx", ".xaml", ".axaml", ".appxmanifest", ".pubxml",
    # JVM
    ".java", ".kt", ".kts", ".scala", ".sc", ".sbt", ".groovy", ".gvy", ".gradle",
    ".clj", ".cljs", ".cljc", ".edn", ".fxml", ".jflex", ".jj",
    # Go / Rust / Systems / Hardware
    ".go", ".mod", ".sum", ".work", ".gowork", ".rs",
    ".zig", ".zon", ".nim", ".nims", ".nimble", ".cr", ".ecr", ".jl",
    ".v", ".sv", ".svh", ".vh", ".vhd", ".vhdl", ".xdc", ".sdc",
    ".asm", ".s", ".nasm", ".inc", ".ld", ".lds", ".wasm", ".wat",
    # Ruby / PHP / Perl / Lua / R / Stats
    ".rb", ".erb", ".rake", ".ru", ".gemspec", ".builder", ".jbuilder", ".rbi", ".rbs", ".thor",
    ".php", ".phtml", ".php3", ".php4", ".php5", ".phps",
    ".r", ".stan", ".bug", ".jags", ".sas", ".sps", ".do", ".ado",
    ".lua", ".luau", ".teal", ".fnl", ".rockspec",
    ".pl", ".pm", ".pod", ".t", ".psgi", ".raku", ".rakumod", ".p6",
    # Mobile / Functional / Game / Other
    ".dart", ".arb", ".ex", ".exs", ".erl", ".hrl", ".app",
    ".hs", ".lhs", ".cabal", ".ml", ".mli", ".opam", ".dune",
    ".re", ".rei", ".res", ".resi", ".elm", ".purs", ".gleam", ".roc",
    ".gd", ".tscn", ".tres", ".gdshader", ".unity", ".meta",
    # Shaders / GPU
    ".glsl", ".hlsl", ".wgsl", ".metal", ".frag", ".vert", ".geom", ".tesc", ".tese",
    ".comp", ".cg", ".fx", ".shader", ".usf", ".ush",
    # IaC / Build / Packaging / System
    ".tf", ".tfvars", ".tofu", ".hcl", ".nomad", ".pkr", ".nix", ".bzl", ".bazel",
    ".star", ".cmake", ".meson", ".ninja", ".just", ".cue", ".dhall", ".jsonnet",
    ".libsonnet", ".rego", ".cedar", ".sol", ".move", ".cairo",
    ".service", ".socket", ".timer", ".target", ".mount", ".unit", ".desktop",
    ".reg", ".inf", ".pro", ".pri", ".qrc", ".rc", ".def", ".map", ".d", ".spec",
    ".ebuild", ".pkgbuild", ".iss", ".nsi", ".nsh", ".wxs", ".wxi", ".policy",
    ".rules", ".nginx", ".apache", ".vcl", ".zone",
    ".lock", ".log", ".out", ".err", ".diff", ".patch", ".ui", ".qss",
    ".sha256", ".asc", ".sig",
    ".vimrc", ".el", ".lisp", ".scm", ".rkt",
}

# Trailing suffixes allowed when preceded by a known extension (e.g. config.php.dist, app.env.example)
_COMPOUND_SUFFIX_EXTS = {
    "example",
    "sample",
    "template",
    "tmpl",
    "dist",
    "bak",
    "old",
    "new",
    "default",
    "local",
    "dev",
    "prod",
    "staging",
    "test",
    "override",
}

TEXT_DOC_EXTS = {".md", ".markdown", ".txt"}

# Defer parsing huge .txt/.md files in the picker until the user selects them
MAX_EAGER_PARSE_BYTES = 2 * 1024 * 1024

SHELL_FENCE_LANGS = {
    "bash", "sh", "zsh", "fish", "shell", "shellscript", "console", "terminal",
    "ksh", "ash", "dash", "csh", "tcsh",
    "powershell", "ps1", "pwsh", "posh", "bat", "cmd", "dos", "dosbatch", "batch",
}
_STRICT_SHELL_LANGS = SHELL_FENCE_LANGS
SHELL_COMPAT_EXTS = {
    ".sh", ".bash", ".zsh", ".fish", ".ksh", ".ash", ".dash", ".csh", ".tcsh",
    ".bat", ".cmd", ".ps1", ".psm1", ".psd1",
    ".env", ".md", ".markdown", ".txt", "",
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
    "py": "python",
    "py3": "python",
    "python3": "python",
    "pyw": "python",
    "pyi": "python",
    "pyx": "python",
    "js": "javascript",
    "mjs": "javascript",
    "cjs": "javascript",
    "node": "javascript",
    "ts": "typescript",
    "mts": "typescript",
    "cts": "typescript",
    "tex": "latex",
    "ltx": "latex",
    "latex2e": "latex",
    "pdflatex": "latex",
    "xelatex": "latex",
    "lualatex": "latex",
    "bib": "bibtex",
    "biblatex": "bibtex",
    "c++": "cpp",
    "cc": "cpp",
    "cxx": "cpp",
    "hpp": "cpp",
    "objc": "cpp",
    "obj-c": "cpp",
    "cs": "csharp",
    "c#": "csharp",
    "fs": "fsharp",
    "f#": "fsharp",
    "rs": "rust",
    "golang": "go",
    "rb": "ruby",
    "kt": "kotlin",
    "kts": "kotlin",
    "yml": "yaml",
    "md": "markdown",
    "htm": "html",
    "xhtml": "html",
    "svg": "xml",
    "psql": "sql",
    "postgres": "sql",
    "postgresql": "sql",
    "mysql": "sql",
    "plsql": "sql",
    "tsql": "sql",
    "dosbatch": "bat",
    "batch": "bat",
    "dos": "bat",
    "pwsh": "powershell",
    "ps1": "powershell",
    "posh": "powershell",
    "shellscript": "bash",
    "sh": "sh",
    "makefile": "makefile",
    "make": "makefile",
    "mk": "makefile",
    "docker": "dockerfile",
    "tf": "terraform",
    "hcl": "terraform",
    "styl": "stylus",
    "plaintext": "text",
    "txt": "text",
    "none": "text",
    "sveltekit": "svelte",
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
    "vue": {".vue"},
    "svelte": {".svelte"},
    "astro": {".astro"},
    "sql": {".sql", ".psql", ".plsql", ".tsql", ".mysql", ".cql", ".cypher"},
    "rust": {".rs"},
    "go": {".go", ".mod", ".work"},
    "c": {".c", ".h", ".i", ".inc", ".cl"},
    "cpp": {".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx", ".tpp", ".ipp", ".inl", ".ixx", ".cppm", ".cu", ".cuh", ".m", ".mm"},
    "csharp": {".cs", ".csx", ".razor"},
    "java": {".java", ".gradle", ".groovy"},
    "kotlin": {".kt", ".kts"},
    "scala": {".scala", ".sc", ".sbt"},
    "ruby": {".rb", ".rake", ".ru", ".gemspec", ".erb", ".rbi", ".rbs", ".thor", ".builder", ".jbuilder"},
    "php": {".php", ".phtml", ".php3", ".php4", ".php5", ".phps", ".inc"},
    "swift": {".swift"},
    "dart": {".dart"},
    "lua": {".lua", ".luau", ".rockspec"},
    "r": {".r", ".rmd", ".rnw", ".qmd"},
    "julia": {".jl"},
    "elixir": {".ex", ".exs", ".eex", ".heex", ".leex"},
    "erlang": {".erl", ".hrl"},
    "haskell": {".hs", ".lhs", ".cabal"},
    "zig": {".zig", ".zon"},
    "nim": {".nim", ".nims", ".nimble"},
    "solidity": {".sol"},
    "yaml": {".yaml", ".yml"},
    "toml": {".toml"},
    "ini": {".ini", ".cfg", ".conf", ".cnf", ".env", ".properties", ".editorconfig"},
    "json": {".json", ".jsonc", ".json5", ".ipynb", ".webmanifest", ".avsc"},
    "jsonc": {".jsonc", ".json", ".json5"},
    "json5": {".json5", ".jsonc", ".json"},
    "graphql": {".graphql", ".gql", ".graphqls"},
    "proto": {".proto"},
    "prisma": {".prisma"},
    "terraform": {".tf", ".tfvars", ".tofu", ".hcl"},
    "nix": {".nix"},
    "cmake": {".cmake", ".txt"},
    "makefile": {".mk", ".make"},
    "markdown": {".md", ".markdown", ".mdx", ".rmd", ".qmd"},
    "bash": {".sh", ".bash", ".zsh", ".ksh", ".ash", ".dash"},
    "sh": {".sh", ".bash", ".ash", ".dash", ".ksh"},
    "zsh": {".zsh", ".sh"},
    "fish": {".fish"},
    "powershell": {".ps1", ".psm1", ".psd1"},
    "bat": {".bat", ".cmd"},
    "cmd": {".cmd", ".bat"},
    "vim": {".vim", ".vimrc"},
    "lisp": {".lisp", ".cl", ".el", ".scm", ".rkt", ".clj", ".cljs", ".cljc", ".edn"},
    "clojure": {".clj", ".cljs", ".cljc", ".edn"},
    "perl": {".pl", ".pm", ".t", ".psgi"},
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

# Root-level config files / dirs that should stay at project_root when `dominant_prefix` is auto-inferred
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
    "tests", "test", "__tests__", "spec", "specs", "e2e",
    "docs", "doc", "scripts", "script", "bin",
    "public", "static", "assets", "figures", "images", "img",
    "bib", "bibliography", "appendices", "appendix",
    "migrations", "deploy", "infra", "terraform", "k8s", "helm", "docker", "nginx",
    "examples", "benchmarks", "tools",
    "cmd", "internal", "pkg", "apps", "packages", "chapters", "sections",
}

_LATEX_SECTION_SUBROOTS = {
    "chapters", "chapter", "sections", "section", "appendices", "appendix", "figures", "tables",
}
_LATEX_ROOT_DOC_NAMES = {
    "main.tex", "paper.tex", "thesis.tex", "dissertation.tex", "report.tex",
    "article.tex", "book.tex", "preamble.tex", "references.bib", "refs.bib", "bibliography.bib",
}

# Ecosystems metadata for fast directory inspection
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
    "luacode", "luacode*", "pycode", "pyblock", "pyverbatim",
    "texcode", "markdown",
}

_JSONC_EXACT_NAMES = {
    "tsconfig.json", "jsconfig.json", "devcontainer.json", "turbo.json",
    "biome.json", "deno.json", "tslint.json", "rush.json", "nx.json",
    "angular.json", "lerna.json", "typedoc.json", ".swcrc",
}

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
    "component",
    "stylesheet",
    "migration",
    "workflow",
    "manifest",
    "template",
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
    "save",
    "write",
    "config",
    "configuration",
    "preamble",
    "bibliography",
    "chapter",
    "header",
    "interface",
    "schema",
    "styles",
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

_ALLOWED_PHRASES = (
    ("save", "as"),
    ("save", "to"),
    ("write", "to"),
    ("write", "as"),
)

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
    r"^\s*(?:"
    r"#!/.*|"
    r"#\s*-\*-\s*coding[:=].*|"
    r"#\s*coding[:=].*|"
    r"<\?xml\b.*\?>|"
    r"<!DOCTYPE\b.*>|"
    r"<\?php\s*|"
    r"[\"']use (?:strict|client|server)[\"'];?\s*"
    r")$",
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


def wait_for_enter_or_cancel() -> bool:
    """Wait for Enter (True) or Esc/Q (False), ignoring arrow keys."""
    while True:
        k = read_key()
        if k == "ENTER":
            return True
        if k in ("ESC", "QUIT"):
            return False


# ---------------------------------------------------------------------------
# Language Detection & Multi-Language Multiline State Trackers
# ---------------------------------------------------------------------------

def _normalize_fence_lang(fence_lang: str) -> str:
    """Extract canonical lowercase language token from a fence info string."""
    raw = fence_lang.strip()
    if not raw:
        return ""
    tok = raw.split()[0]
    tok = tok.split(":", 1)[0]
    tok = tok.split("{", 1)[0]
    tok = tok.strip().lower()
    return _LANG_ALIASES.get(tok, tok)


def _ext_from_path(path_str: Optional[str]) -> str:
    if not path_str:
        return ""
    norm = strip_dot_slash(path_str.replace("\\", "/"))
    name = norm.rsplit("/", 1)[-1].lower()
    return ("." + name.rsplit(".", 1)[1]) if ("." in name[1:]) else ""


def _detect_lang_family(fence_lang: str, target_path: Optional[str]) -> str:
    """
    Map a fence language / file extension to a multiline literal/comment scanner family.
    """
    lang = _normalize_fence_lang(fence_lang)
    ext = _ext_from_path(target_path)
    base = (
        strip_dot_slash(target_path.replace("\\", "/")).rsplit("/", 1)[-1].lower()
        if target_path
        else ""
    )

    if lang in PYTHON_FENCE_LANGS and lang != "":
        return "python"
    if not lang and ext in {".py", ".pyw", ".pyi", ".pyx", ".pxd", ".sage", ".mojo", ".hy", ".rpy"}:
        return "python"
    if lang in {"javascript", "jsx", "typescript", "tsx"} or (
        not lang and ext in {".js", ".jsx", ".mjs", ".cjs", ".es6", ".ts", ".tsx", ".mts", ".cts"}
    ):
        return "js"
    if lang in {"latex", "bibtex"} or (
        not lang and ext in {".tex", ".ltx", ".sty", ".cls", ".dtx", ".ins", ".clo", ".bib", ".bst", ".bbx", ".cbx", ".rnw", ".snw", ".tikz", ".pgf"}
    ):
        return "latex"
    if lang == "rust" or (not lang and ext == ".rs"):
        return "rust"
    if lang == "go" or (not lang and ext == ".go"):
        return "go"
    if lang in {"c", "cpp", "cuda"} or (
        not lang and ext in {".c", ".h", ".cpp", ".hpp", ".cc", ".hh", ".cxx", ".hxx", ".inl", ".ipp", ".tpp", ".ixx", ".cppm", ".cu", ".cuh", ".cl", ".m", ".mm"}
    ):
        return "c_cpp"
    if lang == "csharp" or (not lang and ext in {".cs", ".csx"}):
        return "csharp"
    if lang == "php" or (not lang and ext in {".php", ".phtml", ".php3", ".php4", ".php5", ".phps"}):
        return "php"
    if lang in {"java", "kotlin", "scala", "groovy", "gradle", "swift", "dart", "elixir", "julia", "nim", "gdscript"} or (
        not lang and ext in {".java", ".kt", ".kts", ".scala", ".sc", ".groovy", ".gradle", ".swift", ".dart", ".ex", ".exs", ".jl", ".nim", ".nims", ".gd"}
    ):
        return "jvm_tquote"
    if lang == "css" or (not lang and ext == ".css"):
        return "css_plain"
    if lang in {"scss", "less", "stylus", "glsl", "hlsl", "wgsl", "metal", "zig", "solidity", "jsonc", "json5", "proto", "verilog", "systemverilog"} or (
        not lang and ext in {".scss", ".less", ".styl", ".stylus", ".pcss", ".postcss", ".glsl", ".hlsl", ".wgsl", ".metal", ".frag", ".vert", ".comp", ".zig", ".sol", ".jsonc", ".json5", ".proto", ".v", ".sv", ".svh"}
    ):
        return "css"
    if lang in {"html", "xml", "vue", "svelte", "astro", "markdown", "mdx", "handlebars", "ejs", "razor"} or (
        not lang and ext in {".html", ".htm", ".xhtml", ".xml", ".xsd", ".xsl", ".xslt", ".svg", ".vue", ".svelte", ".astro", ".md", ".markdown", ".mdx", ".xaml", ".axaml", ".csproj", ".vbproj", ".fsproj", ".plist", ".fxml", ".cshtml", ".razor", ".hbs", ".ejs", ".njk"}
    ):
        return "html"
    if lang == "sql" or (not lang and ext in {".sql", ".psql", ".plsql", ".tsql", ".mysql"}):
        return "sql"
    if lang == "lua" or (not lang and ext in {".lua", ".luau"}):
        return "lua"
    if lang in {"ruby", "rake", "gemspec"} or (
        not lang and (ext in {".rb", ".rake", ".ru", ".gemspec"} or base in {"gemfile", "rakefile", "podfile", "fastfile", "vagrantfile", "brewfile"})
    ):
        return "ruby"
    if lang in {"bash", "sh", "zsh", "ksh", "ash", "dash"} or (
        not lang and ext in {".sh", ".bash", ".zsh", ".ksh", ".ash", ".dash"}
    ):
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


def _advance_py_tquote_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """
    Track Python multiline string and PEP 701 f-string `{...}` state across lines
    so triple-backtick fences embedded inside Python multiline strings/docstrings
    are not treated as closing fences.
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
        while frames and frames[-1][0] == "STR" and frames[-1][1] in ('"', "'"):
            frames.pop()

    return tuple(frames) if frames else None


_BRACKET_MATCH = {"(": ")", "[": "]", "{": "}"}


def _advance_cstyle_state(
    line: str,
    state: Optional[Tuple[Tuple, ...]],
    family: str,
    bracket_stack: Optional[List[Tuple[str, int]]] = None,
    line_no: int = 0,
) -> Tuple[Optional[Tuple[Tuple, ...]], Optional[str]]:
    """
    Shared scanner for C-family / JS / TS / Go / Rust / C# / JVM / CSS / PHP.
    Tracks block comments, template/raw/triple-quoted strings, regex literals,
    heredocs, and (optionally) balanced `()` / `[]` / `{}` brackets.
    """
    frames: List[Tuple] = list(state) if state else []
    i = 0
    n = len(line)
    line_continues = False
    can_start_regex = True
    prev_sig = ""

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
            quote = top[1]
            if line.startswith(quote, i):
                frames.pop()
                i += len(quote)
                can_start_regex = False
                prev_sig = quote[-1]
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
            quote = top[1]
            ch = line[i]
            if ch == "\\":
                if i + 1 >= n:
                    line_continues = True
                    break
                i += 2
                continue
            if ch == quote:
                frames.pop()
                i += 1
                can_start_regex = False
                prev_sig = quote
                continue
            i += 1
            continue

        if top is not None and top[0] == "HEREDOC_PHP":
            delim = top[1]
            if i == 0:
                m_end = re.match(
                    rf"^[ \t]*{re.escape(delim)}(?=[,;)\]\s]|$)", line
                )
                if m_end:
                    frames.pop()
                    i = m_end.end()
                    can_start_regex = False
                    prev_sig = delim[-1]
                    continue
            break

        # Normal code scanning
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

        # JS/TS regex literal skipping
        if family == "js" and ch == "/" and can_start_regex:
            j = i + 1
            in_class = False
            closed = False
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

        # Language-specific raw / triple-quoted / heredoc literals
        if family == "rust":
            if ch == "'":
                m_char = _RUST_CHAR_LIT_RE.match(line, i)
                if m_char:
                    i = m_char.end()
                else:
                    i += 1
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

        elif family == "php":
            if line.startswith("<<<", i):
                m_hd = _PHP_HEREDOC_START_RE.match(line, i)
                if m_hd:
                    delim = m_hd.group(1) or m_hd.group(2) or m_hd.group(3)
                    frames.append(("HEREDOC_PHP", delim))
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
                    return (
                        tuple(frames) if frames else None,
                        f"Unexpected '{ch}' at line {line_no}",
                    )
                open_ch, open_ln = bracket_stack[-1]
                expected = _BRACKET_MATCH[open_ch]
                if ch != expected:
                    return (
                        tuple(frames) if frames else None,
                        f"Mismatched '{ch}' at line {line_no} (expected '{expected}' for '{open_ch}' from line {open_ln})",
                    )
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
    """Return index right after the matching `}` for `line[open_idx] == '{'` (or len(line))."""
    depth = 0
    i = open_idx
    n = len(line)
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


def _advance_latex_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """Track LaTeX verbatim/code environments, skipping `%` comments and `\\verb`."""
    frames: List[Tuple] = list(state) if state else []
    i = 0
    n = len(line)

    while i < n:
        top = frames[-1] if frames else None
        if top is not None and top[0] == "VERBATIM":
            env_name = top[1]
            m_end = _LATEX_END_RE.search(line, i)
            if not m_end:
                break
            if m_end.group(1) == env_name:
                frames.pop()
                i = m_end.end()
                continue
            i = m_end.end()
            continue

        ch = line[i]
        if ch == "%":
            break
        if ch == "\\":
            m_begin = _LATEX_BEGIN_RE.match(line, i)
            if m_begin:
                env_name = m_begin.group(1)
                if env_name in LATEX_VERBATIM_ENVS:
                    frames.append(("VERBATIM", env_name))
                i = m_begin.end()
                continue

            if line.startswith("\\verb", i) and (i + 5 >= n or not line[i + 5].isalpha()):
                j = i + 5
                if j < n and line[j] == "*":
                    j += 1
                if j < n:
                    delim = line[j]
                    end_d = line.find(delim, j + 1)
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
                    if line[j] == "{":
                        i = _skip_latex_braced_arg(line, j)
                    else:
                        delim = line[j]
                        end_d = line.find(delim, j + 1)
                        i = (end_d + 1) if end_d != -1 else n
                    continue

            if (line.startswith("\\url", i) and (i + 4 >= n or not line[i + 4].isalpha())) or (
                line.startswith("\\href", i) and (i + 5 >= n or not line[i + 5].isalpha())
            ):
                cmd_len = 4 if line.startswith("\\url", i) else 5
                j = i + cmd_len
                while j < n and line[j] in (" ", "\t"):
                    j += 1
                if j < n and line[j] == "{":
                    i = _skip_latex_braced_arg(line, j)
                    continue

            i += 2
            continue
        i += 1

    return tuple(frames) if frames else None


def _advance_html_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """Track HTML/XML/SVG/Vue/Svelte/Astro/Markdown `<!-- ... -->` comments."""
    frames: List[Tuple] = list(state) if state else []
    i = 0
    n = len(line)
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


def _advance_sql_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """Track SQL `/* ... */` comments, `'...'` literals, and Postgres `$tag$...$tag$`."""
    frames: List[Tuple] = list(state) if state else []
    i = 0
    n = len(line)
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
            tag = top[1]
            end_idx = line.find(tag, i)
            if end_idx == -1:
                break
            frames.pop()
            i = end_idx + len(tag)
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


def _advance_lua_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """Track Lua `[=[...]=]` long strings and `--[=[...]=]` long comments."""
    frames: List[Tuple] = list(state) if state else []
    i = 0
    n = len(line)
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
            ch = line[i]
            if ch == "\\":
                i += 2
                continue
            if ch == top[1]:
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


def _advance_ruby_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """Track Ruby `=begin`/`=end` doc comments and heredocs (`<<~EOF`, `<<-EOF`, `<<EOF`)."""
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

    i = 0
    n = len(line)
    in_quote = ""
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
                allow_indent = m_hd.group(1) in ("-", "~")
                delim = m_hd.group(2) or m_hd.group(3) or m_hd.group(4)
                frames.append(("HEREDOC_RB", delim, allow_indent))
                i = m_hd.end()
                continue
        i += 1
    return tuple(frames) if frames else None


def _advance_shell_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """Track POSIX shell heredocs (`<<EOF`, `<<'EOF'`, `<<-EOF`) in FIFO order."""
    frames: List[Tuple] = list(state) if state else []
    if frames and frames[0][0] == "HEREDOC_SH":
        _, delim, strip_tabs = frames[0]
        if (strip_tabs and line.lstrip("\t ").rstrip() == delim) or (
            not strip_tabs and line.rstrip() == delim
        ):
            frames.pop(0)
        return tuple(frames) if frames else None

    i = 0
    n = len(line)
    in_quote = ""
    arith_depth = 0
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
                strip_tabs = bool(m_hd.group(1))
                delim = m_hd.group(2) or m_hd.group(3) or m_hd.group(4) or m_hd.group(5)
                frames.append(("HEREDOC_SH", delim, strip_tabs))
                i = m_hd.end()
                continue
        i += 1
    return tuple(frames) if frames else None


def _advance_haskell_state(
    line: str, state: Optional[Tuple[Tuple, ...]]
) -> Optional[Tuple[Tuple, ...]]:
    """Track nestable Haskell `{- ... -}` block comments."""
    depth = state[0][1] if (state and state[0][0] == "HS_COMMENT") else 0
    i = 0
    n = len(line)
    in_str = False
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


def _advance_code_state(
    line: str, state: Optional[Tuple[Tuple, ...]], family: str
) -> Optional[Tuple[Tuple, ...]]:
    if family == "none":
        return None
    if family == "python":
        return _advance_py_tquote_state(line, state)
    if family in {"js", "rust", "go", "c_cpp", "csharp", "jvm_tquote", "css", "css_plain", "php"}:
        new_state, _ = _advance_cstyle_state(line, state, family)
        return new_state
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
    source_kind: str = "heading"  # "heading", "fence_info", or "comment"


def strip_dot_slash(path: str) -> str:
    """Strip leading './' prefixes without damaging dotfiles like '.env' or '.gitignore'."""
    p = path.strip()
    while p.startswith("./"):
        p = p[2:]
    return p


def _canonical_block_key(raw_path: str) -> str:
    norm = strip_dot_slash(raw_path.replace("\\", "/"))
    return re.sub(r"/+", "/", norm)


def _has_balanced_route_brackets(name: str) -> bool:
    stack: List[str] = []
    pairs = {"[": "]", "(": ")"}
    closing = {"]", ")"}
    for ch in name:
        if ch in pairs:
            stack.append(pairs[ch])
        elif ch in closing:
            if not stack or stack[-1] != ch:
                return False
            stack.pop()
    return not stack


def looks_like_filepath(token: str) -> bool:
    token = token.strip().strip("\"'`")
    if not token or len(token) > 260:
        return False
    if "://" in token:
        return False
    if any(bad in token for bad in ("*", "?", "<", ">", "|", "\n", "\r")):
        return False
    if " " in token or "\t" in token:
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
        first_seg = basename.split(".", 1)[0].lower()
        if first_seg in KNOWN_EXTENSIONLESS:
            return bool(re.match(r"^[A-Za-z0-9_.-]+\.[A-Za-z0-9][A-Za-z0-9_-]*$", basename))
        # Allow Next.js / SvelteKit / Astro / Nuxt conventions: +page.svelte, [id].tsx, [[...slug]].ts, $env.d.ts, @types.d.ts
        if re.match(r"^[A-Za-z0-9_.+@$\[\]()-]+\.[A-Za-z][A-Za-z0-9]*$", basename):
            return _has_balanced_route_brackets(basename)
        return False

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
    first_seg = basename.split(".", 1)[0].lower() if "." in basename else ""

    known_ext = ext.lower() in KNOWN_FILE_EXTS or stem.lower() in KNOWN_EXTENSIONLESS or first_seg in KNOWN_EXTENSIONLESS
    # Handle compound suffixes like config.php.dist, docker-compose.yml.example, app.env.local
    if not known_ext and "." in stem and ext[1:].lower() in _COMPOUND_SUFFIX_EXTS:
        inner_ext = "." + stem.rsplit(".", 1)[1].lower()
        if inner_ext in KNOWN_FILE_EXTS:
            known_ext = True

    if not has_slash and not is_dotfile and not is_extless and not known_ext:
        if not has_file_keyword:
            return None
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
    if re.search(r"\bnew\s+file\b|\(\s*new\s*\)|\bcreated\b|\badded\b", lower):
        return "NEW"
    if re.search(r"\b(?:updated|modified|replaced|edited)\b", lower):
        return "UPDATED"
    return ""


def _strip_token_punctuation(tok: str) -> str:
    """Strip surrounding punctuation without mangling Next.js/SvelteKit route paths like `[id].tsx`."""
    s = tok.strip("`\"'*:,;")
    while len(s) >= 2 and s[0] == "(" and s[-1] == ")":
        s = s[1:-1].strip("`\"'*:,;")
    if len(s) >= 2 and s[0] == "[" and s[-1] == "]" and "." not in s.split("]", 1)[0]:
        s = s[1:-1].strip("`\"'*:,;")
    return s.rstrip(".,;:")


def extract_filepath_from_line(line: str) -> Tuple[Optional[str], str]:
    """
    Extract a file path and optional status hint (e.g. 'New File', 'Updated')
    from a markdown heading or file marker line.
    """
    stripped = line.strip()
    if not stripped or len(stripped) > 400:
        return None, ""

    non_bt = re.sub(r"`[^`]*`", " ", stripped)
    has_file_keyword = bool(
        re.search(
            r"\b(?:file|filename|path|new|created|updated|modified|replaced|script|module)\b",
            non_bt,
            re.IGNORECASE,
        )
    )

    bt_candidates: List[Tuple[Tuple[int, int], str]] = []
    for m in re.finditer(r"`([^`]+)`", stripped):
        cand = m.group(1).strip()
        sc = _score_filepath_candidate(cand, has_file_keyword=has_file_keyword)
        if sc is not None:
            bt_candidates.append((sc, cand.replace("\\", "/")))

    if bt_candidates:
        bt_candidates.sort(key=lambda item: item[0], reverse=True)
        return bt_candidates[0][1], _extract_status_hint(non_bt)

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
    cleaned_no_paren = re.sub(
        r"(?:\s+\*{0,2}|\*{1,2})\([^)]*\)\*{0,3}\s*:?\s*$", "", cleaned
    ).strip()

    plain_candidates: List[Tuple[Tuple[int, int], str]] = []
    for cand in (cleaned_no_paren, *cleaned_no_paren.split()):
        cand = _strip_token_punctuation(cand)
        sc = _score_filepath_candidate(cand, has_file_keyword=has_file_keyword)
        if sc is not None:
            plain_candidates.append((sc, cand.replace("\\", "/")))

    if not plain_candidates:
        for tok in cleaned.split():
            cand = _strip_token_punctuation(tok)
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
    lang = _normalize_fence_lang(raw)
    raw_first = raw.split()[0].split(":", 1)[0].split("{", 1)[0].lower()
    norm = strip_dot_slash(pending_path.replace("\\", "/"))
    name = norm.rsplit("/", 1)[-1].lower()
    ext = ("." + name.rsplit(".", 1)[1]) if ("." in name[1:]) else ""
    is_dotenv = name == ".env" or name.startswith(".env.")

    if lang in SHELL_FENCE_LANGS or raw_first in SHELL_FENCE_LANGS:
        return (
            ext not in SHELL_COMPAT_EXTS
            and not is_dotenv
            and name not in _SHELL_COMPAT_EXTLESS
            and not any(name.startswith(p + ".") for p in _SHELL_COMPAT_EXTLESS)
        )
    if lang in OUTPUT_FENCE_LANGS or raw_first in OUTPUT_FENCE_LANGS:
        return ext not in OUTPUT_COMPAT_EXTS
    if lang in DIFF_FENCE_LANGS or raw_first in DIFF_FENCE_LANGS:
        return ext not in DIFF_COMPAT_EXTS
    return False


def _extract_path_from_fence_info(fence_lang: str) -> Optional[str]:
    """
    Extract a target filepath from MDX/Docusaurus/Shiki/LLM fence info metadata:
      ```tsx title="src/components/Button.tsx"
      ```ts filename="src/lib/api.ts"
      ```latex file=chapters/intro.tex
      ```tsx:src/components/Button.tsx
      ```ts src/utils/api.ts
    """
    raw = fence_lang.strip()
    if not raw:
        return None

    m_kv = _FENCE_KV_PATH_RE.search(raw)
    if m_kv:
        cand = (m_kv.group(1) or m_kv.group(2) or m_kv.group(3) or "").strip()
        if _score_filepath_candidate(cand, has_file_keyword=True) is not None:
            return cand.replace("\\", "/")

    tokens = raw.split()
    first = tokens[0]
    m_col = _FENCE_COLON_PATH_RE.match(first)
    if m_col:
        cand = m_col.group(2).strip().strip("\"'")
        if _score_filepath_candidate(cand, has_file_keyword=False) is not None:
            return cand.replace("\\", "/")

    for tok in tokens[1:]:
        if "=" in tok or tok.startswith("{"):
            continue
        cand = tok.strip("\"'`")
        if _score_filepath_candidate(cand, has_file_keyword=False) is not None:
            return cand.replace("\\", "/")

    return None


def _is_comment_path_compat(cand: str, norm_lang: str) -> bool:
    if not norm_lang or norm_lang in {"text"}:
        return True
    norm = strip_dot_slash(cand.replace("\\", "/"))
    base = norm.rsplit("/", 1)[-1].lower()
    ext = ("." + base.rsplit(".", 1)[1]) if ("." in base[1:]) else ""
    allowed_exts = _COMMENT_PATH_COMPAT_EXTS.get(norm_lang)
    allowed_extless = _COMMENT_PATH_COMPAT_EXTLESS.get(norm_lang, set())
    if allowed_exts is None and not allowed_extless:
        return True
    if ext and allowed_exts and ext in allowed_exts:
        return True
    if base in allowed_extless:
        return True
    if "." in base:
        first_seg = base.split(".", 1)[0]
        if first_seg in allowed_extless:
            return True
    if base.startswith(".") and allowed_extless and base in allowed_extless:
        return True
    return False


def _match_comment_body(line: str, norm_lang: str) -> Optional[str]:
    """Return the inner text of a single-line header comment if syntax matches `norm_lang`."""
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
    if m and not s.startswith("#!") and norm_lang not in {
        "markdown", "mdx", "latex", "bibtex", "javascript", "jsx", "typescript", "tsx",
        "c", "cpp", "csharp", "java", "kotlin", "scala", "go", "rust", "swift", "dart",
        "css", "scss", "less", "sql", "lua", "html", "xml",
    }:
        return m.group(1).strip()

    return None


def _extract_path_from_code_comment(
    code_lines: List[str], fence_lang: str
) -> Tuple[Optional[str], str, int]:
    """
    Detect a filepath comment at the top of an unlabelled code block (skipping
    only standard preambles like shebang, encoding cookie, `<!DOCTYPE`, `<?php`,
    `"use client";`). Returns `(path, status_hint, 0_based_line_offset)`.
    """
    raw_lang = fence_lang.strip()
    norm_lang = _normalize_fence_lang(raw_lang)
    raw_first = raw_lang.split()[0].split(":", 1)[0].split("{", 1)[0].lower() if raw_lang else ""

    if norm_lang in OUTPUT_FENCE_LANGS or norm_lang in DIFF_FENCE_LANGS:
        return None, "", 0
    if raw_first in {"console", "terminal", "shell"}:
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
            paren_txt = m_paren.group(2)
            pwords = {w.lower() for w in re.split(r"[^A-Za-z0-9_]+", paren_txt) if w}
            if pwords & SNIPPET_PAREN_WORDS:
                return None, "", 0
            hint = _extract_status_hint(paren_txt)
            inner = m_paren.group(1).strip()

        has_explicit_kw = False
        m_kw = re.match(
            r"^(?:(new|updated|modified|created|replaced|added)\s+)?(?:file|filename|filepath|path)\s*:\s*(.+)$",
            inner,
            re.IGNORECASE,
        )
        if m_kw:
            has_explicit_kw = True
            if not hint and m_kw.group(1):
                hint = _extract_status_hint(m_kw.group(1))
            inner = m_kw.group(2).strip()

        if is_plain_text and not has_explicit_kw:
            return None, "", 0
        if is_win_shell and not has_explicit_kw:
            return None, "", 0
        if is_strict_shell and not (has_explicit_kw or saw_shebang):
            return None, "", 0

        cand = inner.strip("`\"'").strip()
        if not cand or " " in cand or "\t" in cand:
            return None, "", 0
        if _score_filepath_candidate(cand, has_file_keyword=has_explicit_kw) is None:
            return None, "", 0

        cand_norm = cand.replace("\\", "/")
        base = cand_norm.rsplit("/", 1)[-1].lower()
        if "/" not in cand_norm and not has_explicit_kw and base in KNOWN_EXTENSIONLESS:
            if base not in _COMMENT_EXTLESS_ALLOWED:
                return None, "", 0

        if _is_incompatible_fence_lang(cand_norm, fence_lang):
            return None, "", 0
        if not has_explicit_kw and not _is_comment_path_compat(cand_norm, norm_lang):
            return None, "", 0

        return cand_norm, hint, offset

    return None, "", 0


def _is_status_or_code_label(line: str) -> Tuple[bool, str]:
    """
    Identify standalone headings/bold labels like `**New File:**`, `**Updated:**`,
    `**Full Corrected Code:**`, or `#### Full Corrected Code` that annotate a
    preceding file heading.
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


def _is_negative_section_label(line: str) -> bool:
    """Detect headings/labels introducing broken/old/example snippets (`**Before:**`, `### Usage`)."""
    cleaned = re.sub(r"^\s*#{1,6}\s*", "", line.strip())
    cleaned = re.sub(r"^\s*(?:[-*+]\s+|\d+(?:\.\d+)*[\.\)]\s+)?", "", cleaned)
    cleaned = cleaned.strip("*_:` \t")
    if not cleaned:
        return False
    return bool(_NEGATIVE_SECTION_RE.match(cleaned))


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
    i = 0
    n = len(words)
    while i < n:
        matched_phrase = False
        for phrase in _ALLOWED_PHRASES:
            plen = len(phrase)
            if i + plen <= n and tuple(words[i : i + plen]) == phrase:
                has_substantive = True
                i += plen
                matched_phrase = True
                break
        if matched_phrase:
            continue
        w = words[i]
        if w in PROSE_HEADING_WORDS:
            has_substantive = True
        elif w not in PROSE_CONNECTOR_WORDS:
            return False
        i += 1
    return has_substantive


def _is_prose_marker(line: str, chosen_path: str, is_heading: bool) -> bool:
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

    bt_paths = []
    for m in re.finditer(r"`([^`]+)`", stripped):
        cand = m.group(1).strip()
        if _score_filepath_candidate(cand, has_file_keyword=False) is not None:
            bt_paths.append(_canonical_block_key(cand))
    if len(set(bt_paths)) > 1:
        return True

    work = stripped
    m_trail = re.search(r"\s+\*{0,2}\(([^)]*)\)\*{0,3}\s*:?\s*$", work)
    if m_trail is None:
        m_trail = re.search(r"\*{1,2}\(([^)]*)\)\*{0,3}\s*:?\s*$", work)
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

    if is_heading:
        after_trimmed = re.sub(r"^[*_`\"'\s]+", "", after_raw)
        has_desc_separator = bool(re.match(r"^(?:—|–|-|:|\||/|\()", after_trimmed))
        if has_desc_separator and not (set(after_words) & SNIPPET_PAREN_WORDS):
            return False

    return True


def _is_valid_file_marker_line(line: str) -> bool:
    if len(line) > 400:
        return False
    is_heading = bool(_HEADING_RE.match(line))
    is_label = bool(_LABEL_RE.match(line))
    if not (is_heading or is_label):
        return False
    fpath, _ = extract_filepath_from_line(line)
    return bool(fpath and not _is_prose_marker(line, fpath, is_heading=is_heading))


def _has_later_outer_close(
    lines: List[str],
    cur_idx: int,
    close_re: re.Pattern,
    fence_open_re: re.Pattern,
    fence_char: str,
    fence_len: int,
    open_indent_len: int,
    embedded_depth: int,
    code_state: Optional[Tuple[Tuple, ...]],
    lang_family: str,
) -> bool:
    """
    Verify via lookahead whether a candidate closing fence at `cur_idx` is embedded
    inside code (nested snippet(s) or a multiline literal/comment/verbatim environment)
    with a real outer closing fence appearing later before any new file section opens.
    """
    depth = max(0, embedded_depth - 1) if embedded_depth > 0 else 0
    st = code_state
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

        if st is not None:
            if is_tagged_open:
                depth += 1
            elif is_close:
                if depth > 0:
                    depth -= 1
                elif saw_file_marker:
                    return False
            elif depth == 0 and _is_valid_file_marker_line(ln):
                saw_file_marker = True

            if lang_family != "none":
                prev_st = st
                st = _advance_code_state(ln, st, lang_family)
                if prev_st is not None and st is None:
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


def _emit_block(
    blocks: List[FileBlock],
    pending_path: Optional[str],
    pending_status: str,
    pending_line: int,
    fence_info_path: Optional[str],
    fence_open_line: int,
    fence_lang: str,
    code_lines: List[str],
    open_indent_len: int,
    allow_comment_fallback: bool,
    truncated: bool,
) -> bool:
    """
    Resolve the target path for a finished code fence (fence metadata -> heading/label ->
    header comment) and append a FileBlock if valid. Returns True if it consumed `pending_path`.
    """
    dedented = _dedent_fence_lines(code_lines, open_indent_len)
    code_text = ("\n".join(dedented) + "\n") if dedented else ""

    if fence_info_path and not _is_incompatible_fence_lang(fence_info_path, fence_lang):
        same_as_pending = bool(
            pending_path
            and _canonical_block_key(pending_path) == _canonical_block_key(fence_info_path)
        )
        blocks.append(
            FileBlock(
                raw_path=fence_info_path,
                status_hint=pending_status if same_as_pending else "",
                code=code_text,
                language=fence_lang,
                line_no=pending_line if same_as_pending else fence_open_line,
                truncated=truncated,
                source_kind="heading" if same_as_pending else "fence_info",
            )
        )
        return True

    if pending_path:
        blocks.append(
            FileBlock(
                raw_path=pending_path,
                status_hint=pending_status,
                code=code_text,
                language=fence_lang,
                line_no=pending_line,
                truncated=truncated,
                source_kind="heading",
            )
        )
        return True

    if allow_comment_fallback and dedented:
        cpath, chint, offset = _extract_path_from_code_comment(dedented, fence_lang)
        if cpath:
            blocks.append(
                FileBlock(
                    raw_path=cpath,
                    status_hint=chint,
                    code=code_text,
                    language=fence_lang,
                    line_no=fence_open_line + 1 + offset,
                    truncated=truncated,
                    source_kind="comment",
                )
            )
    return False


def parse_markdown_raw(doc_path: Path) -> List[FileBlock]:
    """
    Parse all file blocks from a .md or .txt file without deduplicating repeated paths.
    Supports headings/labels, fence info metadata, and first-line header comments.
    """
    blocks: List[FileBlock] = []
    pending_path: Optional[str] = None
    pending_status: str = ""
    pending_line: int = 0
    pending_from_heading: bool = False
    pending_after_skipped: bool = False
    lines_since_marker: int = 0
    allow_comment_fallback: bool = True

    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_lang = ""
    fence_open_line = 0
    fence_info_path: Optional[str] = None
    open_indent_len = 0
    skip_current_fence = False
    lang_family = "none"
    embedded_fence_depth = 0
    code_state: Optional[Tuple[Tuple, ...]] = None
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
                if not (fc == "`" and "`" in flang):
                    open_indent_len = len(indent_str.expandtabs(4))
                    fence_char = fc
                    fence_len = fl
                    fence_lang = flang
                    fence_open_line = i
                    fence_info_path = _extract_path_from_fence_info(flang)
                    effective_target = fence_info_path or pending_path
                    close_re = re.compile(
                        rf"^([ \t]*){re.escape(fence_char)}{{{fence_len},}}[ \t]*$"
                    )
                    skip_current_fence = bool(
                        effective_target
                        and _is_incompatible_fence_lang(effective_target, fence_lang)
                    )
                    lang_family = _detect_lang_family(fence_lang, effective_target)
                    embedded_fence_depth = 0
                    code_state = None
                    in_fence = True
                    code_lines = []
                    continue

            is_heading = bool(_HEADING_RE.match(line))
            is_label = len(line) <= 400 and bool(_LABEL_RE.match(line))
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
                    allow_comment_fallback = True
                else:
                    keep_pending, hint = _is_status_or_code_label(line)
                    if keep_pending and pending_path:
                        if hint and not pending_status:
                            pending_status = hint
                        lines_since_marker = 0
                        allow_comment_fallback = True
                    else:
                        pending_path = None
                        pending_status = ""
                        pending_from_heading = False
                        pending_after_skipped = False
                        lines_since_marker = 0
                        allow_comment_fallback = not _is_negative_section_label(line)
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
                    and (embedded_fence_depth > 0 or code_state is not None)
                    and _has_later_outer_close(
                        lines=lines,
                        cur_idx=i - 1,
                        close_re=close_re,
                        fence_open_re=_FENCE_OPEN_RE,
                        fence_char=fence_char,
                        fence_len=fence_len,
                        open_indent_len=open_indent_len,
                        embedded_depth=embedded_fence_depth,
                        code_state=code_state,
                        lang_family=lang_family,
                    )
                ):
                    if embedded_fence_depth > 0:
                        embedded_fence_depth -= 1
                    code_lines.append(line)
                    continue

                in_fence = False
                embedded_fence_depth = 0
                code_state = None
                if not skip_current_fence:
                    consumed_pending = _emit_block(
                        blocks=blocks,
                        pending_path=pending_path,
                        pending_status=pending_status,
                        pending_line=pending_line,
                        fence_info_path=fence_info_path,
                        fence_open_line=fence_open_line,
                        fence_lang=fence_lang,
                        code_lines=code_lines,
                        open_indent_len=open_indent_len,
                        allow_comment_fallback=allow_comment_fallback,
                        truncated=False,
                    )
                    if consumed_pending:
                        pending_path = None
                        pending_status = ""
                        pending_from_heading = False
                        pending_after_skipped = False
                        lines_since_marker = 0
                        allow_comment_fallback = True
                elif pending_path:
                    pending_from_heading = False
                    pending_after_skipped = True
                    lines_since_marker = 0
                fence_info_path = None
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
                if lang_family != "none":
                    code_state = _advance_code_state(line, code_state, lang_family)
                code_lines.append(line)

    if (
        in_fence
        and not skip_current_fence
        and (pending_path or fence_info_path or allow_comment_fallback)
        and any(ln.strip() for ln in code_lines)
    ):
        _emit_block(
            blocks=blocks,
            pending_path=pending_path,
            pending_status=pending_status,
            pending_line=pending_line,
            fence_info_path=fence_info_path,
            fence_open_line=fence_open_line,
            fence_lang=fence_lang,
            code_lines=code_lines,
            open_indent_len=open_indent_len,
            allow_comment_fallback=allow_comment_fallback,
            truncated=True,
        )

    return blocks


def dedupe_blocks(
    blocks: List[FileBlock], keep: str = "last"
) -> Tuple[List[FileBlock], List[Tuple[str, List[int]]]]:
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
    return dedupe_blocks(parse_markdown_raw(doc_path), keep=keep)


# ---------------------------------------------------------------------------
# Lightweight Stdlib Multi-Language Syntax Validators (Warnings Only)
# ---------------------------------------------------------------------------

def _strip_jsonc(text: str) -> str:
    """Strip `//` and `/* */` comments and trailing commas from JSONC while keeping line numbers."""
    out: List[str] = []
    i = 0
    n = len(text)
    in_str = False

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

    stage1 = "".join(out)
    out2: List[str] = []
    i = 0
    n = len(stage1)
    in_str = False
    while i < n:
        ch = stage1[i]
        if in_str:
            out2.append(ch)
            if ch == "\\" and i + 1 < n:
                out2.append(stage1[i + 1])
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
            while j < n and stage1[j] in (" ", "\t", "\r", "\n"):
                j += 1
            if j < n and stage1[j] in ("}", "]"):
                out2.append(" ")
                i += 1
                continue
        out2.append(ch)
        i += 1
    return "".join(out2)


def _is_jsonc_filename(rel_target: str) -> bool:
    norm = strip_dot_slash(rel_target.replace("\\", "/")).lower()
    base = norm.rsplit("/", 1)[-1]
    if base.endswith(".jsonc") or base in _JSONC_EXACT_NAMES:
        return True
    if base.startswith(("tsconfig.", "jsconfig.", ".eslintrc", ".prettierrc", ".babelrc")):
        return True
    if norm.startswith((".vscode/", ".devcontainer/")) and base.endswith(".json"):
        return True
    return False


def _validate_latex(code: str, ext: str) -> Optional[str]:
    is_class_or_sty = ext in {".sty", ".cls", ".dtx", ".ins", ".clo", ".fd", ".ldf", ".lco"}
    has_template_tags = ("{%" in code) or ("{{" in code)
    has_iffalse = bool(re.search(r"\\iffalse\b", code))

    env_stack: List[Tuple[str, int]] = []
    brace_stack: List[int] = []
    verbatim_env: Optional[str] = None
    saw_documentclass = False
    saw_begin_doc = False
    saw_end_doc = False

    for line_no, line in enumerate(code.splitlines(), start=1):
        i = 0
        n = len(line)
        while i < n:
            if verbatim_env is not None:
                m_end = _LATEX_END_RE.search(line, i)
                if not m_end:
                    break
                if m_end.group(1) == verbatim_env:
                    verbatim_env = None
                i = m_end.end()
                continue

            ch = line[i]
            if ch == "%":
                break
            if ch == "\\":
                if line.startswith("\\documentclass", i) and (i + 14 >= n or not line[i + 14].isalpha()):
                    saw_documentclass = True
                    i += 14
                    continue

                m_begin = _LATEX_BEGIN_RE.match(line, i)
                if m_begin:
                    env = m_begin.group(1)
                    if env == "document":
                        saw_begin_doc = True
                    if env in LATEX_VERBATIM_ENVS:
                        verbatim_env = env
                    elif not is_class_or_sty:
                        env_stack.append((env, line_no))
                    i = m_begin.end()
                    continue

                m_end = _LATEX_END_RE.match(line, i)
                if m_end:
                    env = m_end.group(1)
                    if env == "document":
                        saw_end_doc = True
                    if not is_class_or_sty and not has_iffalse:
                        if env_stack and env_stack[-1][0] == env:
                            env_stack.pop()
                        elif any(e == env for e, _ in env_stack):
                            return f"Mismatched \\end{{{env}}} at line {line_no} (expected \\end{{{env_stack[-1][0]}}})"
                        else:
                            return f"Unexpected \\end{{{env}}} at line {line_no}"
                    i = m_end.end()
                    continue

                if line.startswith("\\verb", i) and (i + 5 >= n or not line[i + 5].isalpha()):
                    j = i + 5
                    if j < n and line[j] == "*":
                        j += 1
                    if j < n:
                        delim = line[j]
                        end_d = line.find(delim, j + 1)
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
                        if line[j] == "{":
                            i = _skip_latex_braced_arg(line, j)
                        else:
                            delim = line[j]
                            end_d = line.find(delim, j + 1)
                            i = (end_d + 1) if end_d != -1 else n
                        continue

                if (line.startswith("\\url", i) and (i + 4 >= n or not line[i + 4].isalpha())) or (
                    line.startswith("\\href", i) and (i + 5 >= n or not line[i + 5].isalpha())
                ):
                    cmd_len = 4 if line.startswith("\\url", i) else 5
                    j = i + cmd_len
                    while j < n and line[j] in (" ", "\t"):
                        j += 1
                    if j < n and line[j] == "{":
                        i = _skip_latex_braced_arg(line, j)
                        continue

                i += 2
                continue

            if not has_template_tags and not has_iffalse:
                if ch == "{":
                    brace_stack.append(line_no)
                elif ch == "}":
                    if not brace_stack:
                        return f"Unexpected '}}' at line {line_no}"
                    brace_stack.pop()
            i += 1

    if verbatim_env is not None:
        return f"Unclosed \\begin{{{verbatim_env}}}"
    if not has_template_tags and not has_iffalse and brace_stack:
        return f"Unclosed '{{' from line {brace_stack[-1]}"
    if not is_class_or_sty and not has_iffalse and env_stack:
        env, ln = env_stack[-1]
        return f"Unclosed \\begin{{{env}}} from line {ln}"
    if not is_class_or_sty and not has_iffalse and saw_documentclass and saw_begin_doc and not saw_end_doc:
        return "Missing \\end{document}"
    return None


def _validate_bibtex(code: str) -> Optional[str]:
    brace_stack: List[int] = []
    for line_no, line in enumerate(code.splitlines(), start=1):
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if not brace_stack and ch == "%":
                break
            if ch == "\\":
                i += 2
                continue
            if ch == "{":
                brace_stack.append(line_no)
            elif ch == "}":
                if not brace_stack:
                    return f"Unexpected '}}' at line {line_no}"
                brace_stack.pop()
            i += 1
    if brace_stack:
        return f"Unclosed '{{' from line {brace_stack[-1]}"
    return None


def _validate_html(code: str) -> Optional[str]:
    in_comment = False
    open_raw_tag: Optional[str] = None
    i = 0
    n = len(code)
    lower = code.lower()
    while i < n:
        if in_comment:
            end_c = lower.find("-->", i)
            if end_c == -1:
                return "Unclosed HTML comment '<!--'"
            in_comment = False
            i = end_c + 3
            continue
        if open_raw_tag is not None:
            close_pat = f"</{open_raw_tag}"
            end_t = lower.find(close_pat, i)
            if end_t == -1:
                return f"Unclosed <{open_raw_tag}> tag"
            gt = lower.find(">", end_t + len(close_pat))
            open_raw_tag = None
            i = (gt + 1) if gt != -1 else n
            continue
        if lower.startswith("<!--", i):
            in_comment = True
            i += 4
            continue
        if lower.startswith("<script", i) and (i + 7 >= n or lower[i + 7] in " \t\r\n/>"):
            gt = lower.find(">", i + 7)
            if gt == -1:
                return "Unclosed <script> tag"
            if lower[gt - 1] != "/":
                open_raw_tag = "script"
            i = gt + 1
            continue
        if lower.startswith("<style", i) and (i + 6 >= n or lower[i + 6] in " \t\r\n/>"):
            gt = lower.find(">", i + 6)
            if gt == -1:
                return "Unclosed <style> tag"
            if lower[gt - 1] != "/":
                open_raw_tag = "style"
            i = gt + 1
            continue
        i += 1
    return None


def validate_block_syntax(code: str, rel_target: str, language: str) -> str:
    """
    Perform fast, stdlib-only syntax/structure checks and return a warning string
    (or "" when clean or unsupported). Warnings never block writing files.
    """
    if not code.strip():
        return ""
    ext = _ext_from_path(rel_target)

    # Python
    if ext in {".py", ".pyw", ".pyi"}:
        try:
            ast.parse(code, filename=rel_target)
        except SyntaxError as exc:
            ln = f"line {exc.lineno}: " if exc.lineno else ""
            return f"Python syntax ({ln}{exc.msg})"
        return ""

    # JSON / JSONC / Jupyter Notebook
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

    # TOML (Python 3.11+)
    if ext == ".toml" and tomllib is not None:
        try:
            tomllib.loads(code)
        except Exception as exc:
            return f"TOML error: {exc}"
        return ""

    # Strict XML formats (skip template markers & ENTITY declarations)
    if ext in {
        ".xml", ".svg", ".xsd", ".xsl", ".xslt", ".plist",
        ".csproj", ".vbproj", ".fsproj", ".props", ".targets",
        ".nuspec", ".resx", ".xaml", ".axaml", ".fxml",
    }:
        if any(tok in code for tok in ("{%", "{{", "<%", "<?php", "<!ENTITY")):
            return ""
        try:
            ET.fromstring(code)
        except ET.ParseError as exc:
            return f"XML error: {exc}"
        return ""

    # LaTeX / BibTeX
    if ext in {".tex", ".ltx", ".sty", ".cls", ".dtx", ".ins", ".clo", ".fd", ".ldf", ".lco"}:
        warn = _validate_latex(code, ext)
        return warn or ""
    if ext == ".bib":
        warn = _validate_bibtex(code)
        return warn or ""

    # HTML
    if ext in {".html", ".htm"}:
        warn = _validate_html(code)
        return warn or ""

    # Pure C-family / JS / TS / CSS / Go / Rust / Java / Zig bracket & multiline-literal check
    strict_bracket_family: Dict[str, str] = {
        ".js": "js", ".mjs": "js", ".cjs": "js",
        ".ts": "js", ".mts": "js", ".cts": "js",
        ".css": "css_plain", ".scss": "css", ".less": "css",
        ".go": "go", ".rs": "rust", ".java": "jvm_tquote", ".zig": "css",
    }
    preproc_family: Dict[str, str] = {
        ".c": "c_cpp", ".h": "c_cpp", ".cpp": "c_cpp", ".hpp": "c_cpp",
        ".cc": "c_cpp", ".hh": "c_cpp", ".cxx": "c_cpp", ".hxx": "c_cpp",
        ".cs": "csharp", ".csx": "csharp",
    }
    comment_only_family: Dict[str, str] = {
        ".kt": "jvm_tquote", ".kts": "jvm_tquote", ".scala": "jvm_tquote",
        ".swift": "jvm_tquote", ".dart": "jvm_tquote",
    }

    family = strict_bracket_family.get(ext)
    check_brackets = family is not None
    if family is None and ext in preproc_family:
        family = preproc_family[ext]
        check_brackets = not bool(
            re.search(r"^\s*#\s*(?:if|ifdef|ifndef|elif|else)\b", code, re.MULTILINE)
        )
    if family is None and ext in comment_only_family:
        family = comment_only_family[ext]
        check_brackets = False

    if family is not None:
        state: Optional[Tuple[Tuple, ...]] = None
        bstack: Optional[List[Tuple[str, int]]] = [] if check_brackets else None
        for ln_no, ln in enumerate(code.splitlines(), start=1):
            state, err = _advance_cstyle_state(ln, state, family, bstack, ln_no)
            if err:
                return err
        if state:
            kind = state[-1][0]
            if kind == "BLOCK_COMMENT":
                return "Unclosed block comment '/*'"
            if kind in {"TMPL", "GO_RAW", "RAW_RUST", "RAW_CPP", "RAW_CSHARP", "VERBATIM_CS", "TQUOTE"}:
                return "Unclosed multiline string/template literal"
        if bstack:
            open_ch, open_ln = bstack[-1]
            return f"Unclosed '{open_ch}' from line {open_ln}"

    return ""


# ---------------------------------------------------------------------------
# Project Structure Scanning, Ecosystem Detection & Smart Path Resolution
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


def _is_ignored_dir(dirname: str, parent_path: Optional[Path] = None) -> bool:
    if dirname in IGNORED_DIRS:
        return True
    low = dirname.lower()
    if low.endswith(".egg-info") or low.startswith(("_minted-", ".minted-")):
        return True
    if dirname == "env":
        if parent_path is None:
            return True
        env_p = parent_path / dirname
        return (
            (env_p / "pyvenv.cfg").is_file()
            or (env_p / "bin" / "python").exists()
            or (env_p / "Scripts" / "python.exe").exists()
        )
    if dirname == "target" and parent_path is not None:
        return any((parent_path / m).is_file() for m in _JVM_RUST_MARKERS)
    return False


def scan_project_tree(root: Path) -> Tuple[List[Path], List[Path]]:
    """Return (relative_file_paths, relative_dir_paths) under `root`."""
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


def summarize_project_dir(root: Path, max_files: int = 5000) -> Tuple[List[str], int, int, bool]:
    """
    Fast multi-ecosystem inspector returning `(ecosystems, src_count, total_count, capped)`.
    """
    found: Set[str] = set()
    src_count = 0
    total_count = 0
    capped = False
    ext_counts: Counter = Counter()

    try:
        top_entries = list(root.iterdir())
    except OSError:
        return [], 0, 0, False

    def _check_markers(names: Set[str], low_names: Set[str]) -> None:
        if low_names & {"pyproject.toml", "requirements.txt", "setup.py", "setup.cfg", "pipfile", "poetry.lock", "uv.lock", "environment.yml", "conda.yaml", ".python-version"}:
            found.add("Python")
        if low_names & {"package.json", "tsconfig.json", "jsconfig.json", "pnpm-lock.yaml", "yarn.lock", "package-lock.json", "bun.lock", "bun.lockb", "angular.json"}:
            found.add("JS/TS")
        elif any(n.startswith(("vite.config.", "next.config.", "nuxt.config.", "svelte.config.", "astro.config.")) for n in low_names):
            found.add("JS/TS")
        if low_names & {"latexmkrc", ".latexmkrc", ".chktexrc"}:
            found.add("LaTeX")
        if "cargo.toml" in low_names:
            found.add("Rust")
        if low_names & {"go.mod", "go.work"}:
            found.add("Go")
        if low_names & {"pom.xml", "build.gradle", "build.gradle.kts", "build.sbt"}:
            found.add("Java/JVM")
        if low_names & {"cmakelists.txt", "meson.build", "conanfile.txt", "conanfile.py"}:
            found.add("C/C++")
        if any(n.endswith((".sln", ".slnx", ".csproj", ".fsproj", ".vbproj")) for n in low_names):
            found.add(".NET")
        if low_names & {"gemfile", "rakefile"} or any(n.endswith(".gemspec") for n in low_names):
            found.add("Ruby")
        if "composer.json" in low_names:
            found.add("PHP")
        if low_names & {"package.swift", "podfile"} or any(n.endswith((".xcodeproj", ".xcworkspace")) for n in low_names):
            found.add("Swift")
        if "pubspec.yaml" in low_names:
            found.add("Dart/Flutter")
        if "mix.exs" in low_names:
            found.add("Elixir")
        if "build.zig" in low_names:
            found.add("Zig")
        if "DESCRIPTION" in names:
            found.add("R")
        if "Project.toml" in names:
            found.add("Julia")
        if any(n.endswith(".tf") for n in low_names):
            found.add("Terraform")

    top_names = {p.name for p in top_entries}
    _check_markers(top_names, {n.lower() for n in top_names})

    for dirpath, dirnames, filenames in os.walk(root):
        dp = Path(dirpath)
        dirnames[:] = [
            d for d in sorted(dirnames)
            if not _is_ignored_dir(d, dp) and not d.startswith(".")
        ]
        if dp != root and len(dp.relative_to(root).parts) == 1:
            sub_names = set(filenames)
            _check_markers(sub_names, {n.lower() for n in sub_names})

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

    # Extension-based fallback/supplemental detection
    if ext_counts[".py"] + ext_counts[".pyw"] + ext_counts[".ipynb"] >= 1 and "Python" not in found:
        found.add("Python")
    if ext_counts[".js"] + ext_counts[".jsx"] + ext_counts[".ts"] + ext_counts[".tsx"] + ext_counts[".vue"] + ext_counts[".svelte"] + ext_counts[".astro"] >= 1 and "JS/TS" not in found:
        found.add("JS/TS")
    if ext_counts[".tex"] + ext_counts[".ltx"] + ext_counts[".cls"] + ext_counts[".sty"] >= 1 and "LaTeX" not in found:
        found.add("LaTeX")
    if ext_counts[".rs"] >= 1 and "Rust" not in found:
        found.add("Rust")
    if ext_counts[".go"] >= 1 and "Go" not in found:
        found.add("Go")
    if ext_counts[".c"] + ext_counts[".cpp"] + ext_counts[".cc"] + ext_counts[".hpp"] >= 1 and "C/C++" not in found:
        found.add("C/C++")
    if ext_counts[".java"] + ext_counts[".kt"] + ext_counts[".scala"] >= 1 and "Java/JVM" not in found:
        found.add("Java/JVM")
    if ext_counts[".cs"] >= 1 and ".NET" not in found:
        found.add(".NET")
    if ext_counts[".rb"] >= 1 and "Ruby" not in found:
        found.add("Ruby")
    if ext_counts[".php"] >= 1 and "PHP" not in found:
        found.add("PHP")
    if ext_counts[".swift"] >= 1 and "Swift" not in found:
        found.add("Swift")
    if ext_counts[".dart"] >= 1 and "Dart/Flutter" not in found:
        found.add("Dart/Flutter")
    if ext_counts[".html"] + ext_counts[".css"] >= 1 and not found:
        found.add("Web")

    priority = [
        "Python", "JS/TS", "LaTeX", "Rust", "Go", "Java/JVM", "C/C++",
        ".NET", "Ruby", "PHP", "Swift", "Dart/Flutter", "Elixir", "Zig",
        "R", "Julia", "Terraform", "Web",
    ]
    ordered = [e for e in priority if e in found]
    return ordered, src_count, total_count, capped


def format_project_summary(root: Path) -> str:
    ecosystems, src_count, total_count, capped = summarize_project_dir(root)
    plus = "+" if capped else ""
    if ecosystems and src_count:
        eco_str = ", ".join(ecosystems[:2]) + (" +more" if len(ecosystems) > 2 else "")
        return f"({eco_str}, {src_count}{plus} src)"
    if ecosystems:
        eco_str = ", ".join(ecosystems[:2])
        return f"({eco_str}, {total_count}{plus} files)"
    if total_count:
        return f"({total_count}{plus} files)"
    return "(empty directory)"


def _find_main_tex(base_dir: Path, changed_rels: List[str]) -> Optional[Tuple[Path, str]]:
    """Locate the main `.tex` document containing `\\documentclass`."""
    candidates: List[Path] = []
    seen: Set[Path] = set()

    for rel in changed_rels:
        if rel.lower().endswith(".tex"):
            p = base_dir / rel
            if p.is_file() and p not in seen:
                seen.add(p)
                candidates.append(p)

    preferred_names = ("main.tex", "paper.tex", "thesis.tex", "dissertation.tex", "report.tex", "article.tex", "book.tex")
    for name in preferred_names:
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


def suggest_verify_commands(
    project_root: Path,
    applied_rels: List[str],
    forced_subroot: Optional[str] = None,
) -> List[str]:
    """Return up to 4 safe, read-only suggested verification commands for the updated project."""
    bases: List[Tuple[str, Path]] = []
    if forced_subroot:
        sub_p = project_root / forced_subroot
        if sub_p.is_dir():
            bases.append((forced_subroot, sub_p))
    bases.append(("", project_root))

    changed_exts = {_ext_from_path(r) for r in applied_rels}
    changed_names = {strip_dot_slash(r.replace("\\", "/")).rsplit("/", 1)[-1].lower() for r in applied_rels}

    prioritized: List[Tuple[int, str]] = []
    seen_cmds: Set[str] = set()

    def _add(prio: int, prefix: str, cmd: str) -> None:
        full = f"cd {prefix} && {cmd}" if prefix else cmd
        if full not in seen_cmds:
            seen_cmds.add(full)
            prioritized.append((prio, full))

    for prefix, base in bases:
        # JS / TS
        pkg_json = base / "package.json"
        if pkg_json.is_file():
            js_prio = 1 if (changed_exts & {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro", ".css", ".scss"} or "package.json" in changed_names) else 5
            if (base / "pnpm-lock.yaml").is_file():
                pm = "pnpm"
            elif (base / "yarn.lock").is_file():
                pm = "yarn"
            elif (base / "bun.lock").is_file() or (base / "bun.lockb").is_file():
                pm = "bun"
            else:
                pm = "npm"
            run_pfx = f"{pm} run" if pm in {"npm", "bun"} else pm
            if "package.json" in changed_names:
                _add(js_prio, prefix, f"{pm} install")
            try:
                data = json.loads(pkg_json.read_text(encoding="utf-8-sig", errors="replace"))
                scripts = data.get("scripts", {}) if isinstance(data, dict) else {}
                if isinstance(scripts, dict):
                    for key in ("typecheck", "build", "lint", "test"):
                        if key in scripts:
                            _add(js_prio, prefix, f"{run_pfx} {key}")
            except Exception:
                pass

        # Python
        has_py_cfg = any(
            (base / m).exists()
            for m in ("pyproject.toml", "pytest.ini", "setup.py", "requirements.txt", "conftest.py")
        )
        if has_py_cfg or (changed_exts & {".py", ".pyi"}):
            py_prio = 1 if (changed_exts & {".py", ".pyw", ".pyi"} or "pyproject.toml" in changed_names) else 5
            pyproject_txt = ""
            pp = base / "pyproject.toml"
            if pp.is_file():
                try:
                    pyproject_txt = pp.read_text(encoding="utf-8-sig", errors="replace")
                except OSError:
                    pass
            if (base / "pytest.ini").is_file() or (base / "conftest.py").is_file() or (base / "tests").is_dir() or "[tool.pytest" in pyproject_txt:
                _add(py_prio, prefix, "pytest")
            if "[tool.ruff" in pyproject_txt or (base / "ruff.toml").is_file():
                _add(py_prio + 1, prefix, "ruff check .")

        # LaTeX
        if (changed_exts & {".tex", ".ltx", ".bib", ".cls", ".sty"}) or (base / ".latexmkrc").is_file() or (base / "latexmkrc").is_file():
            tex_prio = 0 if (changed_exts & {".tex", ".ltx", ".bib", ".cls", ".sty"}) else 6
            rel_subset = (
                [r[len(prefix) + 1 :] for r in applied_rels if r.startswith(prefix + "/")]
                if prefix
                else applied_rels
            )
            found_tex = _find_main_tex(base, rel_subset)
            if found_tex is not None:
                tex_path, tex_head = found_tex
                tex_name = tex_path.name
                if (base / ".latexmkrc").is_file() or (base / "latexmkrc").is_file():
                    _add(tex_prio, prefix, f"latexmk {tex_name}")
                elif "fontspec" in tex_head:
                    _add(tex_prio, prefix, f"latexmk -lualatex {tex_name}")
                else:
                    _add(tex_prio, prefix, f"latexmk -pdf {tex_name}")
                if "biblatex" in tex_head or "\\addbibresource" in tex_head:
                    _add(tex_prio + 2, prefix, f"biber {tex_path.stem}")
                elif "\\bibliography{" in tex_head:
                    _add(tex_prio + 2, prefix, f"bibtex {tex_path.stem}")

        # Rust
        if (base / "Cargo.toml").is_file():
            rs_prio = 1 if (".rs" in changed_exts or "cargo.toml" in changed_names) else 6
            _add(rs_prio, prefix, "cargo check")
            _add(rs_prio + 1, prefix, "cargo test")

        # Go
        if (base / "go.mod").is_file():
            go_prio = 1 if (".go" in changed_exts or "go.mod" in changed_names) else 6
            _add(go_prio, prefix, "go test ./...")

        # C / C++
        if (base / "CMakeLists.txt").is_file():
            c_prio = 1 if (changed_exts & {".c", ".h", ".cpp", ".hpp", ".cc", ".cxx"} or "cmakelists.txt" in changed_names) else 7
            _add(c_prio, prefix, "cmake --build build")
        elif (base / "Makefile").is_file() and not prioritized:
            _add(6, prefix, "make")

        # .NET
        if any(base.glob("*.sln")) or any(base.glob("*.csproj")):
            cs_prio = 1 if (changed_exts & {".cs", ".fs", ".csproj", ".sln"}) else 7
            _add(cs_prio, prefix, "dotnet build")

        # Java / Kotlin
        if (base / "pom.xml").is_file():
            j_prio = 1 if (changed_exts & {".java", ".kt"} or "pom.xml" in changed_names) else 7
            _add(j_prio, prefix, "mvn test")
        elif (base / "gradlew").is_file():
            j_prio = 1 if (changed_exts & {".java", ".kt", ".kts"}) else 7
            _add(j_prio, prefix, "./gradlew build")

        # Ruby / PHP / Dart / Elixir / Zig
        if (base / "Gemfile").is_file():
            rb_prio = 1 if (".rb" in changed_exts or "gemfile" in changed_names) else 7
            _add(rb_prio, prefix, "bundle exec rspec" if (base / "spec").is_dir() else "bundle exec rake")
        if (base / "composer.json").is_file():
            php_prio = 1 if (".php" in changed_exts or "composer.json" in changed_names) else 7
            _add(php_prio, prefix, "composer test")
        if (base / "pubspec.yaml").is_file():
            d_prio = 1 if (".dart" in changed_exts or "pubspec.yaml" in changed_names) else 7
            try:
                pub_txt = (base / "pubspec.yaml").read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                pub_txt = ""
            _add(d_prio, prefix, "flutter analyze" if "flutter:" in pub_txt else "dart analyze")
        if (base / "mix.exs").is_file():
            _add(1 if (changed_exts & {".ex", ".exs"}) else 7, prefix, "mix test")
        if (base / "build.zig").is_file():
            _add(1 if ".zig" in changed_exts else 7, prefix, "zig build test")

    prioritized.sort(key=lambda item: item[0])
    return [cmd for _, cmd in prioritized[:4]]


def _clean_rel_parts(raw_path: str) -> str:
    p = strip_dot_slash(raw_path.replace("\\", "/")).lstrip("/")
    parts = [part for part in p.split("/") if part not in ("", ".")]
    if ".." in parts:
        raise ValueError(f"Unsafe relative path with '..': {raw_path}")
    return "/".join(parts)


def _should_strip_wrapper_prefix(blocks: List[FileBlock], project_root: Path) -> bool:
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


def _is_root_config_or_top_dir(norm: str, dominant_prefix: str) -> bool:
    """
    Prevent auto-inferred subroots (like `src/`, `src/pkg/`, `chapters/`) from burying
    newly created root configs (`package.json`, `pyproject.toml`, `Dockerfile`, `.latexmkrc`,
    `.github/workflows/ci.yml`, `main.tex`, `tests/...`, `scripts/...`, etc.).
    """
    low_norm = norm.lower()
    if "/" in low_norm:
        top = low_norm.split("/", 1)[0]
        if top in _ROOT_ONLY_TOP_DIRS:
            return True
        return False

    if low_norm in _ROOT_CONFIG_EXACT_CI or low_norm.startswith(_ROOT_CONFIG_PREFIXES_CI):
        return True

    dom_leaf = dominant_prefix.lower().rsplit("/", 1)[-1]
    if dom_leaf in _LATEX_SECTION_SUBROOTS and low_norm in _LATEX_ROOT_DOC_NAMES:
        return True
    return False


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
    target.relative_to(root_resolved)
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


def _is_file_unchanged(target_path: Path, new_code: str) -> bool:
    if not target_path.is_file():
        return False
    try:
        raw = target_path.read_bytes()
        disk_text = raw.decode("utf-8-sig", errors="strict")
    except (OSError, UnicodeDecodeError):
        return False
    disk_norm = disk_text.replace("\r\n", "\n").replace("\r", "\n")
    new_norm = new_code.replace("\r\n", "\n").replace("\r", "\n")
    return disk_norm == new_norm


def _make_plan(
    block: FileBlock,
    target_path: Path,
    rel_target: str,
    action: str,
    reason: str,
    ambiguous_matches: Tuple[str, ...] = (),
    include_unchanged: bool = False,
) -> PlannedChange:
    src_note = ""
    if block.source_kind == "fence_info":
        src_note = " [fence meta]"
    elif block.source_kind == "comment":
        src_note = " [header comment]"

    included = True
    if action == "REPLACE" and _is_file_unchanged(target_path, block.code):
        action = "UNCHANGED"
        reason = "Identical to disk" + src_note
        included = include_unchanged
    else:
        reason = reason + src_note

    syntax_warning = validate_block_syntax(block.code, rel_target, block.language)
    return PlannedChange(
        block=block,
        target_path=target_path,
        rel_target=rel_target,
        action=action,
        reason=reason,
        ambiguous_matches=ambiguous_matches,
        syntax_warning=syntax_warning,
        included=included,
    )


def resolve_changes(
    blocks: List[FileBlock],
    project_root: Path,
    use_smart_mapping: bool = True,
    keep_duplicates: str = "last",
    forced_subroot: Optional[str] = None,
    include_unchanged: bool = False,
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
            prefixed_file_exists = (project_root / prefixed).is_file()
            nested_dup_root = project_root / clean_forced / clean_forced
            prefixed_parent = Path(prefixed).parent.as_posix()
            norm_parent = Path(norm).parent.as_posix()

            # Preserve root files & sibling workspace files that don't exist inside `clean_forced/`
            if not prefixed_file_exists and direct_target.is_file():
                plans.append(
                    _make_plan(
                        b, direct_target, norm, "REPLACE", "Exact path match at root",
                        include_unchanged=include_unchanged,
                    )
                )
                continue

            if (
                norm.startswith(clean_forced + "/")
                and not prefixed_file_exists
                and not (prefixed_parent != "." and (project_root / prefixed_parent).is_dir())
                and not nested_dup_root.is_dir()
            ):
                candidate_rel = norm
            elif (
                not prefixed_file_exists
                and norm_parent != "."
                and (project_root / norm_parent).is_dir()
                and not (prefixed_parent != "." and (project_root / prefixed_parent).is_dir())
            ):
                candidate_rel = norm
            else:
                candidate_rel = prefixed

            try:
                target_path = _safe_target(project_root, candidate_rel)
            except ValueError:
                continue
            action = "REPLACE" if target_path.is_file() else "CREATE"
            if candidate_rel == norm and not norm.startswith(clean_forced + "/"):
                reason = f"Matched existing dir ({norm_parent}/)"
            elif action == "REPLACE":
                reason = f"Selected subtree ({clean_forced}/)"
            else:
                reason = f"New file in subtree ({clean_forced}/)"
            plans.append(
                _make_plan(
                    b, target_path, candidate_rel, action, reason,
                    include_unchanged=include_unchanged,
                )
            )
            continue

        if direct_target.is_file():
            plans.append(
                _make_plan(
                    b, direct_target, norm, "REPLACE", "Exact path match",
                    include_unchanged=include_unchanged,
                )
            )
            continue

        if use_smart_mapping:
            matches = [ef for ef in existing_posix if ef == norm or ef.endswith("/" + norm)]
            if len(matches) == 1:
                matched_rel = matches[0]
                plans.append(
                    _make_plan(
                        b,
                        _safe_target(project_root, matched_rel),
                        matched_rel,
                        "REPLACE",
                        f"Matched existing ({matched_rel})",
                        include_unchanged=include_unchanged,
                    )
                )
                continue

            if len(matches) > 1:
                if dominant_prefix and f"{dominant_prefix}/{norm}" in matches:
                    matched_rel = f"{dominant_prefix}/{norm}"
                    plans.append(
                        _make_plan(
                            b,
                            _safe_target(project_root, matched_rel),
                            matched_rel,
                            "REPLACE",
                            f"Mapped to package root ({dominant_prefix}/)",
                            include_unchanged=include_unchanged,
                        )
                    )
                    continue

                plans.append(
                    _make_plan(
                        b,
                        direct_target,
                        norm,
                        "CREATE",
                        _format_ambiguous_reason(matches),
                        ambiguous_matches=tuple(matches),
                        include_unchanged=include_unchanged,
                    )
                )
                continue

            norm_parent = Path(norm).parent.as_posix()
            if dominant_prefix:
                dom_parent_ok = (
                    norm_parent == "."
                    or (project_root / dominant_prefix / norm_parent).is_dir()
                )
                if dom_parent_ok and not _is_root_config_or_top_dir(norm, dominant_prefix):
                    candidate_rel = f"{dominant_prefix}/{norm}"
                    candidate_path = _safe_target(project_root, candidate_rel)
                    action = "REPLACE" if candidate_path.is_file() else "CREATE"
                    plans.append(
                        _make_plan(
                            b,
                            candidate_path,
                            candidate_rel,
                            action,
                            f"Mapped to package root ({dominant_prefix}/)",
                            include_unchanged=include_unchanged,
                        )
                    )
                    continue

            if norm_parent != ".":
                if (project_root / norm_parent).is_dir():
                    plans.append(
                        _make_plan(
                            b, direct_target, norm, "CREATE",
                            f"Matched existing dir ({norm_parent}/)",
                            include_unchanged=include_unchanged,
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
                            _make_plan(
                                b,
                                _safe_target(project_root, candidate_rel),
                                candidate_rel,
                                "CREATE",
                                f"Matched parent tree ({top_matches[0]}/)",
                                include_unchanged=include_unchanged,
                            )
                        )
                        continue
                    if len(top_matches) > 1 and not dominant_prefix:
                        amb_dirs = [f"{ed}/..." for ed in top_matches]
                        plans.append(
                            _make_plan(
                                b, direct_target, norm, "CREATE",
                                _format_ambiguous_reason(amb_dirs),
                                ambiguous_matches=tuple(amb_dirs),
                                include_unchanged=include_unchanged,
                            )
                        )
                        continue
                elif len(dir_matches) == 1:
                    prefix = dir_matches[0][: len(dir_matches[0]) - len(norm_parent)].rstrip("/")
                    candidate_rel = f"{prefix}/{norm}" if prefix else norm
                    plans.append(
                        _make_plan(
                            b,
                            _safe_target(project_root, candidate_rel),
                            candidate_rel,
                            "CREATE",
                            f"Matched existing dir ({dir_matches[0]}/)",
                            include_unchanged=include_unchanged,
                        )
                    )
                    continue
                elif len(dir_matches) > 1 and not dominant_prefix:
                    amb_dirs = [f"{ed}/" for ed in dir_matches]
                    plans.append(
                        _make_plan(
                            b, direct_target, norm, "CREATE",
                            _format_ambiguous_reason(amb_dirs),
                            ambiguous_matches=tuple(amb_dirs),
                            include_unchanged=include_unchanged,
                        )
                    )
                    continue

            if dominant_prefix and not _is_root_config_or_top_dir(norm, dominant_prefix):
                candidate_rel = f"{dominant_prefix}/{norm}"
                candidate_path = _safe_target(project_root, candidate_rel)
                action = "REPLACE" if candidate_path.is_file() else "CREATE"
                plans.append(
                    _make_plan(
                        b,
                        candidate_path,
                        candidate_rel,
                        action,
                        f"Mapped to package root ({dominant_prefix}/)",
                        include_unchanged=include_unchanged,
                    )
                )
                continue

        plans.append(
            _make_plan(
                b, direct_target, norm, "CREATE", "New file at root",
                include_unchanged=include_unchanged,
            )
        )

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
# File Application, Backup & Restore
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
            dp = Path(dirpath)
            dirnames[:] = [d for d in sorted(dirnames) if not _is_ignored_dir(d, dp)]
            for fname in sorted(filenames):
                fp = dp / fname
                if (
                    fp.suffix.lower() in KNOWN_FILE_EXTS
                    and fp.suffix.lower() not in {".bat", ".cmd"}
                ):
                    _vote(fp)
                    if checked >= 10:
                        break
            if checked >= 10:
                break

    return "\r\n" if crlf_votes > lf_votes else "\n"


def _detect_target_write_format(
    target_path: Path, default_newline: str
) -> Tuple[str, str]:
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
    plans: List[PlannedChange],
    project_root: Path,
    create_backup: bool = True,
    source_doc: str = "",
) -> Tuple[int, int, int, Optional[Path], List[str], List[str]]:
    """
    Apply all `included` plans. Returns:
      `(replaced, created, skipped, backup_dir, errors, applied_rel_paths)`
    """
    to_apply = [p for p in plans if p.included]
    skipped = len(plans) - len(to_apply)
    replaced = 0
    created = 0
    errors: List[str] = []
    backed_up_rels: List[str] = []
    created_rels: List[str] = []
    applied_rels: List[str] = []

    if not to_apply:
        return 0, 0, skipped, None, [], []

    default_newline = _infer_project_default_newline(to_apply, project_root)

    backup_dir: Optional[Path] = None
    if create_backup:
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

    for p in to_apply:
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
                    backed_up_rels.append(p.rel_target)
                with p.target_path.open("w", encoding=write_enc, newline=write_nl) as f:
                    f.write(p.block.code)
                replaced += 1
            else:
                p.target_path.parent.mkdir(parents=True, exist_ok=True)
                with p.target_path.open("w", encoding=write_enc, newline=write_nl) as f:
                    f.write(p.block.code)
                if (
                    os.name != "nt"
                    and p.block.code.startswith("#!")
                    and p.target_path.suffix.lower() in {"", ".sh", ".bash", ".zsh", ".fish", ".py", ".rb", ".pl"}
                ):
                    try:
                        cur_mode = p.target_path.stat().st_mode
                        os.chmod(p.target_path, cur_mode | ((cur_mode & 0o444) >> 2))
                    except OSError:
                        pass
                created += 1
                created_rels.append(p.rel_target)
            applied_rels.append(p.rel_target)
        except Exception as exc:
            errors.append(f"{p.rel_target}: {exc}")

    if backup_dir is not None:
        manifest = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "source_doc": source_doc,
            "replaced": backed_up_rels,
            "created": created_rels,
        }
        try:
            (backup_dir / "_manifest.json").write_text(
                json.dumps(manifest, indent=2), encoding="utf-8"
            )
        except OSError as exc:
            errors.append(f"_manifest.json: {exc}")

    return replaced, created, skipped, backup_dir, errors, applied_rels


def list_backups(project_root: Path) -> List[Tuple[Path, Dict]]:
    backups_root = project_root / ".apply_backups"
    if not backups_root.is_dir():
        return []
    entries: List[Tuple[Path, Dict]] = []
    for child in sorted(backups_root.iterdir(), key=lambda p: p.name, reverse=True):
        if not child.is_dir():
            continue
        manifest_path = child / "_manifest.json"
        if manifest_path.is_file():
            try:
                raw = json.loads(manifest_path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    rep = [x for x in raw.get("replaced", []) if isinstance(x, str)]
                    cre = [x for x in raw.get("created", []) if isinstance(x, str)]
                    src = raw.get("source_doc", "") if isinstance(raw.get("source_doc"), str) else ""
                    cat = raw.get("created_at", child.name) if isinstance(raw.get("created_at"), str) else child.name
                    entries.append((child, {"created_at": cat, "source_doc": src, "replaced": rep, "created": cre}))
                    continue
            except Exception:
                pass
        # Legacy backup without _manifest.json
        rep_files: List[str] = []
        for dp, _, fns in os.walk(child):
            for fn in sorted(fns):
                if fn == "_manifest.json":
                    continue
                rel = (Path(dp) / fn).relative_to(child).as_posix()
                rep_files.append(rel)
        entries.append((child, {"created_at": child.name, "source_doc": "", "replaced": rep_files, "created": []}))
    return entries


def restore_backup(
    project_root: Path,
    backup_dir: Path,
    manifest: Dict,
    remove_created: bool = False,
) -> Tuple[int, int, List[str]]:
    restored = 0
    removed = 0
    errors: List[str] = []
    root_resolved = project_root.resolve()

    for rel in manifest.get("replaced", []):
        try:
            bak_file = _safe_target(backup_dir, rel)
            dest_file = _safe_target(project_root, rel)
            if not bak_file.is_file():
                errors.append(f"{rel}: backup copy missing")
                continue
            dest_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bak_file, dest_file)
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
                    parent = target.parent
                    while parent != root_resolved:
                        try:
                            parent.rmdir()
                            parent = parent.parent
                        except OSError:
                            break
            except Exception as exc:
                errors.append(f"remove {rel}: {exc}")

    return restored, removed, errors


def _gitignore_mentions_backups(project_root: Path) -> bool:
    gi = project_root / ".gitignore"
    if not gi.is_file():
        return False
    try:
        return ".apply_backups" in gi.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return False


# ---------------------------------------------------------------------------
# Discovery, Interactive Menus & Preview Screens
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
        if p.is_dir() and not _is_ignored_dir(p.name, cwd) and not p.name.startswith(".")
    ]


def _format_size(size_bytes: int) -> str:
    if size_bytes >= 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / 1024.0:.1f} KB"


def choose_restore_backup_flow(cwd: Path, cli_root: Optional[Path] = None) -> None:
    root: Optional[Path] = cli_root if (cli_root and cli_root.is_dir()) else None
    if root is None:
        dirs_with_bak = [
            d for d in [cwd, *find_candidate_project_dirs(cwd)]
            if (d / ".apply_backups").is_dir() and list_backups(d)
        ]
        if dirs_with_bak:
            opts: List[Tuple[str, str]] = []
            for d in dirs_with_bak:
                cnt = len(list_backups(d))
                lbl = "." if d == cwd else f"{d.name}/"
                opts.append((lbl, f"({cnt} backup snapshot(s))"))
            opts.append(("Enter / Paste custom project root path...", "(locate .apply_backups/)"))
            pick = interactive_menu(
                title="Restore Backup — Select Project Root",
                subtitle=f"Directory: {cwd}",
                options=opts,
            )
            if pick is None:
                return
            if pick < len(dirs_with_bak):
                root = dirs_with_bak[pick]
            else:
                root = prompt_path("Enter the project root containing .apply_backups/:", base_dir=cwd)
        else:
            root = choose_project_root(cwd, None)

    if root is None or not root.is_dir():
        return

    backups = list_backups(root)
    if not backups:
        clear_screen()
        print(f"{Color.YELLOW}No backups found in:{Color.RESET} {root / '.apply_backups'}")
        print(f"\n{Color.DIM}Press Enter or Esc/Q to return.{Color.RESET}")
        wait_for_enter_or_cancel()
        return

    opts = []
    for bdir, man in backups:
        parts = []
        if man["replaced"]:
            parts.append(f"{len(man['replaced'])} replaced")
        if man["created"]:
            parts.append(f"{len(man['created'])} created")
        src = f" from {man['source_doc']}" if man["source_doc"] else ""
        opts.append((bdir.name, f"({', '.join(parts) or 'empty'}{src})"))

    choice = interactive_menu(
        title="Select Backup Snapshot to Restore",
        subtitle=f"Project: {root}",
        options=opts,
        footer_hint="↑/↓ choose backup, Enter to restore, Esc/Q to cancel",
    )
    if choice is None:
        return

    bdir, man = backups[choice]
    clear_screen()
    print(f"{Color.CYAN}{Color.BOLD}Restore Backup: {bdir.name}{Color.RESET}")
    print(f"  Project Root : {root}")
    print(f"  Backed-up    : {len(man['replaced'])} file(s) will be restored")
    if man["created"]:
        print(f"  Newly created: {len(man['created'])} file(s) were created in this run")
    print()

    remove_created = False
    if man["created"]:
        remove_created = confirm_yes_no(
            f"Also DELETE the {len(man['created'])} newly created file(s) from that run?",
            default_yes=False,
        )

    if not confirm_yes_no("Proceed with restore?", default_yes=True):
        return

    restored, removed, errors = restore_backup(root, bdir, man, remove_created=remove_created)
    print(f"\n{Color.GREEN}{Color.BOLD}Restore complete.{Color.RESET}")
    print(f"  Files restored : {Color.YELLOW}{restored}{Color.RESET}")
    if remove_created:
        print(f"  Files removed  : {Color.RED}{removed}{Color.RESET}")
    if errors:
        print(f"\n{Color.RED}Errors ({len(errors)}):{Color.RESET}")
        for err in errors:
            print(f"  - {err}")
    print(f"\n{Color.DIM}Press Enter or Esc/Q to continue.{Color.RESET}")
    wait_for_enter_or_cancel()


def choose_markdown_file(
    cwd: Path,
) -> Optional[Tuple[str, Optional[Path], List[FileBlock]]]:
    """
    Returns `("DOC", doc_path, raw_blocks)`, `("RESTORE", None, [])`, or `None`.
    """
    docs = find_markdown_and_txt_files(cwd)
    if not docs:
        has_any_bak = any(
            (d / ".apply_backups").is_dir() and list_backups(d)
            for d in [cwd, *find_candidate_project_dirs(cwd)]
        )
        if has_any_bak:
            choice = interactive_menu(
                title="No .md / .txt Files Found",
                subtitle=f"Directory: {cwd}",
                options=[("↩ Restore a previous backup...", "(undo changes from .apply_backups/)")],
            )
            if choice == 0:
                return ("RESTORE", None, [])
            return None
        clear_screen()
        print(f"{Color.RED}No .md or .txt files found in:{Color.RESET} {cwd}")
        return None

    raw_cache: List[Optional[List[FileBlock]]] = []
    options: List[Tuple[str, str]] = []
    for p in docs:
        try:
            size_bytes = p.stat().st_size
        except OSError:
            size_bytes = 0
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

    restore_idx = len(options)
    options.append(("↩ Restore a previous backup...", "(undo changes from .apply_backups/)"))

    choice = interactive_menu(
        title="Select Markdown / Text File to Apply",
        subtitle=f"Directory: {cwd}",
        options=options,
    )
    if choice is None:
        return None
    if choice == restore_idx:
        return ("RESTORE", None, [])

    cached = raw_cache[choice]
    if cached is None:
        clear_screen()
        print(f"{Color.DIM}Scanning {docs[choice].name}...{Color.RESET}")
        raw_blocks = parse_markdown_raw(docs[choice])
    else:
        raw_blocks = cached
    return ("DOC", docs[choice], raw_blocks)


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
            options.append((f"{d.name}/", format_project_summary(d)))
            actions.append(("DIR", d))

        options.append((".", f"{format_project_summary(cwd)} [cwd]"))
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
    if hint == "NEW" and p.action in {"REPLACE", "UNCHANGED"}:
        return "md: NEW, exists"
    if hint == "UPDATED" and p.action == "CREATE":
        return "md: UPDATED, not found"
    return ""


def inspect_planned_file_screen(plan: PlannedChange) -> None:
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
        reserved = 10 + (1 if plan.block.truncated else 0) + (1 if plan.syntax_warning else 0)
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
        if plan.syntax_warning:
            print(
                f"  {Color.YELLOW}{truncate_text('Syntax Warn   : ' + plan.syntax_warning, term_w - 3)}{Color.RESET}"
            )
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
    idx = 0
    while True:
        options: List[Tuple[str, str]] = []
        for p in plans:
            lines_cnt = len(p.block.code.splitlines())
            if p.action == "REPLACE":
                tag = "[REPLACE]"
            elif p.action == "CREATE":
                tag = "[CREATE ]"
            else:
                tag = "[SAME   ]"
            flags = []
            if p.syntax_warning:
                flags.append("⚠ syntax")
            if p.block.truncated:
                flags.append("⚠ TRUNCATED")
            if not p.included:
                flags.append("skipped")
            extra = (", " + ", ".join(flags)) if flags else ""
            options.append((f"{tag} {p.rel_target}", f"({lines_cnt} lines, {p.reason}{extra})"))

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


def select_files_menu(plans: List[PlannedChange]) -> None:
    """Interactive checklist menu allowing users to include/exclude individual files."""
    if not plans:
        return
    flags = [p.included for p in plans]
    idx = 0
    scroll_offset = 0

    while True:
        term_size = shutil.get_terminal_size((100, 30))
        term_h = max(14, term_size.lines)
        term_w = max(50, term_size.columns)
        page_size = max(5, term_h - 11)

        if idx < scroll_offset:
            scroll_offset = idx
        elif idx >= scroll_offset + page_size:
            scroll_offset = idx - page_size + 1

        selected_cnt = sum(1 for f in flags if f)
        clear_screen()
        bar = "=" * min(term_w - 1, 86)
        print(f"{Color.CYAN}{Color.BOLD}{bar}{Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}  SELECT FILES TO APPLY ({selected_cnt}/{len(plans)} selected){Color.RESET}")
        print(f"{Color.CYAN}{Color.BOLD}{bar}{Color.RESET}\n")

        visible_end = min(len(plans), scroll_offset + page_size)
        if scroll_offset > 0:
            print(f"{Color.DIM}  ▲ ({scroll_offset} more above){Color.RESET}")

        max_line = max(24, term_w - 8)
        for i in range(scroll_offset, visible_end):
            p = plans[i]
            mark = f"{Color.GREEN}[x]{Color.RESET}" if flags[i] else f"{Color.DIM}[ ]{Color.RESET}"
            badge = (
                "[REPLACE]" if p.action == "REPLACE"
                else ("[CREATE ]" if p.action == "CREATE" else "[SAME   ]")
            )
            notes = []
            if p.syntax_warning:
                notes.append("⚠ syntax")
            if p.ambiguous_matches:
                notes.append("⚠ ambiguous")
            if p.block.truncated:
                notes.append("⚠ truncated")
            note_txt = f"  {Color.YELLOW}{' '.join(notes)}{Color.RESET}" if notes else ""
            raw_lbl = f"{badge} {p.rel_target}"
            lbl = truncate_text(raw_lbl, max_line - 6)
            pointer = f"{Color.GREEN}{Color.BOLD}❯{Color.RESET}" if i == idx else " "
            print(f"  {pointer} {mark} {lbl}{note_txt}")

        remaining = len(plans) - visible_end
        if remaining > 0:
            print(f"{Color.DIM}  ▼ ({remaining} more below){Color.RESET}")

        footer = "  Space: toggle, A: all changed, U: unchanged, V: inspect, Enter: save, Esc/Q: cancel"
        print(f"\n{Color.DIM}{truncate_text(footer, term_w - 1)}{Color.RESET}")

        key = read_key()
        if key == "UP":
            idx = (idx - 1) % len(plans)
        elif key == "DOWN":
            idx = (idx + 1) % len(plans)
        elif key == "HOME":
            idx = 0
        elif key == "END":
            idx = len(plans) - 1
        elif key == "PGUP":
            idx = max(0, idx - page_size)
        elif key == "PGDN":
            idx = min(len(plans) - 1, idx + page_size)
        elif key == " ":
            flags[idx] = not flags[idx]
        elif key.lower() == "a":
            changed_idxs = [i for i, p in enumerate(plans) if p.action != "UNCHANGED"]
            if changed_idxs:
                target_val = not all(flags[i] for i in changed_idxs)
                for i in changed_idxs:
                    flags[i] = target_val
        elif key.lower() == "u":
            same_idxs = [i for i, p in enumerate(plans) if p.action == "UNCHANGED"]
            if same_idxs:
                target_val = not all(flags[i] for i in same_idxs)
                for i in same_idxs:
                    flags[i] = target_val
        elif key.lower() == "v":
            inspect_planned_file_screen(plans[idx])
        elif key == "ENTER":
            for p, f in zip(plans, flags):
                p.included = f
            return
        elif key in ("ESC", "QUIT"):
            return


def _format_dup_warning(
    duplicates: List[Tuple[str, List[int]]],
    collisions: List[Tuple[str, List[str]]],
    keep_duplicates: str,
) -> str:
    parts: List[str] = []
    if duplicates:
        sample = ", ".join(
            f"{path} (L{'/'.join(str(ln) for ln in lns)})"
            for path, lns in duplicates[:3]
        )
        if len(duplicates) > 3:
            sample += f" +{len(duplicates) - 3} more"
        parts.append(f"{len(duplicates)} duplicate block(s) [kept {keep_duplicates}]: {sample}")
    if collisions:
        sample = ", ".join(f"{tgt} <- {' & '.join(srcs)}" for tgt, srcs in collisions[:2])
        if len(collisions) > 2:
            sample += f" +{len(collisions) - 2} more"
        parts.append(f"{len(collisions)} target collision(s) [kept {keep_duplicates}]: {sample}")
    return "; ".join(parts)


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
    Returns 'proceed', 'inspect', 'select_files', 'select_subroot', or 'back'.
    """
    scroll_offset = 0
    n_replace = sum(1 for p in plans if p.included and p.action in {"REPLACE", "UNCHANGED"})
    n_create = sum(1 for p in plans if p.included and p.action == "CREATE")
    n_same = sum(1 for p in plans if not p.included and p.action == "UNCHANGED")
    n_skip = sum(1 for p in plans if not p.included and p.action != "UNCHANGED")
    n_mismatch = sum(1 for p in plans if p.included and _hint_mismatch_note(p))
    n_syntax = sum(1 for p in plans if p.included and p.syntax_warning)
    n_truncated = sum(1 for p in plans if p.included and p.block.truncated)
    n_ambiguous = sum(1 for p in plans if p.included and p.ambiguous_matches)
    has_dup_warning = bool(duplicates or collisions)
    can_pick_subroot = bool(use_smart and (subroot_options or forced_subroot))

    ecosystems, _, _, _ = summarize_project_dir(project_root, max_files=1000)
    eco_label = ", ".join(ecosystems[:4]) if ecosystems else "Generic / Unknown"

    line_counts = [len(p.block.code.splitlines()) for p in plans]
    index_w = max(2, len(str(len(plans))))
    lines_w = max(4, max((len(str(c)) for c in line_counts), default=4))
    max_rel_len = max((display_width(p.rel_target) for p in plans), default=16)

    dup_warning_text = _format_dup_warning(duplicates, collisions, keep_duplicates)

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
            15
            + (1 if n_mismatch else 0)
            + (1 if n_syntax else 0)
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
        print(f"  Project Type  : {Color.BLUE}{truncate_text(eco_label, term_w - 20)}{Color.RESET}")

        mode_label = "Smart Tree Match" if use_smart else "Strict Relative Paths"
        if use_smart and forced_subroot:
            mode_label += f" (selected subtree: {forced_subroot}/)"
        elif use_smart and dominant_prefix:
            mode_label += f" (detected package root: {dominant_prefix}/)"
        print(f"  Path Mapping  : {Color.YELLOW}{truncate_text(mode_label, term_w - 20)}{Color.RESET}")

        sum_parts = [
            f"{Color.YELLOW}{n_replace} replace{Color.RESET}",
            f"{Color.GREEN}{n_create} new{Color.RESET}",
        ]
        if n_same:
            sum_parts.append(f"{Color.CYAN}{n_same} unchanged{Color.RESET}")
        if n_skip:
            sum_parts.append(f"{Color.DIM}{n_skip} skipped{Color.RESET}")
        sum_parts.append(f"{len(plans)} total")
        print(f"  Summary       : {', '.join(sum_parts)}")

        if n_mismatch:
            note_msg = f"{n_mismatch} file(s) differ from markdown NEW/UPDATED hint (verify Project Root)"
            print(f"  {Color.YELLOW}Note          : {truncate_text(note_msg, term_w - 20)}{Color.RESET}")
        if n_ambiguous:
            print(f"  {Color.YELLOW}Ambiguous     : {truncate_text(ambiguous_msg, term_w - 20)}{Color.RESET}")
        if n_syntax:
            syn_msg = f"{n_syntax} file(s) have syntax/balance warnings (press V to inspect)"
            print(f"  {Color.YELLOW}Syntax Warn   : {truncate_text(syn_msg, term_w - 20)}{Color.RESET}")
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
            if not p.included and p.action == "UNCHANGED":
                badge = f"{Color.CYAN}{Color.DIM}[SAME   ]{Color.RESET}"
            elif not p.included:
                badge = f"{Color.DIM}[SKIP   ]{Color.RESET}"
            elif p.action == "CREATE":
                badge = f"{Color.GREEN}[CREATE ]{Color.RESET}"
            else:
                badge = f"{Color.YELLOW}[REPLACE]{Color.RESET}"

            rel_disp = pad_right(truncate_text(p.rel_target, target_col_w), target_col_w)
            if not p.included:
                rel_disp = f"{Color.DIM}{rel_disp}{Color.RESET}"

            extras: List[str] = []
            if strip_dot_slash(p.block.raw_path) != p.rel_target:
                extras.append(f"from {p.block.raw_path}")
            if p.block.source_kind == "fence_info":
                extras.append("fence meta")
            elif p.block.source_kind == "comment":
                extras.append("comment hdr")
            if lines_cnt == 0:
                extras.append("empty")
            if p.included and p.ambiguous_matches:
                extras.append(f"⚠ {p.reason}")
            mismatch = _hint_mismatch_note(p) if p.included else ""
            if mismatch:
                extras.append(f"⚠ {mismatch}")
            if p.included and p.syntax_warning:
                extras.append(f"⚠ {p.syntax_warning}")
            if p.included and p.block.truncated:
                extras.append("⚠ unclosed fence at EOF")

            extra_txt = ""
            if extras:
                raw_extra = " (" + "; ".join(extras) + ")"
                avail = term_w - (23 + index_w + lines_w + target_col_w)
                if avail > 8:
                    hl = (
                        Color.RED
                        if (p.included and p.block.truncated)
                        else (
                            Color.YELLOW
                            if (p.included and (mismatch or p.ambiguous_matches or p.syntax_warning))
                            else Color.DIM
                        )
                    )
                    extra_txt = f" {hl}{truncate_text(raw_extra, avail)}{Color.RESET}"

            print(
                f"  {idx + 1:{index_w}d}. {badge} {rel_disp} "
                f"{Color.DIM}{lines_cnt:{lines_w}d} {unit_lbl}{Color.RESET}{extra_txt}"
            )

        remaining = len(plans) - visible_end
        if remaining > 0:
            print(f"{Color.DIM}  ▼ ({remaining} more below){Color.RESET}")

        scroll_hint = "↑/↓ scroll, " if len(plans) > page_size else ""
        subroot_hint = "T: subtree, " if can_pick_subroot else ""
        footer_txt = f"  {scroll_hint}{subroot_hint}S: select, V: inspect, Enter: proceed, Esc/Q: back"
        print(f"\n{Color.DIM}{truncate_text(footer_txt, term_w - 1)}{Color.RESET}")

        key = read_key()
        if key == "ENTER":
            return "proceed"
        if key in ("ESC", "QUIT"):
            return "back"
        if key.lower() == "v":
            return "inspect"
        if key.lower() == "s":
            return "select_files"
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


def print_plan_plain(
    doc_path: Path,
    project_root: Path,
    plans: List[PlannedChange],
    use_smart: bool,
    dominant_prefix: str,
    duplicates: List[Tuple[str, List[int]]],
    collisions: List[Tuple[str, List[str]]],
    keep_duplicates: str,
    forced_subroot: Optional[str],
) -> None:
    ecosystems, _, _, _ = summarize_project_dir(project_root, max_files=1000)
    print(f"Markdown File : {doc_path}")
    print(f"Project Root  : {project_root}")
    print(f"Project Type  : {', '.join(ecosystems) if ecosystems else 'Generic'}")
    mode = "Smart Tree Match" if use_smart else "Strict Relative Paths"
    if use_smart and forced_subroot:
        mode += f" (subtree: {forced_subroot}/)"
    elif use_smart and dominant_prefix:
        mode += f" (package root: {dominant_prefix}/)"
    print(f"Path Mapping  : {mode}")

    n_rep = sum(1 for p in plans if p.included and p.action in {"REPLACE", "UNCHANGED"})
    n_cre = sum(1 for p in plans if p.included and p.action == "CREATE")
    n_same = sum(1 for p in plans if not p.included and p.action == "UNCHANGED")
    print(f"Summary       : {n_rep} replace, {n_cre} create, {n_same} unchanged, {len(plans)} total")

    dup_txt = _format_dup_warning(duplicates, collisions, keep_duplicates)
    if dup_txt:
        print(f"Warning       : {dup_txt}")
    print()

    for idx, p in enumerate(plans, start=1):
        if not p.included and p.action == "UNCHANGED":
            tag = "[SAME   ]"
        elif not p.included:
            tag = "[SKIP   ]"
        elif p.action == "CREATE":
            tag = "[CREATE ]"
        else:
            tag = "[REPLACE]"
        ln_cnt = len(p.block.code.splitlines())
        notes: List[str] = [p.reason]
        if p.ambiguous_matches:
            notes.append("AMBIGUOUS")
        if p.syntax_warning:
            notes.append(f"SYNTAX: {p.syntax_warning}")
        if p.block.truncated:
            notes.append("TRUNCATED EOF")
        print(f"  {idx:2d}. {tag} {p.rel_target} ({ln_cnt} lines)  -- {'; '.join(notes)}")


def print_done_summary(
    project_root: Path,
    replaced: int,
    created: int,
    skipped: int,
    backup_dir: Optional[Path],
    errors: List[str],
    applied_rels: List[str],
    forced_subroot: Optional[str],
) -> None:
    print(f"{Color.GREEN}{Color.BOLD}Done!{Color.RESET}\n")
    print(f"  Files replaced : {Color.YELLOW}{replaced}{Color.RESET}")
    print(f"  Files created  : {Color.GREEN}{created}{Color.RESET}")
    if skipped:
        print(f"  Files skipped  : {Color.CYAN}{skipped}{Color.RESET}")
    if backup_dir is not None:
        lbl = "Backup / undo  " if replaced else "Undo manifest  "
        print(f"  {lbl}: {Color.CYAN}{backup_dir}{Color.RESET}")
        if (project_root / ".git").exists() and not _gitignore_mentions_backups(project_root):
            print(f"  {Color.DIM}Tip: Add '.apply_backups/' to .gitignore to keep backups untracked.{Color.RESET}")
    if errors:
        print(f"\n{Color.RED}Errors ({len(errors)}):{Color.RESET}")
        for err in errors:
            print(f"  - {err}")
    else:
        print(f"\n{Color.GREEN}All {replaced + created} file(s) written cleanly.{Color.RESET}")

    suggestions = suggest_verify_commands(project_root, applied_rels, forced_subroot=forced_subroot)
    if suggestions:
        print(f"\n{Color.CYAN}Suggested verify command(s):{Color.RESET}")
        for cmd in suggestions:
            print(f"  {Color.DIM}${Color.RESET} {cmd}")


# ---------------------------------------------------------------------------
# CLI & Main Loop
# ---------------------------------------------------------------------------

def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Apply multi-file markdown/text code updates to Python, JS/TS, LaTeX, and other projects."
    )
    parser.add_argument(
        "project_root",
        nargs="?",
        help="Target project root directory (optional; interactive picker opens if omitted).",
    )
    parser.add_argument(
        "-f", "--file",
        dest="doc_file",
        help="Path to the .md / .txt update specification file.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Use Strict Relative Paths instead of Smart Tree Match.",
    )
    parser.add_argument(
        "--subroot",
        help="Force resolution under a specific project subtree (e.g. apps/web).",
    )
    parser.add_argument(
        "--keep",
        choices=("last", "first"),
        default="last",
        help="Duplicate/collision resolution strategy (default: last).",
    )
    parser.add_argument(
        "--include-unchanged",
        action="store_true",
        help="Rewrite files even when disk content already matches the markdown block.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the planned changes without modifying any files (requires -f and project_root).",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Apply changes non-interactively (requires -f and project_root).",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip creating a backup folder when using --yes.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow --yes to proceed even with ambiguous matches or truncated EOF fences.",
    )
    parser.add_argument(
        "--restore",
        action="store_true",
        help="Jump directly to restoring a previous backup from .apply_backups/.",
    )
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args(sys.argv[1:])
    cwd = Path.cwd()
    cli_root = Path(args.project_root).expanduser().resolve() if args.project_root else None
    cli_doc = Path(args.doc_file).expanduser().resolve() if args.doc_file else None

    try:
        if args.restore:
            choose_restore_backup_flow(cwd, cli_root)
            return

        # Non-interactive --dry-run / --yes mode
        if args.dry_run or args.yes:
            if cli_doc is None or not cli_doc.is_file():
                print(f"{Color.RED}Error: --dry-run / --yes requires -f <file.md> pointing to an existing file.{Color.RESET}", file=sys.stderr)
                sys.exit(2)
            target_root = cli_root if cli_root is not None else cwd
            if not target_root.is_dir():
                print(f"{Color.RED}Error: Project root not found:{Color.RESET} {target_root}", file=sys.stderr)
                sys.exit(2)

            raw_blocks = parse_markdown_raw(cli_doc)
            if not raw_blocks:
                print(f"No file code blocks were detected in {cli_doc.name}.")
                sys.exit(0)

            blocks, duplicates = dedupe_blocks(raw_blocks, keep=args.keep)
            plans, dom_prefix, collisions, _ = resolve_changes(
                blocks,
                target_root,
                use_smart_mapping=not args.strict,
                keep_duplicates=args.keep,
                forced_subroot=args.subroot,
                include_unchanged=args.include_unchanged,
            )
            print_plan_plain(
                cli_doc, target_root, plans, not args.strict, dom_prefix,
                duplicates, collisions, args.keep, args.subroot,
            )
            if args.dry_run:
                return

            has_amb = any(p.included and p.ambiguous_matches for p in plans)
            has_trunc = any(p.included and p.block.truncated for p in plans)
            if (has_amb or has_trunc) and not args.force:
                print(
                    f"\n{Color.RED}Refusing to apply with --yes due to ambiguous matches or truncated EOF block(s). "
                    f"Use --subroot / inspect interactively, or pass --force.{Color.RESET}",
                    file=sys.stderr,
                )
                sys.exit(2)

            replaced, created, skipped, backup_dir, errors, applied_rels = apply_changes(
                plans, target_root, create_backup=not args.no_backup, source_doc=cli_doc.name
            )
            print()
            print_done_summary(
                target_root, replaced, created, skipped, backup_dir, errors, applied_rels, args.subroot
            )
            sys.exit(1 if errors else 0)

        # Interactive TUI mode
        first_doc_pending = cli_doc
        first_root_pending = cli_root
        while True:
            if first_doc_pending is not None:
                if not first_doc_pending.is_file():
                    clear_screen()
                    print(f"{Color.RED}File not found:{Color.RESET} {first_doc_pending}")
                    return
                doc_path = first_doc_pending
                raw_blocks = parse_markdown_raw(doc_path)
                first_doc_pending = None
            else:
                picked = choose_markdown_file(cwd)
                if picked is None:
                    print(f"\n{Color.DIM}Exited.{Color.RESET}")
                    return
                kind, maybe_doc, raw_blocks = picked
                if kind == "RESTORE":
                    choose_restore_backup_flow(cwd, first_root_pending)
                    first_root_pending = None
                    continue
                assert maybe_doc is not None
                doc_path = maybe_doc

            if not raw_blocks:
                clear_screen()
                print(f"{Color.RED}No file code blocks were detected in {doc_path.name}.{Color.RESET}")
                print(f"{Color.DIM}Press Enter to choose another file, or Esc/Q to quit.{Color.RESET}")
                if not wait_for_enter_or_cancel():
                    return
                continue

            project_root = choose_project_root(cwd, first_root_pending)
            first_root_pending = None
            if project_root is None:
                continue

            use_smart = not args.strict
            keep_duplicates = args.keep
            forced_subroot: Optional[str] = args.subroot
            include_unchanged = args.include_unchanged
            cached_plans: Optional[List[PlannedChange]] = None
            cached_key: Optional[Tuple] = None
            cached_meta: Tuple[str, List[Tuple[str, List[int]]], List[Tuple[str, List[str]]], List[Tuple[str, int, int]]] = ("", [], [], [])

            while True:
                cur_key = (project_root, use_smart, keep_duplicates, forced_subroot, include_unchanged)
                if cached_plans is None or cached_key != cur_key:
                    blocks, duplicates = dedupe_blocks(raw_blocks, keep=keep_duplicates)
                    plans, dominant_prefix, collisions, subroot_options = resolve_changes(
                        blocks,
                        project_root,
                        use_smart_mapping=use_smart,
                        keep_duplicates=keep_duplicates,
                        forced_subroot=forced_subroot,
                        include_unchanged=include_unchanged,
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
                    cached_plans = plans
                    cached_key = cur_key
                    cached_meta = (dominant_prefix, duplicates, collisions, subroot_options)
                else:
                    plans = cached_plans
                    dominant_prefix, duplicates, collisions, subroot_options = cached_meta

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
                if preview_action == "select_files":
                    select_files_menu(plans)
                    continue
                if preview_action == "select_subroot":
                    picked_sub = choose_subroot_menu(
                        project_root,
                        subroot_options,
                        len(plans),
                        current_subroot=forced_subroot,
                    )
                    if picked_sub is not None:
                        forced_subroot = picked_sub
                        cached_plans = None
                    continue

                n_selected = sum(1 for p in plans if p.included)
                n_rep = sum(1 for p in plans if p.included and p.action in {"REPLACE", "UNCHANGED"})
                n_cre = sum(1 for p in plans if p.included and p.action == "CREATE")
                has_dups_or_collisions = bool(duplicates or collisions)
                has_truncated = any(p.included and p.block.truncated for p in plans)
                has_syntax = any(p.included and p.syntax_warning for p in plans)
                has_ambiguous = any(p.included and p.ambiguous_matches for p in plans)

                subtitle_parts = [
                    f"Root: {project_root}",
                    f"{n_rep} replace, {n_cre} create ({n_selected}/{len(plans)} selected)",
                ]
                if forced_subroot:
                    subtitle_parts.append(f"Subtree: {forced_subroot}/")
                if has_ambiguous:
                    subtitle_parts.append("⚠ ambiguous matches")
                if has_syntax:
                    subtitle_parts.append("⚠ syntax warnings")
                if has_truncated:
                    subtitle_parts.append("⚠ truncated EOF")

                menu_items: List[Tuple[str, str, str]] = []
                if n_selected > 0:
                    menu_items.extend(
                        [
                            (
                                "apply_backup",
                                "Apply selected changes (with automatic backup)",
                                "Saves replaced files + undo manifest to .apply_backups/",
                            ),
                            (
                                "apply_direct",
                                "Apply selected changes (overwrite directly, no backup)",
                                "Writes files immediately",
                            ),
                        ]
                    )
                else:
                    menu_items.append(
                        (
                            "select_files",
                            "No files selected — choose files to apply",
                            "Open checklist to include changed or unchanged files",
                        )
                    )

                menu_items.extend(
                    [
                        (
                            "select_files",
                            f"Select which files to apply ({n_selected}/{len(plans)} selected)",
                            "Include/exclude individual files before writing",
                        ),
                        (
                            "inspect_files",
                            "Inspect a planned file (code / unified diff)",
                            "Preview exact content, syntax warnings, or diff",
                        ),
                        (
                            "toggle_smart",
                            f"Toggle path mode (currently: {'Smart Match' if use_smart else 'Strict Root'})",
                            "Switch between matching existing tree vs exact markdown paths",
                        ),
                    ]
                )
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
                if any(p.action == "UNCHANGED" for p in plans):
                    menu_items.append(
                        (
                            "toggle_unchanged",
                            f"Unchanged files (currently: {'Rewrite' if include_unchanged else 'Skip'})",
                            "Skip identical files to avoid unnecessary mtime/reload bumps",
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
                elif chosen_action == "select_files":
                    select_files_menu(plans)
                    continue
                elif chosen_action == "toggle_smart":
                    use_smart = not use_smart
                    forced_subroot = None
                    cached_plans = None
                    continue
                elif chosen_action == "select_subroot":
                    picked_sub = choose_subroot_menu(
                        project_root,
                        subroot_options,
                        len(plans),
                        current_subroot=forced_subroot,
                    )
                    if picked_sub is not None:
                        forced_subroot = picked_sub
                        cached_plans = None
                    continue
                elif chosen_action == "toggle_dups":
                    keep_duplicates = "first" if keep_duplicates == "last" else "last"
                    cached_plans = None
                    continue
                elif chosen_action == "toggle_unchanged":
                    include_unchanged = not include_unchanged
                    for p in plans:
                        if p.action == "UNCHANGED":
                            p.included = include_unchanged
                    continue
                elif chosen_action == "change_root":
                    new_root = choose_project_root(cwd, None)
                    if new_root is not None:
                        project_root = new_root
                        forced_subroot = None
                        cached_plans = None
                    continue
                elif chosen_action in ("apply_backup", "apply_direct"):
                    create_backup = chosen_action == "apply_backup"
                    replaced, created, skipped, backup_dir, errors, applied_rels = apply_changes(
                        plans,
                        project_root,
                        create_backup=create_backup,
                        source_doc=doc_path.name,
                    )
                    clear_screen()
                    print_done_summary(
                        project_root,
                        replaced,
                        created,
                        skipped,
                        backup_dir,
                        errors,
                        applied_rels,
                        forced_subroot,
                    )
                    print(f"\n{Color.DIM}Press Enter or Esc/Q to exit.{Color.RESET}")
                    wait_for_enter_or_cancel()
                    return
    except KeyboardInterrupt:
        print(f"\n{Color.DIM}Cancelled.{Color.RESET}")
    except RuntimeError as exc:
        print(f"\n{Color.RED}{exc}{Color.RESET}")


if __name__ == "__main__":
    main()
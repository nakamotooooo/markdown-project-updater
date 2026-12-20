<div align="center">

# PatchDeck

**Dark-Theme Tkinter GUI for Reviewing & Applying Markdown-to-Project Updates**

Parse code blocks straight out of `.md` / `.markdown` / `.txt` specs, inspect syntax-highlighted side-by-side diffs, resolve nested project paths automatically, and apply changes safely with timestamped backups.

![Python](https://img.shields.io/badge/Python-3.8%2B-38bdf8?style=flat-square&logo=python&logoColor=white)
![UI](https://img.shields.io/badge/UI-Tkinter%20(Dark)-161d2b?style=flat-square)
![Dependencies](https://img.shields.io/badge/Core%20Deps-Stdlib%20Only-4ade80?style=flat-square)
![Optional](https://img.shields.io/badge/Drag%20%26%20Drop-tkinterdnd2%20(optional)-2dd4bf?style=flat-square)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-64748b?style=flat-square)

</div>

<!-- Optional: uncomment once you add a screenshot to your repo -->
<!-- ![PatchDeck Screenshot](docs/screenshot.png) -->

---

## Why PatchDeck?

When collaborating with LLMs, design docs, or patch write-ups, you often end up with a single Markdown or text file containing updates to dozens of files. Manually copy-pasting each block is tedious and error-prone.

**PatchDeck** turns that document into a safe, reviewable workflow:

```text
  Drop / Open .md or .txt   ──►   Smart Path Mapping   ──►   Side-by-Side Diff   ──►   Backup & Apply   ──►   Verify Commands
```

---

## Highlights

- **Obsidian Dark Native UI** — Custom dark chrome, splash screen, DPI awareness, seamless Windows 10/11 dark title bar & DWM-cloaked zero-flash modals, smooth pixel-scrolling sidebar, and Material-style vector file icons.
- **Smart Markdown / Text Parser**
  - Detects file paths from headings, labels (`File:`, `New:`, `Updated:`, `Save as`, bold/backtick paths), code-fence metadata (`title=`, `file=`, `path=`, `lang:path`), and leading header comments.
  - Uses language-aware multiline state scanners (Python triple-quotes/f-strings, JS/TS template literals & regexes, Rust/C++/C# raw strings, PHP/Shell/Ruby heredocs, SQL dollar-quoting, Lua long brackets, LaTeX verbatim environments, HTML comments, Haskell nested comments) so nested fences never split files prematurely.
  - Ignores incompatible shell/output/diff snippets and negative headings (e.g., `Before`, `Old`, `Broken`, `Traceback`, `Example output`).
  - Flags truncated fences at EOF and lets you switch duplicate handling between **Keep Last** and **Keep First**.
- **Intelligent Path Resolution**
  - Strips matching wrapper directory prefixes automatically.
  - Detects dominant package subroots and resolves unique relative paths across nested trees.
  - Surfaces a **Subtree Picker** dialog whenever multiple project folders match the same path.
- **Custom Dark File Explorer**
  - Breadcrumb & editable address bar (`Ctrl+L`), Places / Recent / System drives sidebar, live search, Hidden toggle, `*.md / *.txt` filter toggle, and sortable **Name**, **Modified**, and **Size** columns.
  - Async **`DETECTED`** column shows how many code files exist inside each `.md` / `.markdown` / `.txt` file (`1 file`, `N files`, `0 files`, `—`), cached by `(path, size, mtime)` and invalidated with `↻`.
  - Scrollable **Preview** pane displays the **full** list of detected file paths alongside a content snippet.
- **Diff Viewer & Inline Editor**
  - **Side-by-Side** and **Unified** views with intraline word-level diff highlights and **Full File** / **Changes Only** context folding.
  - Multi-language syntax highlighting, synchronized vertical/horizontal scrolling, and a clickable overview ruler.
  - Filter sidebar by `All`, `Changed`, `New`, or `Warn`, search paths, toggle individual files, or use **Check All Changed**, **Check All**, and **Uncheck All**.
  - Edit proposed code right in the app (**Edit** → `Ctrl+S`) to update the diff without touching disk.
- **Syntax Checks Before You Write** *(non-blocking warnings)*
  - Python (`ast`), JSON / JSONC / `.ipynb` (with comment & trailing-comma stripping), TOML (`tomllib`, Python 3.11+), XML / SVG / XAML / `.csproj` (`ElementTree`), LaTeX / BibTeX (braces, environments, `\end{document}`), HTML (`<script>`, `<style>`, comments), and bracket/string/comment balance checks for JS/TS, CSS/SCSS/LESS, Go, Rust, Java, Zig, C/C++, and C#.
- **Safe Writes, Backups & One-Click Restore**
  - Preserves each existing file's encoding (`UTF-8` / `UTF-8 BOM`) and line endings (`LF` / `CRLF`), infers the project default newline for new files, and sets executable permissions on POSIX for shebang scripts.
  - Creates timestamped snapshots inside `<project_root>/.apply_backups/<YYYYMMDD_HHMMSS>/` with a `_manifest.json`.
  - Built-in **↩ Restore** dialog rolls back replaced files and can optionally remove newly created files.
  - Suggests ecosystem-aware verify commands after **Approve All** with one-click copy (`pytest`, `ruff`, `npm`/`pnpm`/`yarn`/`bun`, `latexmk`/`biber`/`bibtex`, `cargo`, `go test`, `cmake`, `dotnet build`, `mvn`/`./gradlew`, `bundle exec`, `composer`, `dart analyze`, `mix test`, `zig build test`).
- **Persistent Settings (`settings.ini`)** — Remembers preferences across launches automatically.

---

## Supported Ecosystems

Python, JavaScript/TypeScript *(Next.js, SvelteKit, Astro, Vue, monorepos)*, LaTeX/BibTeX, Rust, Go, C/C++, C#/.NET, Java/Kotlin/Scala/Gradle, Ruby, PHP, Swift, Dart/Flutter, Elixir, Zig, R, Julia, Terraform, SQL, HTML/CSS/SCSS/LESS, Shell/PowerShell, Docker, YAML/TOML/JSON/JSONC, and more.

---

## Installation

PatchDeck runs on **Python's standard library alone** (Tkinter included).

```bash
# Optional: enables full cross-platform OS drag-hover dotted drop zone
pip install tkinterdnd2
```

> **Notes:**
> - On **Windows**, native `WM_DROPFILES` drag & drop works out of the box even without `tkinterdnd2`.
> - On **Python 3.11+**, built-in `tomllib` automatically enables TOML syntax validation.
> - On **Linux**, ensure Tkinter is installed if your distribution packages it separately (e.g., `sudo apt install python3-tk`).

---

## Usage

### Launch the GUI

```bash
python patchdeck.py
```

### Open directly with a project folder and/or spec file

```bash
# Pre-select a target project root directory
python patchdeck.py /path/to/your/project

# Pre-select a project root and load a Markdown/text file immediately
python patchdeck.py /path/to/your/project -f update.md

# Long flag form
python patchdeck.py /path/to/your/project --file update.md
```

```text
usage: patchdeck.py [-h] [-f DOC_FILE] [project_root]

PatchDeck — Dark-Theme Tkinter Markdown-to-Project Updater

positional arguments:
  project_root          Optional target project root directory.

options:
  -h, --help            show this help message and exit
  -f, --file DOC_FILE   Optional .md / .txt file to load immediately.
```

---

## Configuration (`settings.ini`)

PatchDeck automatically creates and updates `settings.ini` next to the script (or executable if frozen). If that directory is read-only, it falls back to:

| OS | Fallback Location |
| --- | --- |
| Windows | `%APPDATA%\PatchDeck\settings.ini` |
| macOS | `~/Library/Application Support/PatchDeck/settings.ini` |
| Linux / BSD | `$XDG_CONFIG_HOME/PatchDeck/settings.ini` (or `~/.config/PatchDeck/settings.ini`) |

Default `settings.ini`:

```ini
[general]
create_backup = true
smart_match = true
keep_duplicates = last
include_unchanged = false

[diff]
mode = side
context_only = false

[ui]
sidebar_width = 345

[explorer]
filter_docs_only = true
show_hidden = false
sort_key = name
sort_asc = true

[paths]
last_doc_dir = 
recent_paths = []
```

- Every UI toggle saves immediately via atomic file replacement.
- Invalid manual edits are safely healed back to defaults on launch.
- `project_root` always defaults to the CLI argument or current working directory on launch to avoid accidentally writing to a previous project; recent folders stay one click away under **RECENT** in the file explorer.

---

## Keyboard Shortcuts

### Main Window

| Shortcut | Action |
| --- | --- |
| `Ctrl+O` / `Cmd+O` | Open `.md` / `.txt` file explorer |
| `F7` | Jump to next diff hunk |
| `Shift+F7` | Jump to previous diff hunk |
| `Esc` | Cancel active drag highlight |

### Custom File Explorer

| Shortcut | Action |
| --- | --- |
| `↑` / `↓` | Move selection |
| `Enter` | Open folder or select file |
| `Backspace` | Go to parent directory |
| `Alt+←` / `Alt+→` | Navigate back / forward |
| `Ctrl+L` | Edit address bar path |
| `Esc` | Cancel active bar or close dialog |

### Code Editor & Modals

| Shortcut | Action |
| --- | --- |
| `Ctrl+S` | Save proposed edits & update diff *(Edit dialog)* |
| `Enter` | Confirm dialog *(Confirm / Verify dialogs)* |
| `Esc` | Close / cancel modal |

---

## Safety & Backups

- Files inside `.apply_backups/` are organized by timestamp (`YYYYMMDD_HHMMSS/`) and include a `_manifest.json` tracking replaced and newly created files.
- If **Backup: OFF** is set, PatchDeck shows an explicit confirmation warning before overwriting any file.
- All resolved target paths are validated to stay inside the selected `project_root` (path traversal with `..` is rejected).
- Recommended `.gitignore` entries are `settings.ini`, `.settings_*.tmp`, and `.apply_backups/`.

---

## Contributing

Issues and pull requests are welcome! If you encounter a Markdown format or language construct that isn't parsed as expected, please include a minimal anonymized snippet when opening an issue.
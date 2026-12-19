# Downloads Organizer

A tiny, dependency-free Python tool that sorts a messy folder (like your Downloads) into clean sub-folders by file type, with a colorful terminal interface.

```
 ╭───────────────────────────────────────╮
 │ Configuration                         │
 ├───────────────────────────────────────┤
 │ Folder      : /home/you/Downloads     │
 │ Mode        : LIVE                    │
 │ Files found : 42                      │
 ╰───────────────────────────────────────╯

  ██████████████████████████████ 100%  (42/42)

  Summary
  ──────────────────────────────────────────────────────────
  Images         ████████████████████   18 files   42.3 MB
  Documents      ███████████░░░░░░░░░    9 files    8.1 MB
  Archives       ██████░░░░░░░░░░░░░░    5 files  310.0 MB
```

## Features

- **One file, no dependencies.** Only the Python standard library.
- **Dry-run mode.** Preview every move before anything happens.
- **Undo.** Reverts the last run with a single command.
- **Safe.** Never overwrites files (duplicates become `name (1).ext`), skips hidden files and unfinished downloads.
- **Pretty output.** Colors, boxes, progress bar, and a per-category summary.
- **Easy to customize.** All categories live in one dictionary at the top of the script.

## Requirements

- Python 3.8 or newer

## Usage

```bash
# Organize your Downloads folder
python organize.py

# Organize any folder
python organize.py /path/to/folder

# Preview only (nothing is moved)
python organize.py /path/to/folder --dry-run

# Undo the last run
python organize.py /path/to/folder --undo

# Disable colors
python organize.py --no-color
```

| Option | Short | Description |
|---|---|---|
| `--dry-run` | `-n` | Show what would happen without moving files |
| `--undo` | `-u` | Restore files moved by the last run |
| `--no-color` | | Plain output without styling |

## Customize

Open `organize.py` and edit the **SETTINGS** section at the top:

```python
CATEGORIES = {
    "Images": [".jpg", ".png", ".gif"],
    "Ebooks": [".epub", ".mobi"],   # add your own folder
}
```

Files with an unknown extension go to the `Other` folder. Change `OTHER_FOLDER` to rename it.

## How it works

1. Scans the folder (top level only, sub-folders are left alone).
2. Looks up each file extension in `CATEGORIES`.
3. Moves the file into its category folder, creating it if needed.
4. Saves a small hidden log (`.organizer_log.json`) so `--undo` knows what to restore.

## Project structure

```
organize.py   # the whole tool
README.md
LICENSE
.gitignore
```

## License

MIT. See [LICENSE](LICENSE).

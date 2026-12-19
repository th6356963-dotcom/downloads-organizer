#!/usr/bin/env python3
"""
Downloads Organizer
-------------------
Sorts the files in a folder into sub-folders by file type.
Pure Python, no external packages needed.

Usage:
    python organize.py                  # organize ~/Downloads
    python organize.py PATH             # organize a specific folder
    python organize.py PATH --dry-run   # preview only, nothing is moved
    python organize.py PATH --undo      # undo the last run
"""

import argparse
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

# =============================================================================
# SETTINGS - edit these to fit your needs
# =============================================================================

# Folder name -> list of file extensions that belong in it.
CATEGORIES = {
    "Images":      [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".heic", ".ico", ".tiff"],
    "Videos":      [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm", ".m4v"],
    "Audio":       [".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma"],
    "Documents":   [".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".md", ".epub"],
    "Spreadsheets": [".xls", ".xlsx", ".csv", ".ods"],
    "Presentations": [".ppt", ".pptx", ".odp", ".key"],
    "Archives":    [".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz"],
    "Programs":    [".exe", ".msi", ".dmg", ".pkg", ".deb", ".rpm", ".apk", ".appimage"],
    "Code":        [".py", ".js", ".ts", ".html", ".css", ".json", ".xml", ".java", ".c", ".cpp", ".go", ".rs", ".sh"],
    "Fonts":       [".ttf", ".otf", ".woff", ".woff2"],
}

# Files with unknown extensions go here.
OTHER_FOLDER = "Other"

# Files that are still downloading - these are never touched.
SKIP_EXTENSIONS = {".crdownload", ".part", ".tmp", ".download", ".partial"}

# Name of the hidden file that remembers what was moved (used by --undo).
LOG_NAME = ".organizer_log.json"

# =============================================================================
# TERMINAL STYLING
# =============================================================================

USE_COLOR = True

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
COLORS = {
    "red": "\033[91m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "blue": "\033[94m",
    "magenta": "\033[95m",
    "cyan": "\033[96m",
    "white": "\033[97m",
    "gray": "\033[90m",
}
PALETTE = ["cyan", "magenta", "yellow", "green", "blue", "red"]


def setup_terminal(no_color):
    """Turn colors on or off depending on the terminal."""
    global USE_COLOR
    if no_color or os.environ.get("NO_COLOR") or not sys.stdout.isatty():
        USE_COLOR = False
        return
    if os.name == "nt":
        os.system("")  # enables ANSI escape codes on Windows 10+
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # box characters on Windows
    except Exception:
        pass


def paint(text, color=None, bold=False, dim=False):
    """Wrap text in color codes (does nothing if colors are off)."""
    if not USE_COLOR:
        return str(text)
    prefix = ""
    if bold:
        prefix += BOLD
    if dim:
        prefix += DIM
    if color:
        prefix += COLORS[color]
    return f"{prefix}{text}{RESET}"


def banner():
    lines = [
        "  ___                      _                 _      ",
        " |   \\ _____ __ ___ _  _ _| |___  __ _ __| |___  ",
        " | |) / _ \\ V  V / ' \\| / _` / _ \\/ _` / _` (_-<  ",
        " |___/\\___/\\_/\\_/|_||_|_\\__,_\\___/\\__,_\\__,_/__/  ",
    ]
    colors = ["cyan", "blue", "magenta", "magenta"]
    print()
    for line, color in zip(lines, colors):
        print(paint(line, color, bold=True))
    print(paint("            O R G A N I Z E R", "white", bold=True))
    print(paint("      sort your files in one command", "gray"))
    print()


def box(title, rows):
    """Print a rounded box with a title and a list of (label, value) rows."""
    label_w = max(len(label) for label, _ in rows)
    width = max(len(title) + 2, max(label_w + 3 + len(str(v)) for _, v in rows)) + 2
    print(paint("╭" + "─" * width + "╮", "gray"))
    print(paint("│", "gray") + paint(f" {title}".ljust(width), "white", bold=True) + paint("│", "gray"))
    print(paint("├" + "─" * width + "┤", "gray"))
    for label, value in rows:
        text = f" {label.ljust(label_w)} : {value}"
        print(paint("│", "gray") + text.ljust(width) + paint("│", "gray"))
    print(paint("╰" + "─" * width + "╯", "gray"))


def progress_bar(done, total, width=30):
    """Draw a single-line progress bar."""
    ratio = done / total if total else 1
    filled = int(width * ratio)
    bar = paint("█" * filled, "green") + paint("░" * (width - filled), "gray")
    sys.stdout.write(f"\r  {bar} {int(ratio * 100):3d}%  ({done}/{total})")
    sys.stdout.flush()


def human_size(num_bytes):
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024


def info(msg):
    print(paint("  ℹ ", "cyan", bold=True) + msg)


def ok(msg):
    print(paint("  ✔ ", "green", bold=True) + msg)


def warn(msg):
    print(paint("  ⚠ ", "yellow", bold=True) + msg)


def fail(msg):
    print(paint("  ✖ ", "red", bold=True) + msg)


# =============================================================================
# CORE LOGIC
# =============================================================================

def build_extension_map():
    """Turn CATEGORIES into a quick lookup: '.jpg' -> 'Images'."""
    mapping = {}
    for folder, extensions in CATEGORIES.items():
        for ext in extensions:
            mapping[ext.lower()] = folder
    return mapping


def scan_folder(folder, ext_map):
    """Return (files_to_move, skipped_files).

    files_to_move is a list of (path, category_name).
    """
    to_move, skipped = [], []
    for item in sorted(folder.iterdir()):
        if item.is_dir() or item.name.startswith("."):
            continue
        ext = item.suffix.lower()
        if ext in SKIP_EXTENSIONS:
            skipped.append(item)
            continue
        to_move.append((item, ext_map.get(ext, OTHER_FOLDER)))
    return to_move, skipped


def unique_destination(dest_dir, filename):
    """If 'photo.jpg' already exists, return 'photo (1).jpg', 'photo (2).jpg', ..."""
    candidate = dest_dir / filename
    if not candidate.exists():
        return candidate
    stem, suffix = Path(filename).stem, Path(filename).suffix
    counter = 1
    while True:
        candidate = dest_dir / f"{stem} ({counter}){suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def load_log(folder):
    log_path = folder / LOG_NAME
    if log_path.exists():
        try:
            return json.loads(log_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
    return []


def save_log(folder, runs):
    log_path = folder / LOG_NAME
    if runs:
        log_path.write_text(json.dumps(runs, indent=2), encoding="utf-8")
    elif log_path.exists():
        log_path.unlink()


def organize(folder, dry_run):
    ext_map = build_extension_map()
    to_move, skipped = scan_folder(folder, ext_map)

    box("Configuration", [
        ("Folder", str(folder)),
        ("Mode", "DRY RUN (nothing will be moved)" if dry_run else "LIVE"),
        ("Files found", len(to_move)),
    ])
    print()

    if not to_move:
        ok("Nothing to organize. This folder is already clean!")
        return

    moves = []       # what actually got moved (for the undo log)
    errors = []
    stats = {}       # category -> [file_count, total_bytes]

    for index, (src, category) in enumerate(to_move, start=1):
        size = src.stat().st_size
        dest_dir = folder / category
        dest = unique_destination(dest_dir, src.name)

        if dry_run:
            arrow = paint("→", "gray")
            print(f"  {paint(src.name, 'white')} {arrow} {paint(category + '/', 'cyan', bold=True)}"
                  f"  {paint(human_size(size), 'gray')}")
        else:
            try:
                dest_dir.mkdir(exist_ok=True)
                shutil.move(str(src), str(dest))
                moves.append({"from": str(src), "to": str(dest)})
            except OSError as error:
                errors.append((src.name, str(error)))
                continue
            progress_bar(index, len(to_move))

        entry = stats.setdefault(category, [0, 0])
        entry[0] += 1
        entry[1] += size

    print("\n" if not dry_run else "")

    print_summary(stats, dry_run)

    if skipped:
        warn(f"Skipped {len(skipped)} unfinished download(s): "
             + ", ".join(p.name for p in skipped[:3])
             + (" ..." if len(skipped) > 3 else ""))
    for name, message in errors:
        fail(f"Could not move {name}: {message}")

    if dry_run:
        info("This was a preview. Run again without --dry-run to apply.")
    elif moves:
        runs = load_log(folder)
        runs.append({"time": datetime.now().isoformat(timespec="seconds"), "moves": moves})
        save_log(folder, runs)
        ok(f"Moved {len(moves)} file(s). Changed your mind? Run with --undo.")


def print_summary(stats, dry_run):
    """Pretty table with one colored bar per category."""
    title = "Preview" if dry_run else "Summary"
    print(paint(f"  {title}", "white", bold=True))
    print(paint("  " + "─" * 58, "gray"))

    max_count = max(count for count, _ in stats.values())
    total_files = sum(count for count, _ in stats.values())
    total_bytes = sum(size for _, size in stats.values())

    ordered = sorted(stats.items(), key=lambda item: item[1][0], reverse=True)
    for i, (category, (count, size)) in enumerate(ordered):
        color = PALETTE[i % len(PALETTE)]
        bar_len = max(1, round(20 * count / max_count))
        bar = paint("█" * bar_len, color) + " " * (20 - bar_len)
        print(f"  {paint(category.ljust(14), color, bold=True)} {bar} "
              f"{str(count).rjust(4)} {'file ' if count == 1 else 'files'}  {paint(human_size(size).rjust(9), 'gray')}")

    print(paint("  " + "─" * 58, "gray"))
    print(f"  {paint('TOTAL'.ljust(14), 'white', bold=True)} {' ' * 20} "
          f"{str(total_files).rjust(4)} files  {paint(human_size(total_bytes).rjust(9), 'gray')}")
    print()


def undo(folder):
    runs = load_log(folder)
    if not runs:
        warn("Nothing to undo. No previous run was found in this folder.")
        return

    last = runs.pop()
    box("Undo", [
        ("Folder", str(folder)),
        ("Run from", last["time"]),
        ("Files", len(last["moves"])),
    ])
    print()

    restored = 0
    touched_dirs = set()
    moves = list(reversed(last["moves"]))

    for index, move in enumerate(moves, start=1):
        src, dest = Path(move["to"]), Path(move["from"])
        try:
            if src.exists() and not dest.exists():
                shutil.move(str(src), str(dest))
                touched_dirs.add(src.parent)
                restored += 1
        except OSError as error:
            fail(f"Could not restore {src.name}: {error}")
        progress_bar(index, len(moves))
    print("\n")

    for directory in touched_dirs:  # remove category folders left empty
        try:
            directory.rmdir()
        except OSError:
            pass

    save_log(folder, runs)
    ok(f"Restored {restored} file(s) to their original place.")


# =============================================================================
# ENTRY POINT
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Sort the files in a folder into sub-folders by type.")
    parser.add_argument("folder", nargs="?", default=str(Path.home() / "Downloads"),
                        help="folder to organize (default: ~/Downloads)")
    parser.add_argument("-n", "--dry-run", action="store_true",
                        help="preview what would happen without moving anything")
    parser.add_argument("-u", "--undo", action="store_true",
                        help="undo the last organize run in this folder")
    parser.add_argument("--no-color", action="store_true",
                        help="disable colors and styling")
    args = parser.parse_args()

    setup_terminal(args.no_color)
    banner()

    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        fail(f"Folder not found: {folder}")
        sys.exit(1)

    try:
        if args.undo:
            undo(folder)
        else:
            organize(folder, args.dry_run)
    except KeyboardInterrupt:
        print()
        warn("Cancelled by user.")
        sys.exit(130)
    print()


if __name__ == "__main__":
    main()

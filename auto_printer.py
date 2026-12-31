"""Watch a folder and automatically print new files.

Run: python auto_printer.py --config config.json
"""

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

DEFAULTS = {
    "watch_dir": "inbox",
    "done_dir": "done",
    "failed_dir": "failed",
    "extensions": [".pdf", ".png", ".jpg", ".jpeg", ".txt"],
    "poll_seconds": 2,
    "backend": "auto",  # auto | cups | windows | command
    "printer": "",  # printer name; empty = system default
    "command": [],  # argv list for backend "command", e.g. ["lp", "-d", "{printer}", "{file}"]
}

log = logging.getLogger("auto-printer")


def load_config(path):
    path = Path(path).resolve()
    cfg = dict(DEFAULTS)
    if path.exists():
        with open(path, encoding="utf-8") as f:
            cfg.update(json.load(f))
        base = path.parent
    else:
        base = Path.cwd()
    for key in ("watch_dir", "done_dir", "failed_dir"):
        p = Path(cfg[key]).expanduser()
        cfg[key] = p if p.is_absolute() else (base / p)
    cfg["extensions"] = {e.lower() if e.startswith(".") else "." + e.lower() for e in cfg["extensions"]}
    cfg["_base"] = base
    return cfg


def resolve_backend(cfg):
    backend = cfg["backend"]
    if backend == "auto":
        return "windows" if os.name == "nt" else "cups"
    if backend not in ("cups", "windows", "command"):
        raise ValueError(f"unknown backend: {backend}")
    return backend


def print_file(cfg, path):
    backend = resolve_backend(cfg)
    printer = cfg.get("printer") or ""
    if backend == "cups":
        cmd = ["lp"] + (["-d", printer] if printer else []) + [str(path)]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    elif backend == "windows":
        # Uses the registered print handler for the file type.
        if printer:
            os.startfile(str(path), "printto", printer)
        else:
            os.startfile(str(path), "print")
    elif backend == "command":
        template = cfg.get("command") or []
        if not template:
            raise ValueError("backend 'command' needs a non-empty 'command' list")
        cmd = [str(arg).format(printer=printer, file=str(path)) for arg in template]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    log.info("printed %s", path.name)


def move_to(directory, path):
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / path.name
    if dest.exists():
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = directory / f"{path.stem}-{stamp}{path.suffix}"
    shutil.move(str(path), str(dest))
    return dest


def candidates(cfg):
    watch = cfg["watch_dir"]
    if not watch.is_dir():
        return []
    return sorted(
        p for p in watch.iterdir()
        if p.is_file() and not p.name.startswith(".") and p.suffix.lower() in cfg["extensions"]
    )


def scan_once(cfg, pending=None):
    """Handle files in watch_dir. Files are printed only when their size and
    mtime match the previous scan (pending is None means print immediately)."""
    ready = []
    for path in candidates(cfg):
        try:
            st = path.stat()
        except FileNotFoundError:
            continue
        sig = (st.st_size, st.st_mtime_ns)
        if pending is None or pending.get(path) == sig:
            ready.append(path)
        else:
            pending[path] = sig
    if pending is not None:
        for path in list(pending):
            if path not in ready and not path.exists():
                pending.pop(path, None)
    for path in ready:
        if pending is not None:
            pending.pop(path, None)
        try:
            print_file(cfg, path)
            move_to(cfg["done_dir"], path)
        except Exception as exc:  # keep watching after a bad file or printer error
            log.error("failed %s: %s", path.name, exc)
            move_to(cfg["failed_dir"], path)
    return len(ready)


def run(cfg, once=False):
    for key in ("watch_dir", "done_dir", "failed_dir"):
        cfg[key].mkdir(parents=True, exist_ok=True)
    log.info(
        "watching %s (backend=%s, printer=%s)",
        cfg["watch_dir"], resolve_backend(cfg), cfg.get("printer") or "default",
    )
    if once:
        scan_once(cfg, pending=None)
        return
    pending = {}
    while True:
        scan_once(cfg, pending)
        time.sleep(cfg["poll_seconds"])


def setup_logging(cfg):
    handlers = [logging.StreamHandler(sys.stdout)]
    try:
        handlers.append(logging.FileHandler(cfg["_base"] / "auto-printer.log", encoding="utf-8"))
    except OSError:
        pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=handlers,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description="Watch a folder and print new files.")
    parser.add_argument("--config", default="config.json", help="path to config file (default: config.json)")
    parser.add_argument("--once", action="store_true", help="process current files once and exit")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    setup_logging(cfg)
    try:
        run(cfg, once=args.once)
    except KeyboardInterrupt:
        log.info("stopped")


if __name__ == "__main__":
    main()

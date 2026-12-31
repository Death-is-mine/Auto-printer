# Auto-printer

Watches a folder and automatically prints new files (PDF, images, text by default). Each file is then moved to `done/` or, if printing failed, to `failed/`. No dependencies beyond Python 3.9+.

## Setup

1. Copy `config.example.json` to `config.json` and edit it (paths are relative to the config file).
2. Run:

```powershell
python auto_printer.py --config config.json
```

Use `--once` to print whatever is in the inbox right now and exit. Logs go to the console and `auto-printer.log`.

## Configuration

| Key | Meaning | Default |
| --- | --- | --- |
| `watch_dir` | Folder to watch (top level only) | `inbox` |
| `done_dir` / `failed_dir` | Where processed files go | `done` / `failed` |
| `extensions` | File types to print | `.pdf .png .jpg .jpeg .txt` |
| `poll_seconds` | How often to scan | `2` |
| `backend` | `auto`, `cups`, `windows`, `command` | `auto` |
| `printer` | Printer name; empty = system default | `""` |
| `command` | Argv list used when `backend` is `command`; `{printer}` and `{file}` are filled in | `[]` |

### Backends

- **cups** (Linux/macOS): runs `lp -d <printer> <file>`.
- **windows**: prints through the app registered for the file type (`Start-Process`-style `printto` if `printer` is set). Reliable for PDFs/images when a default PDF app is installed; some file types have no print handler.
- **command**: runs your own argv list, for example `["lp", "-d", "{printer}", "{file}"]` or `["python", "my_print.py", "{file}"]`. This is also the easiest way to drive network printers via a vendor CLI.
- **auto**: `cups` on Linux/macOS, `windows` on Windows.

A file is printed only after its size and modification time stay the same across two scans, so partially copied files are not sent to the printer early.

## Tests

```powershell
python -m unittest -v
```

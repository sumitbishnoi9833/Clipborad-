# ClipVault — Clipboard History Manager

A lightweight, privacy-conscious clipboard history manager built with Python + PyQt6.

```
clipvault/
├── main.py               ← entry point
├── requirements.txt
├── core/
│   ├── database.py       ← SQLite persistence
│   └── watcher.py        ← clipboard polling + type detection
└── ui/
    ├── main_window.py    ← main GUI window
    └── tray.py           ← system tray icon & app lifecycle
```

## Features

- **History** — captures every clipboard change automatically (polls every 500 ms)
- **Search** — live full-text search across all items
- **Pin items** — pinned items float to the top and survive "clear all"
- **Type detection** — auto-tags items as `text`, `url`, `code`, or `sensitive`
- **Sensitive masking** — passwords/tokens shown as bullets in the list
- **Auto-clear** — toggle to wipe sensitive items 30 s after capture
- **System tray** — lives in the tray; click to open, Escape to hide
- **Persistent** — history stored in `~/.config/clipvault/history.db` (SQLite)

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run
python main.py
```

> Requires Python 3.10+ and PyQt6.  
> On Linux, ensure `libxcb-cursor0` is installed for the Qt platform plugin:
> ```bash
> sudo apt install libxcb-cursor0
> ```

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `Escape` | Hide window |
| `Enter` (in add-input) | Add item |

## Auto-clear Sensitive Items

Toggle **AUTO-CLEAR** in the toolbar. When enabled, any item automatically
detected as sensitive (passwords, API keys, tokens) is deleted from the
database 30 seconds after capture. Pinned sensitive items are never auto-cleared.

## Detection Rules

| Type | Detected by |
|------|-------------|
| `url` | Starts with `http://` or `https://` |
| `sensitive` | Contains keywords: password, token, api_key, sk-, bearer… or a 32+ char hash |
| `code` | Starts with `const`, `def`, `import`, `function`, `#include`, etc. |
| `text` | Everything else |

## Tray Menu

Right-click the tray icon for:
- Open ClipVault
- Clear Sensitive Items
- Clear All (keep pinned)
- Quit

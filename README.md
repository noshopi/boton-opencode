# 🕵️ Orphan-Fixer — OpenCode TUI plugin

A TUI plugin for [OpenCode](https://opencode.ai) that fixes a real pain point: **sessions that silently lock up** after their project folder is moved or renamed.

## The problem it solves

OpenCode stores each session with the directory it was started in. When you move or rename a project folder (for example `C:\krrier` → `C:\proy\krrier1`) and later resume one of the old sessions, the request fails instantly:

```
ERROR prompt_async failed
cause="NotFound: FileSystem.realPath (C:\krrier) (cause: Error: ENOENT: no such file or directory, lstat 'C:\krrier')"
```

The assistant message is created empty, no parts are ever emitted, and the session looks **blocked** — even though the account has plenty of credit. There is no visible error in the UI. The only manual workaround was renaming the folder again so OpenCode would start a fresh session.

This plugin adds a one-click way to detect, repair, and clean up those orphaned sessions directly from the TUI.

## Features

- 🔍 **Magnifier button** pinned to the bottom-right corner of the TUI (visible on both the home screen and inside sessions; clickable with the mouse, highlights on hover).
- ⌨️ **`ctrl+l`** keyboard shortcut, plus a **command-palette entry** (`ctrl+p` → "Lupa: limpiar sesiones huérfanas").
- 📋 **Result popup** with a full report of the operation (see below).
- 🛡 **Safe by design** — makes a backup of the sessions database before any change, never touches the active session, and never touches the current working directory.

## What the cleanup does

Scans the local sessions database (`opencode.db`) for sessions whose directory no longer exists, and for each one:

| Case | Action |
| --- | --- |
| A new location can be found (known mapping or name heuristic, e.g. `C:\krrier` → `C:\proy\krrier1`) | 🔀 **Re-assigns** the session to the new path (table + event log, same format OpenCode writes) |
| No new location, session is tied to the `global` project (not linked to any real project) | 🗑 **Kills** the session (removes messages, parts, events, todos) |
| No new location, session is tied to a git project | ⏸ **Keeps** it untouched and lists it as "no action" |

The heuristic looks for a unique match by folder name (case-insensitive) in `C:\proy` and `C:\`, including numbered renames (`krrier` → `krrier1`). A fixed mapping table covers known renames that the heuristic can't infer (e.g. `C:\mousecontrol` → `C:\proy\MouSnake`).

The popup shows: sessions checked, killed, re-assigned, kept, any errors, and the backup path.

## Installation

1. Copy both files into your global plugins directory:

   - `~/.config/opencode/plugins/` (Linux/macOS)
   - `~/.opencode/plugins/` (this Windows/desktop setup)

2. Restart OpenCode. The 🔍 button appears at the bottom-right, and `ctrl+l` is bound.

## Requirements

- OpenCode TUI 1.18.x
- Python 3 on `PATH` (used by the maintenance script)

## Files

| File | Purpose |
| --- | --- |
| `orphan-fixer.tsx` | TUI plugin: button, keybinding, command, result dialog |
| `fix_orphans.py` | Standalone maintenance script: scan, re-assign, kill, backup, JSON report |

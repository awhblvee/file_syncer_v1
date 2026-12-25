# filesyncerv1

A lightweight, multi-device folder synchronization CLI and background daemon backed by self-hosted Git (Gitea). Built in Python to keep project folders, notes, and configurations automatically synced across macOS, Windows, and Linux machines without relying on third-party cloud storage.

## Features

- **Gitea-Backed Sync:** Uses standard Git operations (`fetch`, `pull --rebase --autostash`, `commit`, `push`) over HTTP/HTTPS or SSH, taking advantage of Gitea's push-to-create repository support.
- **Centralized Registry:** Tracks all synced directories across devices via a Git-backed `registry.json` repository.
- **Background Daemon:** Polls registered folders on a configurable heartbeat (default: ~12 seconds) with isolated per-folder error handling so one failed sync never stalls the rest.
- **Safety Guards:**
  - **Frozen-Conflict Protection:** Detects unresolved merge/rebase states and halts operations on that folder until resolved.
  - **Mass-Delete Guard:** Blocks automated commits/pushes if the number of deleted files in a single tick exceeds a safe threshold (`MAX_DELETES_PER_SEC`).
- **Cross-Platform:** Works seamlessly across macOS, Windows, and Linux workstations.

## Prerequisites

- **Python 3.10+**
- **Git** installed and available in your system `PATH`
- A running **Gitea** instance with push-to-create enabled (or pre-created repositories) and a valid Personal Access Token or configured Git credential helper.

## Installation

1. Clone the repository:
   ```bash
   git clone https://your-gitea-instance.local
   cd filesyncerv1
   ```

2. Configure your environment by creating or editing `config.py`:
   ```python
   GITEA_URL = "http://your-gitea-instance.local:3000"
   GITEA_USER = "awhblvee"
   DEVICE = "mac-studio"  # Unique identifier for the current machine
   REGISTRY_DIR = "~/.filesyncer/registry"
   REGISTRY_REMOTE = f"{GITEA_URL}/{GITEA_USER}/filesyncer-registry.git"
   TICK_SECOND = 12
   MAX_DELETES_PER_SEC = 10
   ```

*(Note: Ensure your Gitea credentials or Personal Access Token are cached via `git credential` or embedded in your remote URL so background operations run non-interactively.)*

## Usage

Run the tool via `python file.py <command> [arguments]`:

| Command | Description | Example |
| :--- | :--- | :--- |
| `init` | Initializes a local folder as a Git repository, creates the remote on Gitea via push-to-create, and registers it. | `python file.py init ~/Projects/notes` |
| `add` | Clones an existing synced folder from the registry onto the current device. | `python file.py add notes ~/Projects/notes` |
| `ls` | Lists all folders currently tracked in the global registry and their local sync status. | `python file.py ls` |
| `sync` | Manually triggers an immediate one-off sync tick across all registered local folders. | `python file.py sync` |
| `daemon` | Starts the continuous background polling loop to automatically sync changes every `TICK_SECOND`. | `python file.py daemon` |

## Architecture Overview

1. **Git Execution Layer (`run_git` / `GitError`):** Wraps `subprocess.run` for all Git commands, capturing `stderr` and raising structured `GitError` exceptions on non-zero exit codes.
2. **SyncFolder:** Stateless folder representation rebuilt on each daemon tick. Handles initialization (`init_and_push`), cloning (`clone`), and synchronization (`tick`), using `git rev-list --count HEAD..origin/main` to detect upstream changes and `git status --porcelain` for local edits.
3. **Registry:** Manages `registry.json` inside a dedicated Git repository so newly initialized folders automatically propagate to other devices.
4. **Daemon:** Iterates through registered folders on a fixed interval, catching `GitError` per folder so network hiccups or merge conflicts remain isolated.

## Running as a Background Service

### Linux (`systemd`)
Create `/etc/systemd/system/filesyncer.service`:
```ini
[Unit]
Description=filesyncerv1 Background Sync Daemon
After=network-online.target

[Service]
User=your-username
WorkingDirectory=/path/to/filesyncerv1
ExecStart=/usr/bin/python3 /path/to/filesyncerv1/file.py daemon
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```
Enable and start the service:
```bash
sudo systemctl enable --now filesyncer.service
```

### macOS (`launchd`)
Create `~/Library/LaunchAgents/com.awhblvee.filesyncer.plist` pointing to your Python executable and `file.py daemon`, then load it with:
```bash
launchctl load ~/Library/LaunchAgents/com.awhblvee.filesyncer.plist
```

### Windows (Task Scheduler)
Create a Basic Task triggered **At log on** that runs `pythonw.exe` with the argument `C:\path\to\filesyncerv1\file.py daemon` to run silently without a console window.

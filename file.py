#!/usr/bin/env python3
#USAGE: python file.py params: init | add | sync | daemon 


import subprocess
import os
import re
import time
import argparse
import json
import requests
from config import (
    GITEA_URL,
    GITEA_USER,
    GITEA_TOKEN,
    DEVICE,
    REGISTRY_DIR,
    REGISTRY_REMOTE,
    TICK_SECOND,
    MAX_DELETES_PER_SEC,
    AUTH_URL,
)




class GitError(RuntimeError):
    """The one exception type in this file. Carries the command, the folder
    and git's own stderr, so every error message tells you exactly what broke."""

def create_repo(name):
     headers = {"Authorization": f"token {GITEA_TOKEN}"}
     payload = {"name": name, "private": True}
     req = requests.post(f"{GITEA_URL.rstrip('/')}/api/v1/user/repos", headers=headers, json=payload)
     if req.status_code not in (201, 409):
          raise GitError(f"Gitea API error: {req.status_code} {req.text}")

def run_git(args, cwd=None):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
        creationflags=flags,
    )
    if result.returncode != 0:
        raise GitError(f"git: {result.stderr.strip()}")
    return result.stdout.strip()


def slugify(name):
    return re.sub(r"[^A-Za-z0-9._-]", "-", name)


class SyncFolder:
     def __init__(self, path, url=None):
        self.path = os.path.abspath(path)
        self.url = url or f"{AUTH_URL}/{GITEA_USER}/{slugify(os.path.basename(self.path))}.git"


     @property
     def name(self):
        return slugify(os.path.basename(self.path))

     def init_and_push(self):
          os.makedirs(self.path, exist_ok=True)
          repo_name = os.path.basename(self.url).removesuffix(".git")
          create_repo(repo_name)
          commands = [
            ["init", "-b", "main"],
            ["remote", "add", "origin", self.url],
            ["add", "-A"],
            ["commit", "--allow-empty", "-m", "initial commit"],
            ["push", "-u", "origin", "main"],
          ]
          for cmd in commands:
               run_git(cmd, self.path)

     def clone(self):
          if os.path.exists(self.path):
             raise GitError(f"{self.path} already exists!")
          parent = os.path.dirname(self.path)
          os.makedirs(parent, exist_ok=True)
          run_git(["clone", self.url, os.path.basename(self.path)], parent)

     def tick(self):
          info = run_git(["fetch", "origin"], self.path)
          count = run_git(["rev-list", "--count", "HEAD..origin/main"], self.path)
          if int(count) > 0:
               run_git(["pull", "--rebase", "--autostash", "origin", "main"], self.path)
          output = run_git(["status", "--porcelain"], self.path)
          if output:
               line = output.splitlines()
               num = 0
               for entry in line:
                    if "D" in entry[:2]:
                         num += 1
               if num > MAX_DELETES_PER_SEC * TICK_SECOND:
                    raise GitError("Exceeded MAX_DELETES")
               run_git(["add", "-A"], self.path)
               run_git(["commit", "-m", f"sync({DEVICE}): {time.strftime('%Y-%m-%d %H:%M:%S')}"], self.path)
               run_git(["push", "origin", "main"], self.path)


def registry_path():
     file_path = os.path.join(os.path.abspath(REGISTRY_DIR), "folders.json")
     return file_path

def load_registry():
     if not os.path.exists(registry_path()):
          return {}
     else:
          with open(registry_path(), "r", encoding="utf-8") as f:
               return json.load(f)

def save_registry(data):
     with open(registry_path(), "w", encoding="utf-8") as f:
          json.dump(data, f, indent=2)


def cmd_init(args):
     reg_obj = SyncFolder(REGISTRY_DIR, url=REGISTRY_REMOTE)
     git_path = os.path.join(REGISTRY_DIR, ".git")
     if not os.path.exists(git_path):
          try:
               reg_obj.clone()
          except GitError:
               reg_obj.init_and_push()
     if not os.path.exists(registry_path()):
          save_registry({})
          reg_obj.tick()

def cmd_add(args):
     folder = SyncFolder(args.path, url=args.url)
     if not os.path.exists(os.path.join(folder.path, ".git")):
          if os.path.exists(folder.path) and os.listdir(folder.path):
               folder.init_and_push()
          else:
               try:
                    folder.clone()
               except GitError:
                    folder.init_and_push()
     data = load_registry()
     entry = data.setdefault(folder.name, {"url": folder.url, "devices": {}})
     entry["url"] = folder.url
     entry["devices"][DEVICE] = folder.path
     save_registry(data)
     SyncFolder(REGISTRY_DIR, url=REGISTRY_REMOTE).tick()

def cmd_sync(args):
     SyncFolder(REGISTRY_DIR, url=REGISTRY_REMOTE).tick()
     for (name, info) in load_registry().items():
          local_path = info.get("devices", {}).get(DEVICE)
          if not local_path:
               continue
          try:
               folder = SyncFolder(local_path, url=info["url"])
               if not os.path.exists(os.path.join(folder.path, ".git")):
                    folder.clone()
               folder.tick()
          except GitError as e:
               print(f"[ERROR] {name}: {e}")
def cmd_daemon(args):
     while True:
          try:
               cmd_sync(args)
          except Exception as e:
               print(f"[DAEMON ERROR] {e}")
          time.sleep(TICK_SECOND)
     




def main():
    parser = argparse.ArgumentParser(description="Gitea-backed folder synchronization tool")
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Initialize or clone the central registry")
    p_init.set_defaults(func=cmd_init)

    # add
    p_add = sub.add_parser("add", help="Add and sync a folder")
    p_add.add_argument("path", help="Local path to the folder")
    p_add.add_argument("--url", default=None, help="Optional custom Gitea remote URL")
    p_add.set_defaults(func=cmd_add)

    # sync
    p_sync = sub.add_parser("sync", help="Run a single sync pass")
    p_sync.set_defaults(func=cmd_sync)

    # daemon
    p_daemon = sub.add_parser("daemon", help="Continuously sync folders in a loop")
    p_daemon.set_defaults(func=cmd_daemon)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()

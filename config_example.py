import os
import re


GITEA_USER= "awhblvee"
GITEA_TOKEN=""
DEVICE = "kar-pc"
TICK_SECOND = 12
MAX_DELETES_PER_SEC = 20
GITEA_URL = "http://192.168.10.88:3000"
AUTH_URL = f"http://{GITEA_USER}:{GITEA_TOKEN}@192.168.10.88:3000"
REGISTRY_DIR = os.path.expanduser("~/.file_syncer/sync-registry")
_reg_slug = re.sub(r"[^A-Za-z0-9._-]", "-", os.path.basename(REGISTRY_DIR))
REGISTRY_REMOTE = f"{AUTH_URL}/{GITEA_USER}/{_reg_slug}.git"
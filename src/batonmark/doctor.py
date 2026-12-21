"""Read-only environment diagnostics."""
import os
from pathlib import Path
import shutil
import sys

from .store import default_path


def diagnose(root, store_path=None):
    root = Path(root).absolute()
    is_default = store_path is None
    path = Path(store_path).absolute() if not is_default else default_path(root)
    checks = {}

    def check(name, passed, detail):
        checks[name] = {"status": "ok" if passed else "error", "detail": detail}

    check("python", sys.version_info >= (3, 11), "Python 3.11 or newer required")
    checks["git"] = {"status": "ok" if shutil.which("git") else "warning", "detail": "Git executable availability (optional)"}
    try:
        external = not path.resolve().is_relative_to(root.resolve())
    except (OSError, RuntimeError):
        external = False
    check("store_location", external, "Store must be outside the artifact directory")
    try:
        root_ok = root.is_dir()
        ancestor = path
        safe = True
        for component in (*reversed((path, *path.parents)), *reversed((root, *root.parents))):
            try:
                info = component.lstat()
            except FileNotFoundError:
                continue
            if component.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400 or not component.is_dir():
                safe = False
        while not ancestor.exists() and ancestor != ancestor.parent:
            ancestor = ancestor.parent
        existing_ok = ancestor.is_dir()
        access = existing_ok and os.access(ancestor, os.R_OK | os.W_OK | os.X_OK)
        root_access = root_ok and os.access(root, os.R_OK | os.X_OK)
    except OSError:
        root_ok = existing_ok = safe = access = root_access = False
    check("existing_paths", root_ok and existing_ok, "Artifact directory and existing store ancestor")
    check("linked_components", safe, "Path components must be directories without links or reparse points")
    check("access", access and root_access, "Artifact read and store read/write access (estimated)")
    hint = "<default store under home>" if is_default else "<external store>"
    return {"status": "error" if any(c["status"] == "error" for c in checks.values()) else "ok", "store": hint, "checks": checks}

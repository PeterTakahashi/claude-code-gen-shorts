#!/usr/bin/env python
"""Daily generate step — PARALLEL via replicated Envato browser profiles.

Each worker drives its own isolated Chrome user-data-dir (a copy of the
logged-in ~/.envato-mcp/profile) with its own agent-browser session, so N shorts
generate concurrently instead of serially. Records each SUCCESS to
daily/state/pending_upload.txt for the 18:00 upload step.

WORKERS controls parallelism (2 = conservative re: Envato rate-limits; raise to 3
if stable, drop to 1 at the first sign of CAPTCHAs / mass download timeouts).
"""
from __future__ import annotations

import glob
import os
import queue
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discover import REPO, to_generate, mp4_path  # noqa: E402

STATE = REPO / "daily" / "state"
PENDING = STATE / "pending_upload.txt"
MAX_BATCH = 40
WORKERS = 2

PROFILE_SRC = Path(os.path.expanduser("~/.envato-mcp/profile"))
WORKER_DIRS = [Path(os.path.expanduser(f"~/.envato-mcp/profile_w{i}")) for i in range(1, WORKERS + 1)]
# Cache dirs we don't need in the worker copies (keeps the rsync small/fast).
RSYNC_EXCLUDES = ["Cache", "Code Cache", "GPUCache", "GraphiteDawnCache",
                  "DawnCache", "DawnGraphiteCache", "Service Worker/CacheStorage",
                  "component_crx_cache", "extensions_crx_cache"]

_pending_lock = threading.Lock()


def _cleanup_browsers() -> None:
    """Kill every agent-browser/Chrome and clear singleton locks in all profile
    dirs, so no stale daemon holds a profile."""
    for pat in ("agent-browser", "envato-mcp/profile"):
        subprocess.run(["pkill", "-9", "-f", pat], capture_output=True)
    for base in [PROFILE_SRC, *WORKER_DIRS]:
        for f in glob.glob(str(base / "Singleton*")):
            try:
                os.unlink(f)
            except OSError:
                pass


def _setup_workers() -> None:
    """Refresh each worker profile from the (now-idle) logged-in main profile so
    they carry current Envato cookies. Incremental rsync — fast after first run."""
    if not PROFILE_SRC.is_dir():
        print(f"[daily-gen] WARNING: {PROFILE_SRC} missing — Envato not logged in?", flush=True)
        return
    excl = []
    for e in RSYNC_EXCLUDES:
        excl += ["--exclude", e]
    for d in WORKER_DIRS:
        d.mkdir(parents=True, exist_ok=True)
        subprocess.run(["rsync", "-a", "--delete", *excl,
                        f"{PROFILE_SRC}/", f"{d}/"], capture_output=True)
        for f in glob.glob(str(d / "Singleton*")):
            try:
                os.unlink(f)
            except OSError:
                pass
    print(f"[daily-gen] worker profiles refreshed: {len(WORKER_DIRS)}", flush=True)


def _add_pending(proj: str, sid: str) -> None:
    key = f"{proj} {sid}"
    with _pending_lock:
        cur = set()
        if PENDING.exists():
            cur = {ln.strip() for ln in PENDING.read_text().splitlines() if ln.strip()}
        if key not in cur:
            with open(PENDING, "a") as f:
                f.write(key + "\n")


def _gen_one(proj: str, sid: str, worker: tuple[Path, str], idx: int, total: int) -> bool:
    profile_dir, session = worker
    env = dict(os.environ)
    env["ENVATO_MCP_PROFILE"] = str(profile_dir)
    env["ENVATO_MCP_SESSION"] = session
    env["AGENT_BROWSER_ARGS"] = "--profile-directory=Profile 1"
    print(f"[daily-gen] ({idx}/{total}) start {proj}/{sid} on {session}", flush=True)
    rc = subprocess.run(
        [f"{REPO}/.venv/bin/python", "-m", "src.remotion_toplist_gen", proj, sid, "--source", "envato"],
        cwd=REPO, env=env, stdin=subprocess.DEVNULL,
    ).returncode
    ok = rc == 0 and mp4_path(proj, sid).exists()
    if ok:
        _add_pending(proj, sid)
        print(f"[daily-gen] ({idx}/{total}) OK {proj}/{sid}", flush=True)
    else:
        print(f"[daily-gen] ({idx}/{total}) FAILED rc={rc} {proj}/{sid}", flush=True)
    return ok


def main() -> int:
    STATE.mkdir(parents=True, exist_ok=True)
    _cleanup_browsers()
    _setup_workers()
    batch = to_generate()[:MAX_BATCH]
    total = len(batch)
    print(f"[daily-gen] {total} shorts to generate across {WORKERS} workers", flush=True)

    slots: "queue.Queue[tuple[Path, str]]" = queue.Queue()
    for i, d in enumerate(WORKER_DIRS, 1):
        slots.put((d, f"envato_w{i}"))

    results = []

    def task(args):
        idx, (proj, sid) = args
        w = slots.get()
        try:
            return _gen_one(proj, sid, w, idx, total)
        finally:
            slots.put(w)

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        results = list(ex.map(task, enumerate(batch, 1)))

    ok = sum(1 for r in results if r)
    npending = len(PENDING.read_text().splitlines()) if PENDING.exists() else 0
    print(f"\n[daily-gen] done: {ok}/{total} ok, pending_upload has {npending} shorts", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

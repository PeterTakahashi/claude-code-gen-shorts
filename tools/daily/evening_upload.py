#!/usr/bin/env python
"""Daily 18:00 upload step. Uploads ONLY the shorts recorded in
daily/state/pending_upload.txt (what today's generate produced), each to its own
channel token, public. Verifies channelTitle, then archives the manifest so
nothing is uploaded twice."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from discover import REPO, CHANNELS, mp4_path, uploaded_sids  # noqa: E402

STATE = REPO / "daily" / "state"
PENDING = STATE / "pending_upload.txt"
TOKEN = {proj: tok for proj, tok in CHANNELS}


def main() -> int:
    if not PENDING.exists():
        print("[daily-upload] nothing pending", flush=True)
        return 0
    items = []
    for ln in PENDING.read_text().splitlines():
        ln = ln.strip()
        if not ln:
            continue
        proj, sid = ln.split()[0], ln.split()[1]
        items.append((proj, sid))
    # group by channel
    by_proj: dict[str, list[str]] = {}
    for proj, sid in items:
        already = uploaded_sids(proj)
        if sid in already:
            continue
        if not mp4_path(proj, sid).exists():
            print(f"[daily-upload] skip (no mp4): {proj}/{sid}", flush=True)
            continue
        by_proj.setdefault(proj, []).append(sid)

    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    total = 0
    for proj, sids in by_proj.items():
        tok = TOKEN.get(proj)
        tokfile = REPO / f".youtube_token.{tok}.json"
        if not tokfile.exists():
            print(f"[daily-upload] MISSING TOKEN {tokfile} — skip {proj}", flush=True)
            continue
        print(f"\n===== UPLOAD {proj} -> {tok} ({len(sids)} shorts) =====", flush=True)
        rc = subprocess.run(
            [f"{REPO}/.venv/bin/python", "-m", "src.youtube_batch_upload_shorts", proj,
             "--token", f".youtube_token.{tok}.json", "--only", ",".join(sids), "--privacy", "public"],
            cwd=REPO, env=env, stdin=subprocess.DEVNULL,
        ).returncode
        print(f"[daily-upload] exit={rc} for {proj}", flush=True)
        if rc == 0:
            total += len(sids)
    # archive the manifest (timestamp passed via argv to keep this import-pure)
    stamp = sys.argv[1] if len(sys.argv) > 1 else "done"
    PENDING.rename(STATE / f"uploaded_{stamp}.txt")
    print(f"\n[daily-upload] uploaded ~{total} shorts; manifest archived", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

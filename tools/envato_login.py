#!/usr/bin/env python
"""Open a headed Chrome window to the Envato sign-in page and wait until the
user has signed in. Cookies persist to ~/.envato-mcp/profile, the same profile
tools/stock_video_fetch.py --source envato reuses.

Run it yourself (a browser window pops up):
  .venv/bin/python tools/envato_login.py

Sign in with your Envato (or Google) account in the window. The script polls
every few seconds and exits once it detects you're logged in (or after the
timeout).
"""
from __future__ import annotations

import subprocess
import sys
import time

from envato_mcp.browser import Browser, BrowserConfig
from envato_mcp.envato import HOME_URL, SIGN_IN_URL


def _close_stale_session() -> None:
    """A headless daemon holding the 'envato' session would block the headed
    window from opening. Close it first so --headed actually takes effect."""
    for args in (["agent-browser", "--session-name", "envato", "close"],
                 ["agent-browser", "close"]):
        try:
            subprocess.run(args, capture_output=True, timeout=20)
        except Exception:  # noqa: BLE001
            pass


def _logged_in(b: Browser) -> bool:
    try:
        b.open(HOME_URL, wait=True, timeout=45.0)
        out = b.eval_js(
            "(!!document.querySelector('[data-test-selector=\"user-menu\"]') "
            "|| document.body.innerText.includes('My account'))"
        )
        return out.strip().lower() == "true"
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    timeout_s = float(sys.argv[1]) if len(sys.argv) > 1 else 360.0
    _close_stale_session()
    b = Browser(BrowserConfig(headed=True))

    if _logged_in(b):
        print("✓ already signed in to Envato — nothing to do.")
        return 0

    print("Opening Envato sign-in window... sign in with Envato or Google.")
    b.open(SIGN_IN_URL, wait=True, timeout=60.0)

    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        time.sleep(5.0)
        if _logged_in(b):
            print("✓ signed in — session saved to ~/.envato-mcp/profile.")
            return 0
        print("  ...waiting for sign-in", flush=True)

    print("timed out waiting for sign-in; re-run when ready.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

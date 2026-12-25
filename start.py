"""Run the site on this computer with real classes.

    python3 start.py                               every subject (about 10 minutes the first time)
    python3 start.py --subjects INFO ORIE STSCI    a quick start with three

Downloads the roster with fetch_roster.py if there is none, it has only some subjects, or it is over 12 hours old,
then opens the site at http://localhost:8000. If a download fails, the last good one is used.
"""
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROSTER = HERE / "public" / "roster.json"


def is_fresh(path, now=None):
    try:
        meta = json.loads(path.read_text(encoding="utf-8"))["meta"]
        fetched = datetime.fromisoformat(meta["fetched"])
    except (OSError, ValueError, KeyError):
        return False
    if meta.get("partial"):  # left over from a quick start with a few subjects
        return False
    return (now or datetime.now(timezone.utc)) - fetched < timedelta(hours=12)


def main():
    options = sys.argv[1:]  # passed on to fetch_roster.py
    if options or not is_fresh(ROSTER):
        done = subprocess.run([sys.executable, HERE / "fetch_roster.py", "--strict", "--out", ROSTER, *options])
        if done.returncode:
            if not ROSTER.exists():
                sys.exit("No classes downloaded yet, so there is nothing to show.")
            print("Download failed. Showing the last good one.")
    server = ThreadingHTTPServer(("127.0.0.1", 8000), partial(SimpleHTTPRequestHandler, directory=HERE / "public"))
    print("Open http://localhost:8000 (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

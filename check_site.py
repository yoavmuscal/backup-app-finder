"""Check that the live site works and its class data is fresh. Reads only our own site, never Cornell's.

    python3 check_site.py https://YOUR-SITE

GitHub runs this once a day and emails you if it fails (see .github/workflows/site.yml).
"""
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

MAX_HOURS = 20  # older than this means two refreshes in a row were missed


def fetch(url, body=None, headers=None):
    request = urllib.request.Request(url, data=body, headers={"User-Agent": "backup-course-finder-check", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.headers, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, ""


def check_roster(text, now=None):
    """Problems with the class data, as a list of plain sentences."""
    try:
        roster = json.loads(text)
        fetched, courses = datetime.fromisoformat(roster["meta"]["fetched"]), roster["courses"]
        sections = [s for c in courses for g in c["groups"] for s in g["secs"]]
    except (ValueError, KeyError, TypeError):
        return ["The class data can't be read."]
    hours = ((now or datetime.now(timezone.utc)) - fetched).total_seconds() / 3600
    problems = []
    if hours > MAX_HOURS:
        problems.append(f"The class data is {hours:.0f} hours old, so refreshes are failing.")
    if len(courses) < 1000 or roster["meta"].get("partial"):
        problems.append(f"Only {len(courses)} classes loaded.")
    if not any(s["open"] == "O" for s in sections):
        problems.append("No class has open seats, so the seat data is probably missing.")
    return problems


def check(site):
    problems = []

    def expect(name, ok):
        print(("ok    " if ok else "FAIL  ") + name)
        if not ok:
            problems.append(name)

    status, headers, page = fetch(site + "/")
    expect("the page loads", status == 200 and 'id="start"' in page)
    expect("security headers are on", "default-src" in (headers.get("Content-Security-Policy") or ""))
    status, _, text = fetch(site + "/roster.json")
    expect("the class data loads", status == 200)
    for problem in check_roster(text) if status == 200 else []:
        expect(problem, False)
    expect("a wrong address gives a 404", fetch(site + "/no-such-page")[0] == 404)
    # Neither request below adds to the counts.
    expect("the step counter turns away other sites", fetch(site + "/step", b"opened")[0] == 403)
    expect("the step counter turns away unknown steps", fetch(site + "/step", b"not a step", {"Origin": site})[0] == 400)
    return problems


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].startswith("http"):
        sys.exit("Give the site's address: python3 check_site.py https://YOUR-SITE")
    sys.exit(1 if check(sys.argv[1].rstrip("/")) else 0)

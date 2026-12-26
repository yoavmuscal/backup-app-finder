"""Show how many visits reached each step on the live site.

    python3 counts.py        last 30 days
    python3 counts.py 7      last 7 days

Needs two environment variables: CLOUDFLARE_ACCOUNT_ID, and CLOUDFLARE_API_TOKEN with
the "Account Analytics: Read" permission. Never put the token in a file here.
A reload counts as a new visit. Cloudflare keeps the counts for three months.
"""
import json
import os
import sys
import urllib.error
import urllib.request

STEPS = ["opened", "data failed", "page error", "chose full class", "no full class", "chose requirement", "chose anything open",
         "results: some fit", "results: fit with a switch", "results: none fit",
         "next match", "live listing", "added class"]


def report(rows):
    counts = {row["step"]: int(float(row["visits"])) for row in rows}
    lines = [f"{step:28}{counts.get(step, 0):>7}" for step in STEPS]
    results = sum(counts.get(step, 0) for step in STEPS if step.startswith("results: "))
    if results:
        lines.append(f"\n{counts.get('added class', 0) / results:.0%} of visits with results added a class")
        lines.append(f"{counts.get('results: none fit', 0) / results:.0%} of visits with results found nothing that fits")
    return "\n".join(lines)


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    account, token = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    if not account or not token:
        sys.exit("Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN first. The top of counts.py says what they need.")
    query = ("SELECT blob1 AS step, SUM(_sample_interval) AS visits FROM class_finder_steps "
             f"WHERE timestamp > NOW() - INTERVAL '{days}' DAY GROUP BY step")
    request = urllib.request.Request(
        f"https://api.cloudflare.com/client/v4/accounts/{account}/analytics_engine/sql",
        data=query.encode(), headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            rows = json.load(response)["data"]
    except urllib.error.HTTPError as error:
        sys.exit(f"Cloudflare answered {error.code}: {error.read().decode()[:300]}")
    print(f"Last {days} days\n\n{report(rows)}")


if __name__ == "__main__":
    main()

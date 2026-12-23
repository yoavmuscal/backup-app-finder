# Backup class finder

Helps Cornell students in add/drop: when a class is full, find an open one that fits the rest of their week and counts for the same requirement.

## Decisions already made

- Data comes only from Cornell's public Class Roster API. No CoursePlan data, no scraping, nothing behind a NetID login.
- At most 1 API request per second. Do not download the full roster just to test: use `--subjects INFO ORIE STSCI`.
- No accounts. A student's schedule stays in their browser (localStorage) and is never sent anywhere.
- Three questions, one per screen: full class, requirement, classes being kept. Then one suggestion at a time.
- Dark blue design. White is reserved for the next step and the suggested class. Phone comes first.
- Do not build seat alerts (CourseGrab and Coursicle do that) or a multi-year planner.
- Unofficial: no Cornell logos, and no "Cornell" in the product name or domain.

## Product and hosting

- This is a website, hosted on Cloudflare Workers with static assets. It is not a mobile app.
- Repository: https://github.com/yoavmuscal/backup-app-finder
- "Backup class finder" is a working title. Yoav will choose the name, so do not invent one. When he does, change it in `public/index.html` (the title tag, the search description and `#name`), `README.md`, and the User-Agent in `fetch_roster.py`.

## Files

- `public/index.html`: the whole page, with no build step. Falls back to made-up sample classes (codes starting with X) if `roster.json` is missing.
- `fetch_roster.py`: downloads the roster. Python standard library only.
- `worker.js`: starts a rebuild on schedule through the `DEPLOY_HOOK` secret.
- `wrangler.jsonc`: Cloudflare settings, including the refresh times.

`public/roster.json` is generated. Do not commit it, and never commit the deploy hook.

## Run it locally

    python3 fetch_roster.py --subjects INFO ORIE STSCI --out public/roster.json
    python3 -m http.server 8000 --directory public

## Known so far

- `openStatus` (O open, C closed, W waitlist) came back for all 163 INFO sections in SP27 on 2026-12-23. Cornell's documentation does not mention this field, so check for it.
- Requirement codes are in `crseAttrs` and `crseAttrValueGroups`, under "Distribution Requirements".
- Class rooms require a NetID, so walking time is out of scope.

## Not checked yet

- `fetch_roster.py` against the live API. It has only been tested on made-up responses.
- The Cloudflare build and scheduled refresh.
- Whether the same class listed under two subjects shows up as two suggestions.
- Whether "open" includes seats reserved for certain majors.

## Limits to keep visible to students

Seat data can be a day old, and an open class may still be restricted. Always link to the live listing.

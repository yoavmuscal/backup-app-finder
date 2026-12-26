# Backup course finder

Helps Cornell students in add/drop: when a class is full, find an open one that fits the rest of their week and counts for the same requirement.

## Decisions already made

- Data comes only from Cornell's public Class Roster API. No CoursePlan data, no scraping, nothing behind a NetID login.
- At most 1 API request per second. Do not download the full roster just to test: use `--subjects INFO ORIE STSCI`.
- Refresh twice a day, late morning and evening. The times are in `wrangler.jsonc`, in UTC.
- The script waits 3 seconds between requests, slower than Cornell requires. Keep it that way.
- If Cornell refuses a request (401, 403 or 429), stop. Never retry around a block.
- No accounts. A student's schedule stays in their browser (localStorage) and is never sent anywhere.
- Count only how many visits reach each step, by the step's name. Never send a class, requirement, schedule or ID. Step names live in `worker.js`, `counts.py` and the page, and a test checks they match.
- Suggestion order: undergraduate first, then fewest barriers (permission, limits, prerequisites), same credits, closest level, most shared requirements, same subject, then alphabetical.
- Three questions, one per screen: full class, requirement, current schedule ("What's already on your schedule?"). Then one suggestion at a time.
- The first screen says "Your class is full, but there are other options", and its example schedule acts that out once in about 3 seconds. It stops when the student types, and people who turn off motion see the finished picture. Keep it an explanation, not decoration.
- A suggestion shows a few plain facts: when seats were checked, the requirement, the credits, and any prerequisites or limits. Keep it that short.
- The page guesses a section when a class has several, marks it as a guess, and asks the student to confirm it. If they skip that, the suggestion says so.
- On phones the answers fold into one line and empty hours shrink, so the suggested class stays in view.
- Requirements belong to one college, so the student picks a college first and then one requirement.
- The weekly schedule is the main visual. On desktop it sits beside every question; the full class is crossed out in it.
- Dark blue design. White is reserved for the next step and the suggested class. Phone comes first.
- Do not build seat alerts (CourseGrab and Coursicle do that) or a multi-year planner.
- Unofficial: no Cornell logos, and no "Cornell" in the product name or domain.

## Product and hosting

- This is a website, not a mobile app. It is live at https://backupcoursefinder.com since 2026-12-25, on Cloudflare Workers with static assets.
- Merging to `main` starts a Cloudflare build, which downloads the full roster and deploys. Changes only to `*.md`, `docs/*`, `.gitignore` or `counts.py` should not: Yoav excluded them under Build watch paths in Cloudflare on 2026-12-25. Never run `wrangler deploy` from a computer, and do not deploy or merge without Yoav's approval.
- `README.md` is a public case study in the style of Yoav's portfolio. Keep hosting steps out of it: they are in `HOSTING.local.md`, which is only on Yoav's computer and not in git.
- Repository: https://github.com/yoavmuscal/backup-app-finder
- Yoav chose the name "Backup course finder" and the domain backupcoursefinder.com on 2026-12-25. The page still says "class" in its questions, like Cornell's Class Roster. The site launches on the free workers.dev address first, and the domain is connected later.

## Files

- `public/index.html`: the whole page, with no build step. Without `roster.json` it shows made-up sample classes (codes starting with X) on localhost only. Anywhere else it says the data didn't load.
- `fetch_roster.py`: downloads the roster. Python standard library only.
- `start.py`: runs the site locally. Calls `fetch_roster.py` when the data is missing or over 12 hours old.
- `tests/`: `test_fetch.py` (download, no internet), `worker.test.mjs`, and `page.test.mjs` (clicks through the page with made-up classes; needs Playwright). GitHub runs them all on pull requests and on `main`.
- `check_site.py`: checks the live site and how old its data is. GitHub runs it daily once the `SITE_URL` variable is set.
- `public/_headers`: security headers. A new outside host, such as a font or script, must be added there or browsers block it.
- `worker.js`: starts a rebuild on schedule through the `DEPLOY_HOOK` secret, records the step counts, and serves the 404 page.
- `counts.py`: prints the step counts from the live site. Its token stays in an environment variable.
- `wrangler.jsonc`: Cloudflare settings, including the refresh times.

`public/roster.json` is generated. Do not commit it, and never commit the deploy hook.

## Run it locally

    python3 start.py --subjects INFO ORIE STSCI
    python3 -m unittest discover tests
    node --test tests/*.test.mjs

## Known so far

- `openStatus` (O open, C closed, W waitlist) came back for all 163 INFO sections in SP27 on 2026-12-23. Cornell's documentation does not mention this field, so check for it.
- Requirement codes are in `crseAttrs` and `crseAttrValueGroups`, under "Distribution Requirements".
- Class rooms require a NetID, so walking time is out of scope.
- On 2026-12-23 the full SP27 download (173 subjects, 4,630 classes, 8,902 sections, about 4 minutes at the old speed, about 10 now) matched the raw API for seats, times, sections, class-level credits and requirement codes.
- Cornell's API page allows up to 1 request per second and gives coursenroll@cornell.edu for questions. Its robots.txt also disallows `/api/` for crawlers, so ask them before hosting this publicly.
- An API response on 2026-12-23 had a Last-Modified time of 00:25 UTC that day (7:25 PM Eastern the evening before), so data may refresh only once a day. Not confirmed: one sample.
- One class can have several codes. `simpleCombinations` links them, and the script saves them as `same`. The page never suggests the full class or a kept class under another code, and shows linked codes once.
- "Open" does not mean open to everyone. The API gives no reserved seat counts, only text in notes and `catalogEnrollmentPriority`, plus `addConsent`. The script keeps notes that match the `LIMITS` word list, so an oddly worded limit can be missed.
- Some classes have different requirement codes on the course and on its sections. Use the course's codes: the public class page shows those (checked on AEM 2010 and AMST 2208).
- Meetings have their own dates. The script saves them (`w`) only when they differ from the most common ones, and the page uses them to check overlaps.
- Cloudflare's free plan allows 20 minutes per build and 3,000 build minutes a month. Two 10-minute downloads a day use about 600.
- On 2026-12-23 the schedule, deploy hook, download and new data on the page worked together locally with `wrangler dev`. The hook was a stand-in for Cloudflare's.
- Cornell often lists each lecture as its own group (277 undergraduate classes in SP27, such as AEM 1200). The section menu must offer sections from every group.
- Credits can depend on the section group: 48 classes in SP27, such as BIOEE 1610 (3 or 4). The script saves them on the group (`cr`) and the page shows and filters by the suggested group's credits.
- On 2026-12-24, 560 simulated students clicked through the page in a browser. After the credits fix, every requirement list, suggestion, credit, time and class number shown matched the raw API.
- Saved classes are found again by section number each time the data loads. Cancelled sections become guesses to confirm, and cancelled classes are named to the student.
- Unconfirmed guesses move when something added later clashes with them (`settle()`). Confirmed sections never move.
- Clicks within 350 ms of a new screen are ignored, so a double tap can't skip a question. Scripted tests must wait or call `element.click()`.
- On 2026-12-25 the whole flow also worked in WebKitGTK, the open-source version of Safari's engine. That is close to Safari, not the same.
- The page hides classes taught away from Ithaca and ranks graduate and professional classes last.

## Not checked yet

- Rate limiting on `/step` is not set up. Someone could inflate the counts, but not read or change anything.
- The build, deploy hook, schedule and step counts on Cloudflare itself.
- The page on a real phone. It has only been tested in a browser at phone size.

## Limits to keep visible to students

Seat data can be a day old, and an open class may still be restricted. Always link to the live listing.

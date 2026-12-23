# Backup class finder

A tool to help you navigate Cornell's add/drop session.

When a class is full, find an open one that fits the rest of your week and counts for the same requirement. Works without Stellic or a login.

Unofficial student project. Not run or endorsed by Cornell University.

## How it works

1. `fetch_roster.py` downloads classes, times, seat status and requirement codes from the public [Class Roster API](https://classes.cornell.edu/content/SP27/api-details). It waits over a second between requests, as Cornell asks.
2. Cloudflare runs it four times a day and publishes the result beside the page.
3. `public/index.html` does the matching in the browser. A student's schedule never leaves their device.

If a download fails or looks incomplete, the build stops and the last good version stays up.

## Run it locally

    python3 fetch_roster.py --subjects INFO ORIE STSCI --out public/roster.json
    python3 -m http.server 8000 --directory public

Then open http://localhost:8000. Without `roster.json`, the page shows made-up sample classes.

## Host it on Cloudflare

1. In Cloudflare, create a Worker from this GitHub repository. Name it `backup-app-finder`, the same as in `wrangler.jsonc`.
2. Build command: `python3 fetch_roster.py --roster SP27 --strict --out public/roster.json`
3. Deploy command: `npx wrangler deploy`
4. After the first deploy, create a deploy hook for the `main` branch in the Worker's build settings.
5. Add the hook's address to the Worker as a secret named `DEPLOY_HOOK`. Never commit it: anyone who has it can start builds.

## Each semester

Change `SP27` in the Cloudflare build command to the new roster code, such as `FA27`.

## Limits

- Seat status is only as fresh as the last download and Cornell's own data. Students should check the live listing before enrolling.
- Only college requirement codes in the roster are covered, not major requirements.
- An open class can still be limited to certain majors or years.
- Half-semester classes are treated as running all semester.

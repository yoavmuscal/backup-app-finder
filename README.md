# Backup class finder

A tool to help you navigate Cornell's add/drop session.

When a class is full, find an open one that fits the rest of your week and counts for the same requirement. Works without Stellic or a login.

Unofficial student project. Not run or endorsed by Cornell University.

## How it works

1. `fetch_roster.py` downloads classes, times, seat status and requirement codes from the public [Class Roster API](https://classes.cornell.edu/content/SP27/api-details). It waits 3 seconds between requests; Cornell's limit is one per second.
2. Once hosted, Cloudflare will run it twice a day, late morning and evening, and publish the result beside the page.
3. `public/index.html` does the matching in the browser. A student's schedule never leaves their device.

If a download fails or looks incomplete, the build stops and the last good version stays up.

## Run it locally

    python3 start.py

This downloads every subject with `fetch_roster.py` (about 10 minutes the first time, then again only when the data is over 12 hours old) and opens the site at http://localhost:8000. For a quick start with three subjects, which replaces the full download:

    python3 start.py --subjects INFO ORIE STSCI

On your own computer, the page shows made-up sample classes if there is no `roster.json`. Anywhere else it says the data didn't load, so a student never sees made-up classes.

To check it on a phone on the same Wi-Fi, run `python3 -m http.server 8000 --bind 0.0.0.0 --directory public` and open `http://<your computer's IP address>:8000` on the phone.

## Tests

    python3 -m unittest discover tests

These need no internet. They cover the download and conversion, not the page.

## Host it on Cloudflare

1. In Cloudflare, create a Worker from this GitHub repository. Name it `backup-app-finder`, the same as in `wrangler.jsonc`.
2. Build command: `python3 fetch_roster.py --roster SP27 --strict --out public/roster.json`
3. Deploy command: `npx wrangler deploy`
4. After the first deploy, create a deploy hook for the `main` branch in the Worker's build settings.
5. Add the hook's address to the Worker as a secret named `DEPLOY_HOOK`. Never commit it: anyone who has it can start builds.

## Before launch

- [ ] Choose the name.
- [ ] Ask coursenroll@cornell.edu about hosting this and refreshing twice a day.
- [ ] Test on a real iPhone and Android phone.
- [ ] Watch two or three students use it.
- [ ] Set up Cloudflare, then check that a scheduled refresh publishes new data.

## Each semester

Change `SP27` in the Cloudflare build command to the new roster code, such as `FA27`.

## Limits

- Seat status is only as fresh as the last download and Cornell's own data. Students should check the live listing before enrolling.
- Only college requirement codes in the roster are covered, not major requirements.
- An open class can still be limited to certain majors or years. The page shows the limits Cornell lists, but Cornell doesn't publish how many seats are reserved.
- Classes taught away from Ithaca are hidden.
- Half-semester classes show their dates, but overlaps are checked as if they ran all semester. Some that would fit are left out.

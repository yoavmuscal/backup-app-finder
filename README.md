# Backup course finder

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

These need no internet. They cover the download, the conversion and the live-site check. The page and the Worker have their own tests, with made-up classes:

    npm install --no-save --no-package-lock playwright
    npx playwright install chromium
    node --test tests/*.test.mjs

GitHub runs all of them on every pull request and every change to `main`. None of them contact Cornell.

## Host it on Cloudflare

You need a free Cloudflare account and access to this GitHub repository. Cloudflare builds the `main` branch, so merge your changes there first. Button names in the dashboard may differ slightly.

### Put the site online

1. In the Cloudflare dashboard, open Workers & Pages and create a Worker by importing this GitHub repository. Name it `backup-app-finder`, the same as in `wrangler.jsonc`.
2. Set the build command:

       python3 fetch_roster.py --roster SP27 --strict --out public/roster.json

3. Set the deploy command:

       npx wrangler deploy

4. Turn off builds for branches other than `main`. If you don't see this yet, look in the Worker's Settings, under Builds, after you create it. Every build downloads all the classes from Cornell, so each extra build adds a download on top of the two a day. Merging to `main` also starts one, so group changes together.
5. Deploy. The build takes about 10 minutes. If it asks you to turn on Analytics Engine, do that and retry.
6. Open the Worker's address, shown in the dashboard. The bottom of the first screen should say how many classes loaded and when they were updated.

### Connect backupcoursefinder.com

1. Add the domain to the same Cloudflare account. If you bought it somewhere else, change its nameservers at the seller to the two Cloudflare gives you, and wait until Cloudflare shows it as active.
2. The domain is already set under `routes` in `wrangler.jsonc`, so the next Cloudflare build of `main` connects it and sets up the DNS record and HTTPS. Don't merge that setting before the domain is active, or the build may fail. The free workers.dev address keeps working.
3. Open https://backupcoursefinder.com and check the first screen. If you already set `SITE_URL`, change it to this address.

Schedules are saved per address, so anyone who used the free address has to enter theirs again.

### Turn on the two daily refreshes

1. In the Worker's Settings, under Builds, create a deploy hook for the `main` branch and copy its address.
2. In Settings, add the address as a secret named `DEPLOY_HOOK`, in the Worker's own variables and secrets, not the build ones. Never commit or share it: anyone who has it can start builds.

The refresh times are already set in `wrangler.jsonc`.

### Check that a refresh publishes new data

1. See when the live data was downloaded (the time is in UTC):

       curl -s https://YOUR-SITE/roster.json | head -c 90

2. Test the hook: `curl -X POST "YOUR-HOOK-ADDRESS"`. A build should appear in the Worker's Builds list. When it finishes, run step 1 again: the time should be new.
3. Test the schedule: wait for the next run (10:47 AM or 8:47 PM Eastern, an hour later in summer), give it 15 minutes, and run step 1 again.

If a refresh fails, the site keeps the last good data and tells students how old it is.

### Watch the live site

1. Run the check yourself after a deploy: `python3 check_site.py https://YOUR-SITE`
2. Have GitHub run it every day: in this repository's Settings, under Secrets and variables, Actions, Variables, add `SITE_URL` with the site's address. GitHub emails you if the site is down or two refreshes in a row were missed.
3. The picture shown when someone shares the link loads from backupcoursefinder.com, so it appears once that domain is connected.

Errors from the Worker, such as a refresh that couldn't start, are in its Logs in Cloudflare.

### If something goes wrong

- **A build fails:** open it in the Worker's Builds list and read the last lines of the log.
- **The log says Cornell refused the request (401, 403 or 429):** don't retry. Wait at least a few hours. If it happens again, stop the refreshes and email coursenroll@cornell.edu.
- **The page says the class data didn't load:** check that the build command ends with `--out public/roster.json`.
- **A change broke the site:** in the Worker's Deployments, open the menu on the last good version and choose Rollback. Then revert the change on `main` too, or the next refresh will publish it again.
- **You need to stop the refreshes:** delete the `DEPLOY_HOOK` secret and the deploy hook. The site stays up with its last data.

## See how people use it

The live site counts how many visits reach each step, such as "results: none fit" or "added class". It never records a class, schedule or person, and skips browsers that ask not to be tracked.

Create a Cloudflare API token with the "Account Analytics: Read" permission, set `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in your terminal, then:

    python3 counts.py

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
- Suggestions are ranked by what Cornell lists. An unusually worded limit can be missed.

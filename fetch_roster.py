"""Download Cornell's public Class Roster into roster.json for the backup class finder.

    python3 fetch_roster.py                      every subject (about 10 minutes)
    python3 fetch_roster.py --subjects INFO ORIE  just these
    python3 fetch_roster.py --roster FA27         another semester

Needs only Python 3. No login. Waits 3 seconds between requests. Cornell allows
one per second, so this stays well under the limit.
"""
import argparse
import html
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone

WAIT = 3  # seconds before every request; never go below 1
API = "https://classes.cornell.edu/api/2.0/"
HEADERS = {"User-Agent": "backup-class-finder/0.1 (unofficial student project)"}


def get(method, **params):
    """Return the 'data' part of one API response, or None if it has no classes."""
    url = f"{API}{method}.json?{urllib.parse.urlencode(params)}"
    for attempt in range(3):
        time.sleep(WAIT * (1 + attempt * 3))  # 3, then 12, then 21 seconds
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=30) as response:
                answer = json.load(response)
            if not isinstance(answer, dict):
                raise ValueError("not a class list")
            return answer.get("data")
        except urllib.error.HTTPError as error:
            if error.code == 404:  # the subject has no classes this term
                return None
            if error.code in (401, 403, 429):  # 429 means too many requests, so never retry it
                sys.exit(f"Cornell refused the request ({error.code}). Nothing saved. "
                         "Wait at least a few hours before trying again.")
            problem = error
        except (OSError, http.client.HTTPException, ValueError) as error:  # no connection, cut off, or not JSON
            problem = error
    raise RuntimeError(f"{url} failed: {problem}")


def minutes(text):
    """'01:25PM' -> 805"""
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*([AP]M)\s*", text or "", re.I)
    if not match:
        return None
    hour, minute, half = int(match[1]) % 12, int(match[2]), match[3].upper()
    return (hour + (12 if half == "PM" else 0)) * 60 + minute


def iso(text):
    """'01/25/2027' -> '2027-01-25', which sorts in date order"""
    month, day, year = text.split("/")
    return f"{year}-{month}-{day}"


def plain(text):
    return html.unescape(re.sub(r"<[^>]+>", " ", text or "")).strip()


# Notes that say who can enroll. Most other notes are syllabus links and help pages.
LIMITS = re.compile(r"limited|reserv|restrict|permission|permit|priority|waitlist|wait list|\bonly\b"
                    r"|application|\bapply\b|majors?\b|consent|open to|intended for|preference|eligib|audition|\bseats?\b|enroll in|to enroll"
                    r"|register under|request enrollment|enrollment requests", re.I)


def convert_section(section):
    meets = []
    for meeting in section.get("meetings") or []:
        start, end = minutes(meeting.get("timeStart")), minutes(meeting.get("timeEnd"))
        days = (meeting.get("pattern") or "").replace("Su", "U")
        if days and start is not None and end is not None:
            meet = {"d": days, "s": start, "e": end}
            if meeting.get("startDt") and meeting.get("endDt"):
                meet["w"] = [iso(meeting["startDt"]), iso(meeting["endDt"])]
            meets.append(meet)
    extra = {}  # saved only when there is something to say, to keep the file small
    if section.get("addConsent") in ("I", "D"):
        extra["con"] = section["addConsent"]  # I instructor, D department
    notes = [plain(note.get("descrlong")) for note in section.get("notes") or []]
    notes = [note for note in notes if LIMITS.search(note)]
    if notes:
        extra["note"] = notes
    if section.get("location") not in (None, "", "ITH"):
        extra["loc"] = section["location"]
    return {
        "ty": section.get("ssrComponent") or "?",
        "sec": str(section.get("section") or ""),
        "nbr": str(section.get("classNbr") or ""),
        "open": section.get("openStatus") or "?",
        "meets": meets,
        **extra,
    }


def convert(course):
    groups, low, high = [], [], []
    for group in course.get("enrollGroups") or []:
        sections = [convert_section(s) for s in group.get("classSections") or []]
        if sections:
            # The same class listed under other codes, such as INFO 2770 and CS 2770.
            same = [f"{c['subject']} {c['catalogNbr']}" for c in group.get("simpleCombinations") or []]
            groups.append({"opt": group.get("componentsOptional") or [], "same": same, "secs": sections})
            low.append(group.get("unitsMinimum") or 0)
            high.append(group.get("unitsMaximum") or 0)
    if not groups:
        return None
    if len(set(zip(low, high))) > 1:  # credits depend on the section, as in BIOEE 1610 (3 or 4)
        for saved, *credits in zip(groups, low, high):
            saved["cr"] = credits
    needs = {}
    for attr in course.get("crseAttrs") or []:
        kind = f"{attr.get('attrDescr', '')} {attr.get('attrDescrShort', '')}"
        if "distr" in kind.lower() and attr.get("crseAttrValue"):
            # "AG-Social and Behavioral Analysis". The short "descr" cuts words, as in "Behvl".
            name = re.sub(r"^[A-Z]{2,3}-", "", attr.get("descrformal") or attr.get("descr") or "")
            needs[attr["crseAttrValue"]] = name or attr["crseAttrValue"]
    # The same codes also come as text, such as "(CHPH-AG, OPHLS-AG), (SCT-IL)".
    for group in course.get("crseAttrValueGroups") or []:
        if "distr" in (group.get("attrDescr") or "").lower():
            for code in re.findall(r"[A-Z]+-[A-Z]+", group.get("crseAttrValues") or ""):
                needs.setdefault(code, code)
    return {
        "id": f"{course['subject']} {course['catalogNbr']}",
        "title": plain(course.get("titleLong") or course.get("titleShort")),
        "cr": [min(low), max(high)],
        "career": course.get("acadCareer") or "",
        "req": [{"v": value, "d": name} for value, name in needs.items()],
        "pre": plain(course.get("catalogPrereq")),
        "lim": plain(course.get("catalogEnrollmentPriority")),
        "groups": groups,
    }


def drop_usual_dates(courses):
    """Most classes meet all semester, so keep dates only on meetings that don't."""
    meets = [m for c in courses for g in c["groups"] for s in g["secs"] for m in s["meets"]]
    dates = Counter(tuple(m["w"]) for m in meets if "w" in m)
    usual = list(dates.most_common(1)[0][0]) if dates else None
    for meet in meets:
        if meet.get("w") == usual:
            meet.pop("w", None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--roster", default="SP27")
    parser.add_argument("--subjects", nargs="*")
    parser.add_argument("--out", default="roster.json")
    parser.add_argument("--strict", action="store_true",
                        help="save nothing unless every subject downloads and the result looks complete")
    args = parser.parse_args()

    subjects = args.subjects
    if not subjects:
        try:
            subjects = [s["value"] for s in (get("config/subjects", roster=args.roster) or {}).get("subjects", [])]
        except RuntimeError as error:
            sys.exit(f"Nothing saved. The site may be down, so try again later. ({error})")
    if not subjects:
        sys.exit(f"No subjects found for {args.roster}. Check the roster code.")

    courses, failed, in_a_row = {}, [], 0
    queue = [(subject, True) for subject in subjects]
    for number, (subject, first_try) in enumerate(queue, 1):  # a failed subject rejoins the end once
        try:
            data = get("search/classes", roster=args.roster, subject=subject.upper()) or {}
        except RuntimeError as error:
            print(error, file=sys.stderr)
            in_a_row += 1
            if in_a_row == 3:
                sys.exit("Nothing saved. Three subjects failed in a row, so the site may be down. Try again later.")
            if first_try:
                queue.append((subject, False))
            else:
                failed.append(subject)
            continue
        in_a_row = 0
        for raw in data.get("classes") or []:
            course = convert(raw)
            if course:
                if course["id"] in courses:  # same code listed twice (e.g. topics)
                    first = courses[course["id"]]
                    for listing in (first, course):
                        for group in listing["groups"]:
                            group.setdefault("cr", listing["cr"])
                    first["groups"] += course["groups"]
                    first["cr"] = [min(first["cr"][0], course["cr"][0]), max(first["cr"][1], course["cr"][1])]
                else:
                    courses[course["id"]] = course
        print(f"{number}/{len(queue)} {subject}: {len(courses)} classes so far")

    if not courses:
        sys.exit("No classes came back, so nothing was saved.")

    sections = [s for c in courses.values() for g in c["groups"] for s in g["secs"]]
    status = Counter(s["open"] for s in sections)
    if args.strict:
        if failed:
            sys.exit(f"Nothing saved. These subjects failed twice: {' '.join(failed)}")
        if not status["O"]:
            sys.exit("Nothing saved. No open seats were found, so the seat data looks wrong.")
        if not args.subjects and len(courses) < 2000:
            sys.exit(f"Nothing saved. Only {len(courses)} classes came back, which looks incomplete.")
    drop_usual_dates(courses.values())
    fetched = datetime.now(timezone.utc).isoformat()
    with open(args.out, "w", encoding="utf-8") as file:
        json.dump({"meta": {"roster": args.roster, "fetched": fetched, "partial": bool(args.subjects)}, "courses": list(courses.values())},
                  file, ensure_ascii=False, separators=(",", ":"))

    print(f"\nSaved {len(courses)} classes to {args.out}")
    print(f"Seat status (O open, C closed, W waitlist, ? missing): {dict(status)}")
    print(f"Sections with meeting times: {sum(bool(s['meets']) for s in sections)} of {len(sections)}")
    print(f"Classes with a distribution requirement: {sum(bool(c['req']) for c in courses.values())}")
    if failed:
        print(f"MISSING subjects, run again for these: {' '.join(failed)}")


if __name__ == "__main__":
    main()

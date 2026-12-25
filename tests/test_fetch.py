"""Checks for the roster download. No internet needed: python3 -m unittest discover tests"""
import contextlib
import http.client
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_site
import counts
import fetch_roster
import start


def course(subject="INFO", number="2770", **group):
    section = {"ssrComponent": "LEC", "section": "001", "classNbr": 7120, "openStatus": "O", "location": "ITH",
               "addConsent": "N", "notes": [],
               "meetings": [{"pattern": "TR", "timeStart": "01:25PM", "timeEnd": "02:40PM",
                             "startDt": "01/25/2027", "endDt": "05/11/2027"}]}
    section.update(group.pop("section", {}))
    return {"subject": subject, "catalogNbr": number, "titleLong": "A class", "acadCareer": "UG",
            "crseAttrs": [{"crseAttrValue": "SBA-AG", "descr": "AG-Social & Behvl Analysis",
                           "descrformal": "AG-Social and Behavioral Analysis",
                           "attrDescr": "Distribution Requirements", "attrDescrShort": "DistReq"}],
            "enrollGroups": [{"unitsMinimum": 3.0, "unitsMaximum": 3.0, "sessionCode": "1",
                              "classSections": [section], **group}]}


class Convert(unittest.TestCase):
    def test_times(self):
        self.assertEqual(fetch_roster.minutes("01:25PM"), 805)
        self.assertEqual(fetch_roster.minutes("12:20PM"), 740)
        self.assertEqual(fetch_roster.minutes("12:00AM"), 0)
        self.assertIsNone(fetch_roster.minutes(""))

    def test_basics(self):
        saved = fetch_roster.convert(course())
        self.assertEqual(saved["id"], "INFO 2770")
        self.assertEqual(saved["cr"], [3.0, 3.0])
        self.assertEqual(saved["req"], [{"v": "SBA-AG", "d": "Social and Behavioral Analysis"}])
        self.assertEqual(saved["groups"][0]["secs"][0]["meets"], [
            {"d": "TR", "s": 805, "e": 880, "w": ["2027-01-25", "2027-05-11"]}])

    def test_other_codes_are_kept(self):
        saved = fetch_roster.convert(course(simpleCombinations=[{"subject": "CS", "catalogNbr": "2770"}]))
        self.assertEqual(saved["groups"][0]["same"], ["CS 2770"])

    def test_limits_are_kept_and_help_links_dropped(self):
        notes = [{"descrlong": "Enrollment limited to: Cornell Tech students."}, {"descrlong": "See the syllabus."}]
        saved = fetch_roster.convert(course(section={"notes": notes, "addConsent": "I", "location": "NYCTECH"}))
        section = saved["groups"][0]["secs"][0]
        self.assertEqual(section["note"], ["Enrollment limited to: Cornell Tech students."])
        self.assertEqual((section["con"], section["loc"]), ("I", "NYCTECH"))

    def test_credits_are_kept_per_section_group(self):
        varied = course()
        varied["enrollGroups"].append({**varied["enrollGroups"][0], "unitsMinimum": 4.0, "unitsMaximum": 4.0})
        saved = fetch_roster.convert(varied)
        self.assertEqual(saved["cr"], [3.0, 4.0])
        self.assertEqual([g["cr"] for g in saved["groups"]], [[3.0, 3.0], [4.0, 4.0]])
        self.assertNotIn("cr", fetch_roster.convert(course())["groups"][0])

    def test_only_part_semester_meetings_keep_dates(self):
        half = {"meetings": [{"pattern": "MW", "timeStart": "10:10AM", "timeEnd": "11:25AM",
                              "startDt": "01/25/2027", "endDt": "03/16/2027"}]}
        courses = [fetch_roster.convert(c) for c in (course(), course(number="1"), course(number="2", section=half))]
        fetch_roster.drop_usual_dates(courses)
        meets = [c["groups"][0]["secs"][0]["meets"][0] for c in courses]
        self.assertNotIn("w", meets[0])
        self.assertEqual(meets[2]["w"], ["2027-01-25", "2027-03-16"])


class Download(unittest.TestCase):
    """Runs the whole script against a pretend Cornell."""

    def run_script(self, answer, *options):
        self.requests, self.waits = 0, []

        def urlopen(request, timeout):
            self.requests += 1
            subject = request.full_url.rsplit("subject=", 1)[1]
            code = answer(subject)
            if code:
                raise urllib.error.HTTPError(request.full_url, code, "no", {}, None)
            return io.BytesIO(json.dumps({"data": {"classes": [course(subject)]}}).encode())

        self.out = Path(tempfile.mkdtemp()) / "roster.json"
        self.out.write_text("last good file")
        argv = ["fetch_roster.py", "--out", str(self.out), "--subjects", "A", "B", "C", "D", "E", *options]
        with mock.patch.object(sys, "argv", argv), mock.patch("urllib.request.urlopen", urlopen), \
                mock.patch("time.sleep", self.waits.append), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            fetch_roster.main()

    def test_saves_and_waits(self):
        self.run_script(lambda subject: None)
        self.assertEqual(len(json.loads(self.out.read_text())["courses"]), 5)
        self.assertEqual(self.waits, [3] * 5)

    def test_stops_at_once_when_refused(self):
        for code in (401, 403, 429):
            with self.assertRaises(SystemExit):
                self.run_script(lambda subject: code if subject == "B" else None)
            self.assertEqual(self.requests, 2)
            self.assertEqual(self.out.read_text(), "last good file")

    def test_stops_when_site_is_down(self):
        with self.assertRaises(SystemExit):
            self.run_script(lambda subject: 500)
        self.assertEqual(self.requests, 9)
        self.assertEqual(self.out.read_text(), "last good file")

    def test_dropped_connection_is_retried(self):
        drops = [ConnectionResetError("reset"), http.client.IncompleteRead(b"{")]

        def answer(subject):
            if drops:
                raise drops.pop()

        self.run_script(answer, "--strict")
        self.assertEqual(len(json.loads(self.out.read_text())["courses"]), 5)
        self.assertEqual(self.waits[:3], [3, 12, 21])

    def test_strict_keeps_last_good_file(self):
        with self.assertRaises(SystemExit):
            self.run_script(lambda subject: 500 if subject == "C" else None, "--strict")
        self.assertEqual(self.out.read_text(), "last good file")


class Start(unittest.TestCase):
    def test_fresh_for_12_hours(self):
        path, now = Path(tempfile.mkdtemp()) / "roster.json", datetime.now(timezone.utc)
        self.assertFalse(start.is_fresh(path))
        for hours, expected in ((11, True), (13, False)):
            path.write_text(json.dumps({"meta": {"fetched": (now - timedelta(hours=hours)).isoformat()}}))
            self.assertEqual(start.is_fresh(path, now), expected)
        path.write_text(json.dumps({"meta": {"fetched": now.isoformat(), "partial": True}}))
        self.assertFalse(start.is_fresh(path, now))  # a few subjects only


class CheckSite(unittest.TestCase):
    def roster(self, hours, classes=1500, open_status="O", **meta):
        fetched = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        section = {"open": open_status}
        return json.dumps({"meta": {"fetched": fetched, **meta}, "courses": [{"groups": [{"secs": [section]}]}] * classes})

    def test_finds_stale_or_broken_data(self):
        self.assertEqual(check_site.check_roster(self.roster(2)), [])
        for bad in (self.roster(26), self.roster(2, classes=30), self.roster(2, partial=True),
                    self.roster(2, open_status="C"), "<html>", "{}", "[]"):
            self.assertEqual(len(check_site.check_roster(bad)), 1, bad[:60])


class Counts(unittest.TestCase):
    def test_every_step_is_spelled_the_same_everywhere(self):
        root = Path(__file__).resolve().parent.parent
        worker = (root / "worker.js").read_text(encoding="utf-8")
        page = (root / "public" / "index.html").read_text(encoding="utf-8")
        for step in counts.STEPS:
            self.assertIn(f'"{step}"', worker)
            self.assertIn(f"'{step}'", page)

    def test_report(self):
        text = counts.report([{"step": "results: some fit", "visits": "6"}, {"step": "results: none fit", "visits": 2},
                              {"step": "added class", "visits": 2}])
        self.assertIn("25% of visits with results added a class", text)


if __name__ == "__main__":
    unittest.main()

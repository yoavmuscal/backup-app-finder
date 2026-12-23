"""Checks for the roster download. No internet needed: python3 -m unittest discover tests"""
import contextlib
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
import fetch_roster
import start


def course(subject="INFO", number="2770", **group):
    section = {"ssrComponent": "LEC", "section": "001", "classNbr": 7120, "openStatus": "O", "location": "ITH",
               "addConsent": "N", "notes": [],
               "meetings": [{"pattern": "TR", "timeStart": "01:25PM", "timeEnd": "02:40PM"}]}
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
        self.assertEqual(saved["groups"][0]["secs"][0]["meets"], [{"d": "TR", "s": 805, "e": 880}])

    def test_other_codes_are_kept(self):
        saved = fetch_roster.convert(course(simpleCombinations=[{"subject": "CS", "catalogNbr": "2770"}]))
        self.assertEqual(saved["groups"][0]["same"], ["CS 2770"])

    def test_limits_are_kept_and_help_links_dropped(self):
        notes = [{"descrlong": "Enrollment limited to: Cornell Tech students."}, {"descrlong": "See the syllabus."}]
        saved = fetch_roster.convert(course(section={"notes": notes, "addConsent": "I", "location": "NYCTECH"}))
        section = saved["groups"][0]["secs"][0]
        self.assertEqual(section["note"], ["Enrollment limited to: Cornell Tech students."])
        self.assertEqual((section["con"], section["loc"]), ("I", "NYCTECH"))

    def test_only_short_sessions_get_dates(self):
        short = course(sessionCode="7W1", sessionBeginDt="01/25/2027", sessionEndDt="03/24/2027")
        self.assertEqual(fetch_roster.convert(short)["groups"][0]["dates"], ["01/25/2027", "03/24/2027"])
        self.assertNotIn("dates", fetch_roster.convert(course())["groups"][0])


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


if __name__ == "__main__":
    unittest.main()

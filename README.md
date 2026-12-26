# Backup course finder

When a Cornell class is full, find an open one that fits your week and counts for the same requirement.

**[Try it at backupcoursefinder.com](https://backupcoursefinder.com)**

![A suggestion on a computer. CLASS 1699 is shown with its time, seats, requirement and credits. Beside it, a weekly schedule shows the class in white, in a gap between three blue classes.](docs/images/suggestion.png)

*Replacing INFO 1260. The suggested class is white, and the classes you're keeping are blue.*

| Role | Designer and product owner |
|---|---|
| **Dates** | December 2026 |
| **Built with** | Claude Code, working from my decisions |
| **Status** | Live, covering 4,630 classes for Spring 2027 |

## The problem

When a class fills up during add/drop, you need a replacement quickly. It has to have open seats, fit around the rest of your schedule, and often count for the same requirement. Cornell publishes all of this, but you have to check it one class at a time.

Seat alerts help if you want to wait for the class you lost. I wanted something for students who need another option now.

## What it does

The site asks three questions: which class is full, what the replacement needs to count for, and what's already on your schedule. Then it shows one open class at a time, placed in your week.

If nothing fits, it checks whether moving one of your other classes to a different section would make room.

<table>
<tr>
<td><img width="300" src="docs/images/phone-start.png" alt="The first screen on a phone. It says Your class is full, but there are other options, and asks which class is full. An example week shows a full class crossed out and an open one that fits."></td>
<td><img width="300" src="docs/images/phone-suggestion.png" alt="A suggestion on a phone. The class, its facts, the whole week and two buttons, Next match and Add to my week, fit on one screen."></td>
</tr>
</table>

*The phone version: the first question, and a suggestion with the whole week on one screen.*

## What I did

I treated the site as a product. I decided who it was for, what it asks, what it leaves out, and the rules it can't break, such as never sending a student's schedule anywhere. Claude Code wrote the code from those decisions. The work went in as small pull requests, and most of them list what was checked and what wasn't.

## How it changed

**Real data was messier than expected.** Cornell lists some classes under several codes, so the site could have suggested the same class you couldn't get into. Others meet for only half the semester, so two classes can share a time without clashing. The site now handles both.

**The order of suggestions mattered.** At first they were mostly alphabetical. Now classes with the fewest limits come first, followed by those closest in credits and level to the full one.

**Some students couldn't pick their own section.** Cornell often lists each lecture separately, and the site only offered the first group. That affected 277 undergraduate classes. Now every section is there, and when the site guesses yours, it says so and asks you to confirm.

**The first screen needed to explain itself.** It now plays a three-second example: a class fills up, two replacements clash with the week, and a third fits. It stops as soon as you type.

## Decisions and trade-offs

- **No accounts.** Your schedule is saved only in your browser. The trade-off is that it won't follow you to another device.
- **Seats are not live.** The site downloads Cornell's public class data on a schedule, slowly, to go easy on their servers. Each suggestion says when seats were checked and links to the live listing.
- **One suggestion at a time.** Students already have long lists. It's easier to judge one class when you see it in your own week. The full list is still there.
- **Counting steps, not people.** I can see how many visits reach each step, but not which classes, requirements or schedules anyone entered.
- **No seat alerts or multi-year planning.** Other tools do those, so I kept this one to a single question.

## Testing

560 simulated students clicked through the site while a separate program compared every answer with Cornell's data. That caught 48 classes whose credits depend on the section you choose. After the fix, everything matched.

I also had 2,100 random schedules compared with a search of every possible combination, and the site never left an overlap it could have avoided. Automated tests run on every change.

## What I would do next

Watch a few students use it during add/drop, and test it on real iPhones and Android phones. Then use the step counts to find where people give up, and fix that first.

## How it's built

A Python script downloads and checks the class data. The site is one page of plain HTML, CSS and JavaScript, and all the matching happens in your browser. It runs on Cloudflare Workers. If a download fails or looks incomplete, the last good version stays up.

To try it on your own computer with three subjects, you only need Python:

    python3 start.py --subjects INFO ORIE STSCI

## Limits

- Seat status is only as fresh as the last download and Cornell's own data. Students should check the live listing before enrolling.
- Only college requirement codes in the roster are covered, not major requirements.
- An open class can still be limited to certain majors or years. The page shows the limits Cornell lists, but Cornell doesn't publish how many seats are reserved.
- Classes taught away from Ithaca are hidden.
- Suggestions are ranked by what Cornell lists. An unusually worded limit can be missed.

---

*An unofficial student project. Not run or endorsed by Cornell University.*

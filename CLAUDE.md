# Handoff notes for whoever continues this project (person or Claude)

## What it is
A website that lists US transportation planning, modeling, data science and research jobs, read from employers' official hiring portals.
It was built for a candidate with BS, MS and PhD degrees in Civil Engineering (transportation planning, travel demand modeling, data science)
who speaks Portuguese. The interface stays in English.

## How it runs
- `web/index.html` is the whole site. It reads the JSON files in `data/`.
- `.github/workflows/search.yml` searches every Monday at 10:23 UTC, on request (a GitHub issue titled "Run a new search", opened by the
  Check for updates button), and when `.github/run-mode` changes: `full` reads everyone, `failed` only the ones not read yet.
  Eight machines read in parallel, then one combines the results, commits `data/` and publishes the site. About 35 minutes.
- `.github/workflows/page.yml` republishes the site in about a minute after a change to `web/` or `data/`.
- The page works out the GitHub owner and repository from its own address, so it keeps working after a transfer.

## Where to change things
| To change | Edit |
|---|---|
| Employers | `data/employers.json` (`track`: `aviation`, `finance_pt`, `finance`, `freight` or `general` selects special rules) |
| Where to look first for an employer's jobs | `data/hints.json`; working portals are remembered in `data/portals.json` |
| Which titles count, categories, match score | `pipeline/classify.py` |
| How a hiring system is read | `pipeline/adapters.py`, `pipeline/adapters_extra.py` |
| Location, visa, degree and experience read from text | `pipeline/records.py` |
| The run itself | `pipeline/run.py` |

Run `python -m pytest` before pushing. Pull first: the weekly search also commits to `main`.

## Rules to keep
- Never invent a job, salary, benefit, visa term or link. Say "Not disclosed" when the posting is silent.
- An employer that could not be read is shown as failed, never as having no jobs.
- Do not work around blocks: robots.txt, 403, 429 and human checks are respected, also when reading from a home computer.
- A job board must belong to the employer (`owns` in `adapters_extra.py`). Sites often link to a contractor's or partner's board.
- `"worldwide": true` on an employer means a job counts only when the posting names a US place.
- Favorites live only in each visitor's browser (localStorage `transportation-careers-favorites`). Do not rename that key.
- Estimated salaries are in italics and stay out of averages, filters and sorting.
- Leave out internships, entry-level, structural, geotechnical, roadway design and maintenance jobs.
- Jobs without `classified_by` were read by hand: keep their text and scores.

## State on December 30, 2026
616 employers: 452 read, 164 not. 424 open jobs. Each employer's reason is in `data/employers.json` (`search_note`, `last_error`).
Why the 164 were not read: about 75 refuse visits from GitHub's servers (403, 429); about 43 have a careers page that was not found or not
recognised; 12 only link to another organization's job board; 9 use iCIMS, which was down that day; 7 forbid it in robots.txt; the rest are slow or offline.

## Good next steps
1. Run `read-from-home.bat` or `read-from-home.command` on a home computer (steps in README). It has not been tried on a real one yet.
2. For an employer that is not read: open its careers page, follow the link to the job list and put that address in `data/hints.json`.
   The list is often on another official address that answers normally (WSP, MAG, H-GAC, NOACA and MTC were solved this way).
   To try addresses from GitHub, write them in `.github/probe.txt`; the answer appears in the branch `probe`.
3. The Create step of Check for updates has not been tried by a person yet. Test it.
4. Automatic classification makes mistakes. Review top matches against the original posting and adjust `classify.py`.
5. Later, with hundreds of jobs, consider having a model read each posting for fit. That would cost money; everything today is free.

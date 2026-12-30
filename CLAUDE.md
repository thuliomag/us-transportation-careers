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
| Employers | `data/employers.json` (`track`: `aviation`, `finance_pt` or `finance` selects special rules) |
| Where to look first for an employer's jobs | `data/hints.json`; working portals are remembered in `data/portals.json` |
| Which titles count, categories, match score | `pipeline/classify.py` |
| How a hiring system is read | `pipeline/adapters.py`, `pipeline/adapters_extra.py` |
| Location, visa, degree and experience read from text | `pipeline/records.py` |
| The run itself | `pipeline/run.py` |

Run `python -m pytest` before pushing. Pull first: the weekly search also commits to `main`.

## Rules to keep
- Never invent a job, salary, benefit, visa term or link. Say "Not disclosed" when the posting is silent.
- An employer that could not be read is shown as failed, never as having no jobs.
- Do not work around blocks: robots.txt, 403, 429 and human checks are respected.
- Estimated salaries are in italics and stay out of averages, filters and sorting.
- Leave out internships, entry-level, structural, geotechnical, roadway design and maintenance jobs.
- Jobs without `classified_by` were read by hand: keep their text and scores.

## State on December 30, 2026
484 employers: 347 read, 137 not. 346 open jobs. Each employer's reason is in `data/employers.json` (`search_note`, `last_error`).

## Good next steps
1. The Create step of Check for updates has not been tried by a person yet. Test it.
2. Employers whose list was not readable (about 19) and careers pages not found: add the right address to `data/hints.json`.
3. Workday (429) and GovernmentJobs limit how many requests they answer. Runs start with the employers checked longest ago to share the limit.
4. Automatic classification makes mistakes. Review top matches against the original posting and adjust `classify.py`.
5. Later, with hundreds of jobs, consider having a model read each posting for fit. That would cost money; everything today is free.

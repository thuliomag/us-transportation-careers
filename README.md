# US transportation careers

Finds US transportation planning, modeling and research jobs on employers' official hiring portals, once a week, and shows them on a map.

Website: 
https://thuliomag.github.io/us-transportation-careers/#overview
`https://<owner>.github.io/us-transportation-careers/` (the owner is the GitHub account that holds this repository). To continue the project, start with `CLAUDE.md`.

## When it searches

- Every Monday at 7:23 (Brasilia), by itself, on GitHub (`.github/workflows/search.yml`).
- When someone presses **Check for updates** on the website and starts a new search. That opens a GitHub issue titled "Run a new search",
  which starts the run and closes itself. Any free GitHub account can do it. A request within 3 hours of a full search is skipped.
- From the Actions tab: Search every employer > Run workflow.

`data/run_log.txt` lists what happened with each employer in the last run.

## How it searches

For each employer the collector uses the portal remembered in `data/portals.json`. If there is none, it goes from the official website to
the careers page and recognizes the hiring system: Workday, NEOGOV, Greenhouse, Lever, Ashby, SmartRecruiters, iCIMS, Jobvite,
BambooHR, ClearCompany, Breezy, Recruitee, Cornerstone, Taleo, Clinch, Paycor, ADP, Dayforce, DirectEmployers, Oracle, SuccessFactors, UKG, Paylocity, Workable, JazzHR, PeopleAdmin, Phenom, Avature, Eightfold or USAJOBS.
`data/hints.json` holds addresses worth trying first. A plain careers page is read directly. A national GovernmentJobs search follows.

## What a run may and may not change

- `data/*.json` is the source of truth. The employer list, types, populations and curated job text, pay and scores are kept.
  MPOs that were removed from the directory are not added back. Cities and counties found hiring are added.
- A new job gets `first_seen_at`, which drives the New today alert.
- A job is closed when a fully read board no longer lists it, or its own page says it is gone. Otherwise it keeps its last check date.
- A failed portal is recorded as a failure, never as zero vacancies. An earlier good result stays, with its own date.
- Sites that refuse robots (robots.txt, blocks, human checks) are left alone.

## On your own computer

Install Python 3.12, download this folder and open `start-windows.bat` or `start-mac.command`. The dashboard opens at http://localhost:8000.

    python -m pipeline.run              # full search in the terminal
    python -m pipeline.run --only rsg   # one employer
    python -m pipeline.run --failed     # only employers not read yet

### Reading the employers that refuse GitHub

Many websites refuse visits from cloud servers such as GitHub's, although they open normally at home. To read them from your own computer:

1. Install [GitHub Desktop](https://desktop.github.com) and [Python](https://www.python.org/downloads/), clone this repository, and press **Fetch origin / Pull origin**.
2. Open `read-from-home.bat` (Windows) or `read-from-home.command` (Mac) and wait for "Done".
3. In GitHub Desktop, press **Commit to main** and **Push origin**. The website updates in about a minute.

Jobs found this way stay on the website when a later weekly search cannot reach the employer; each keeps the date it was last seen.
Once a month is enough. If a site also refuses at home, or its robots.txt says no, it is left alone.

`docker compose up` uses PostgreSQL and runs daily by itself (set `POSTGRES_PASSWORD` in `.env`). `schema.sql` is the database schema.
Tests: `python -m pytest`.

## Coverage

`data/employers.json` lists every employer with its last result. Some employers are never read automatically because their site refuses
automated visits (HTTP 403, 429, a human check or robots.txt). They are marked "Search unsuccessful" and never counted as having no jobs;
the Coverage page links to them so they can be checked by hand.

Aviation employers are searched for traveler behavior, survey, data science, demand, network and airport planning roles. Brazilian banks and
fintechs are searched for data, economics and research roles in the United States only.

## Limits

Relevance, category, seniority and match score of new jobs come from rules on the title and text (`pipeline/classify.py`), so some
are wrong. Salaries in italics are estimates and never enter the averages. Always check the original posting.

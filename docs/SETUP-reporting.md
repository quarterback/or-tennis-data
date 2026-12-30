# Matchbook setup

Everything on oregontennis.org so far has been static files plus a couple of
small Netlify functions storing blobs. The reporting system is the first part
that needs a real database and a few secrets. This is the whole list, in order.

Nothing here breaks the existing site. Until it is done, the reporting pages
say they cannot reach the backend and every other page carries on exactly as
now.

**Check your progress at any point by opening `/api/setup` on the deployed
site.** It reports what is configured and what is missing, and never prints a
secret. Do the four steps below and it turns green.

---

## 1. A database (~5 minutes, free)

The reporting system needs Postgres. Two ways, both fine:

**Easiest — Netlify's own:** In the Netlify dashboard for the site, go to
**Extensions → Netlify DB** (it provisions Neon behind the scenes) and enable
it. It sets `NETLIFY_DATABASE_URL` for you and there is nothing to copy. The
code accepts that variable name as well as `DATABASE_URL`, so it just works.

**Or directly:** sign up at [neon.tech](https://neon.tech), create a project,
and copy the **pooled** connection string it shows you. It looks like:

```
postgresql://user:password@ep-something-pooler.us-west-2.aws.neon.tech/neondb?sslmode=require
```

Then in Netlify → **Site configuration → Environment variables**, add:

| Name | Value |
|---|---|
| `DATABASE_URL` | the connection string you copied |

The free tier is far more than this needs — a whole season of Oregon tennis is
a few megabytes.

## 2. Two secrets (~2 minutes)

Still in Netlify → **Site configuration → Environment variables**:

| Name | Value | What it does |
|---|---|---|
| `SESSION_SECRET` | any long random string | Signs the sign-in cookie. Generate one with `openssl rand -hex 32`, or mash the keyboard for 40 characters. Changing it later just signs everyone out. |
| `ADMIN_EMAILS` | your email address | Whoever signs in with a listed address becomes an administrator. Comma-separated for more than one. |

That is the required set. Redeploy (or trigger any deploy) so the functions
pick them up.

## 3. Create the tables and load the teams (~2 minutes, one command)

Matchbook assigns school IDs in `leagues_2027.csv`. Each ID stays with its school.
The seed creates 256 varsity team entries for 2027 and leaves entry closed by default.
Coaches, roster entries and results come from Matchbook inputs. Administrators
grant team access through `POST /api/admin/claims`.

```sh
python scripts/seed_reporting_db.py --year 2027 --dry-run
python scripts/seed_reporting_db.py --year 2027
```

The write requires `DATABASE_URL` and psycopg. Add `--pilot` once per selected
league code to open entry. Reruns preserve existing access. The admin team
entry endpoint can close it. Regenerate the demo directory after catalog edits
with `python scripts/build_leagues_2027.py`.

## Optional: emailing the sign-in links

Without this, sign-in links are written to the Netlify function log instead of
being emailed. That is enough for you to test with — open the function log,
copy the link, paste it in the browser — but no good for real coaches.

Sign up at [resend.com](https://resend.com) (free tier is 3,000 emails a
month, and this needs a few hundred a season), verify the sending domain, and
set:

| Name | Value |
|---|---|
| `RESEND_API_KEY` | the key from Resend |
| `AUTH_FROM_EMAIL` | e.g. `Oregon HS Tennis <no-reply@oregontennis.org>` |

## Publishing the 2027 season

Set the GitHub Actions secret `DATABASE_URL_RO` to a read-only database connection.
The scheduled refresh fetches both TennisReporting divisions and exports Matchbook results
confirmed by two different coaches. If the database is unavailable, the last successful export stays
in place. Drafts and voids never enter the export.

Oregon Tennis uses `oregon_school_links_2027.csv` only when publishing. Each row
maps a Matchbook ID to an existing public school for that gender. Schools without
a link publish under their Matchbook ID. Pilot selection has no role in this step.

Put supplemental CSVs in `batches/2027/` using [the header](../batches/template.csv).
Use a unique integer match ID from 1 to 999999, an ISO date, Boys or Girls,
varsity or jv, both Matchbook school IDs, and each side's flight wins.
Conference accepts yes, no or blank for the league default. Optional singles
and doubles columns give the home team's results by position, such as `WW-L`.
A dash skips a position. Leave both blank for totals only. For a tied score,
supply home or away if a tiebreak decided the match. Otherwise leave it blank.
The importer checks all rows before writing anything.

`python merge_entered_data.py --year 2027 --dry-run` checks the merge.
On an overlap for the same day, gender, level and school pair, a confirmed
Matchbook card wins, then TennisReporting. Batch results fill remaining gaps.
The feed has a one-day date tolerance for UTC rollover where an exact date is
missing. JV stays separate. `python generate_site.py` builds varsity ratings,
standings, seeding packets, the scoreboard and committee data from that season.

## If something looks wrong

- **`/api/setup`** — the fastest answer; it names the specific thing missing.
- **A page says the backend is unavailable** — a variable is missing, or the
  deploy predates adding it. Redeploy.
- **"the tables do not exist yet"** — step 2 has not run against the database
  the site is actually pointed at.
- **Sign-in link never arrives** — expected until `RESEND_API_KEY` is set; the
  link is in the function log.

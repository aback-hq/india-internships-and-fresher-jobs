"""Rebuilds the job lists in this repository from Aback Jobs' public API. No key, no dependencies."""
import datetime, html, json, pathlib, re, sys, time, urllib.parse, urllib.request

SITE = "https://abackjobs.com"
API = f"{SITE}/api/v1/jobs"
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
MAX_ROWS = 300
LISTS = [
    ("INTERNSHIPS.md", "Internships in India", {"country": "IN", "employment_type": "internship", "sort": "newest"}, None),
    ("FRESHER_JOBS.md", "Fresher and graduate jobs in India", {"country": "IN", "early_career": "true", "sort": "newest"}, lambda j: (j.get("employment_type") or "").lower() != "internship"),
    ("REMOTE.md", "Remote fresher jobs and internships", {"remote": "true", "early_career": "true", "country": "IN", "sort": "newest"}, None),
]


def fetch(params, page):
    url = f"{API}?{urllib.parse.urlencode({**params, 'page': page})}"
    for attempt in range(4):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "india-internships-and-fresher-jobs (GitHub list)"})
            return json.load(urllib.request.urlopen(request, timeout=60))
        except Exception as error:
            if attempt == 3:
                raise
            print(f"retrying after {error!r}", file=sys.stderr)
            time.sleep(10 * (attempt + 1))


def jobs(params, keep):
    out, seen, page, pages = [], set(), 1, 1
    while page <= pages and len(out) < MAX_ROWS:
        data = fetch(params, page)
        pages = min(int(data.get("pages") or 1), 50)
        for job in data["jobs"]:
            # One line per role: employers often post the same one several times with small spelling changes.
            role = (re.sub(r"\W+", "", job["title"]).lower(), job["company"], job["location"])
            if not str(job.get("url", "")).startswith(f"{SITE}/jobs/"):
                continue
            if role not in seen and (keep is None or keep(job)):
                seen.add(role)
                out.append(job)
        page += 1
        time.sleep(1)
    return out[:MAX_ROWS]


def cell(text):
    """Job text comes from employers' ads: shown as plain text, never as Markdown or HTML."""
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:110]
    return re.sub(r"([\\`*_\[\]|~#<>])", r"\\\1", html.unescape(text)).replace("@", "@\u200b")


def table(rows):
    lines = ["| Posted | Role | Company | Place | Pay |", "|---|---|---|---|---|"]
    for j in rows:
        day = datetime.datetime.fromisoformat(j["posted_at"].replace("Z", "+00:00")).astimezone(IST).strftime("%d %b") if j.get("posted_at") else ""
        lines.append(f"| {day} | [{cell(j['title'])}]({j['url']}) | {cell(j['company'])} | {cell(j['location'])} | {cell(j['pay'])} |")
    return "\n".join(lines)


def main():
    today = datetime.datetime.now(IST).strftime("%d %B %Y").lstrip("0")
    built = [(name, title, jobs(params, keep)) for name, title, params, keep in LISTS]
    empty = [title for _, title, rows in built if not rows]
    if empty:
        sys.exit(f"nothing to list for {', '.join(empty)}: keeping the old lists")
    for name, title, rows in built:
        pathlib.Path(name).write_text(f"# {title}\n\nUpdated {today}. {len(rows)} newest open roles, newest first. Each link opens the job with its full description; applying happens on the employer's own site.\n\n{table(rows)}\n\n[Back to all lists](README.md)\n", encoding="utf-8")
    rows = built[0][2][:25]
    index = "\n".join(f"- [{title}]({name}): {len(r)} roles" for name, title, r in built)
    pathlib.Path("README.md").write_text(f"""# Internships and fresher jobs in India, updated every day

Open internships, fresher jobs and graduate roles in India, read from employers' own hiring pages. Updated {today}.

{index}

## Newest internships

{table(rows)}

[See all internships](INTERNSHIPS.md)

## How this list works

- A small script ([update.py](update.py)) rebuilds it every morning from the free public API of [Aback Jobs](https://abackjobs.com/jobs/internships), a job search site. This list is made by Aback Jobs' maker.
- Roles come off the list when the employer closes them. One may close between two updates, so the employer's page has the last word.
- Pay is shown only when the employer states it.
- No employer should ask you to pay for a job, an interview or training. If one does, [report it](https://abackjobs.com/jobs/trust).

Something wrong or missing? Open an issue.
""", encoding="utf-8")
    print({name: len(r) for name, _, r in built})


main()

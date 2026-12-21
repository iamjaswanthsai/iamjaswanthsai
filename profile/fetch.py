#!/usr/bin/env python3
"""Fetch real GitHub data for the profile cards.

Uses GITHUB_TOKEN if present (enables the GraphQL contributions calendar).
Retries each request once. On total failure keeps any previous
profile/data/github.json; if none exists, writes clearly-labelled sample data
so render.py still works locally.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "profile" / "config.json").read_text())
OUT = ROOT / "profile" / "data" / "github.json"
USER = CONFIG["username"]
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()


def request(url, payload=None):
    """One HTTP request, retried once. Returns parsed JSON or raises."""
    last = None
    for attempt in range(2):
        try:
            data = json.dumps(payload).encode() if payload is not None else None
            req = urllib.request.Request(url, data=data)
            req.add_header("Accept", "application/vnd.github+json")
            req.add_header("User-Agent", f"{USER}-profile-cards")
            if TOKEN:
                req.add_header("Authorization", f"Bearer {TOKEN}")
            if data:
                req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode())
        except Exception as exc:  # noqa: BLE001 - retry anything once
            last = exc
            if attempt == 0:
                time.sleep(2)
    raise last


def search_count(kind):
    q = f"author:{USER}" if kind == "commits" else f"author:{USER} type:{kind}"
    url = f"https://api.github.com/search/{'commits' if kind=='commits' else 'issues'}?q={urllib.parse.quote(q)}&per_page=1"
    return request(url).get("total_count", 0)


def contributions_calendar():
    """GraphQL contributions calendar (needs a token). Returns list of
    {date, count, level} for the last ~53 weeks, or None."""
    if not TOKEN:
        return None
    query = """
    query($login:String!){ user(login:$login){ contributionsCollection{
      contributionCalendar{ totalContributions weeks{ contributionDays{
        date contributionCount contributionLevel } } } } } }"""
    data = request("https://api.github.com/graphql",
                   {"query": query, "variables": {"login": USER}})
    cal = (data.get("data", {}).get("user", {})
           .get("contributionsCollection", {}).get("contributionCalendar"))
    if not cal:
        return None
    levels = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2,
              "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
    days = []
    for week in cal["weeks"]:
        for d in week["contributionDays"]:
            days.append({"date": d["date"], "count": d["contributionCount"],
                         "level": levels.get(d["contributionLevel"], 0)})
    return {"total": cal["totalContributions"], "days": days}


def sample_calendar():
    """Deterministic sample year, only used when no real data is available."""
    import hashlib
    days, today = [], date.today()
    start = today - timedelta(days=370)
    start -= timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    for i in range(371):
        d = start + timedelta(days=i)
        h = int(hashlib.md5(f"{USER}-{d}".encode()).hexdigest(), 16)
        level = 0 if h % 10 < 6 else 1 + (h // 10) % 4
        days.append({"date": d.isoformat(), "count": level * 2, "level": level})
    return {"total": sum(d["count"] for d in days), "days": days}


def fetch():
    user = request(f"https://api.github.com/users/{USER}")
    repos = request(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner")
    own = [r for r in repos if not r.get("fork")]
    languages = {}
    for repo in own:
        try:
            for lang, nbytes in request(repo["languages_url"]).items():
                languages[lang] = languages.get(lang, 0) + nbytes
        except Exception:
            pass
    calendar = None
    try:
        calendar = contributions_calendar()
    except Exception as exc:
        print(f"contributions calendar unavailable: {exc}", file=sys.stderr)
    stats = {
        "commits": None, "prs": None, "issues": None,
        "stars": sum(r.get("stargazers_count", 0) for r in own),
        "followers": user.get("followers", 0),
        "following": user.get("following", 0),
        "repos": user.get("public_repos", len(own)),
    }
    for key, kind in (("commits", "commits"), ("prs", "pr"), ("issues", "issue")):
        try:
            stats[key] = search_count(kind)
        except Exception as exc:
            print(f"{key} count unavailable: {exc}", file=sys.stderr)
    return {
        "username": USER,
        "source": "github-api" + ("+graphql" if calendar else ""),
        "fetched_at": date.today().isoformat(),
        "stats": stats,
        "languages": languages,
        "calendar": calendar or sample_calendar(),
        "calendar_is_sample": calendar is None,
    }


def main():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        data = fetch()
    except Exception as exc:
        if OUT.exists():
            print(f"fetch failed ({exc}); keeping previous {OUT}", file=sys.stderr)
            return 0
        print(f"fetch failed ({exc}); writing SAMPLE data", file=sys.stderr)
        data = {
            "username": USER, "source": "sample", "fetched_at": date.today().isoformat(),
            "stats": {"commits": 0, "prs": 0, "issues": 0, "stars": 0,
                      "followers": 0, "following": 0, "repos": 0},
            "languages": {"Python": 60, "Java": 20, "JavaScript": 20},
            "calendar": sample_calendar(), "calendar_is_sample": True,
        }
    OUT.write_text(json.dumps(data, indent=2))
    print(f"wrote {OUT} source={data['source']} stats={data['stats']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

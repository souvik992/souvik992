"""Builds dark_mode.svg and light_mode.svg: ASCII portrait + a neofetch-style info card with live GitHub stats.

Run by .github/workflows/build.yml every day. With GH_TOKEN (a token that can read your private repos) the stats count
every repository you own; without one they count public repositories only. Python standard library only.
"""
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request
from html import escape

USER = "souvik992"
CAREER_START = dt.date(2025, 8, 1)  # "Uptime": time as an SDET (Twinleaves, Aug 2025)
WIDTH = 64                          # characters in each info line

INFO = [
    ("title", "souvik@gayen"),
    ("kv", "OS", "Windows 11, Android, iOS"),
    ("kv", "Uptime", "{uptime}"),
    ("kv", "Host", "Twinleaves eCommerce India"),
    ("kv", "Kernel", "SDET I | QA Automation Engineer"),
    ("kv", "IDE", "VSCode, IntelliJ IDEA, Claude Code"),
    ("kv", "Location", "Bengaluru, India"),
    ("blank",),
    ("kv", "Languages.Programming", "TypeScript, JavaScript, Java, Python"),
    ("kv", "Languages.Computer", "HTML, CSS, JSON, YAML, SQL"),
    ("kv", "Languages.Real", "English, Hindi, Bengali"),
    ("blank",),
    ("kv", "Testing.Web", "Playwright, Selenium WebDriver, POM"),
    ("kv", "Testing.Mobile", "Maestro, Appium (Android/iOS)"),
    ("kv", "Testing.API", "RestAssured, Postman, TestNG, Zod"),
    ("kv", "Testing.Performance", "k6 load and stress"),
    ("kv", "Testing.GenAI", "LLM evals, RAG, prompt injection"),
    ("kv", "Tools.CI_CD", "GitHub Actions, Jenkins, Allure"),
    ("blank",),
    ("section", "Contact"),
    ("kv", "Email.Personal", "souvikgayen997@gmail.com"),
    ("kv", "LinkedIn", "souvikgayen"),
    ("kv", "Portfolio", "crio.do/learn/portfolio/souvikgayen997"),
    ("blank",),
    ("section", "GitHub Stats"),
    ("stats1",),
    ("stats2",),
    ("loc",),
]

THEMES = {
    "dark": dict(bg="#161b22", text="#c9d1d9", key="#ffa657", value="#a5d6ff", dots="#616e7f", add="#3fb950", rm="#f85149", art="#c9d1d9"),
    "light": dict(bg="#f6f8fa", text="#24292f", key="#953800", value="#0a3069", dots="#c2cfde", add="#1a7f37", rm="#cf222e", art="#24292f"),
}


# ---------------------------------------------------------------- GitHub stats
TOKEN = os.environ.get("GH_TOKEN", "").strip()


def api(url, body=None, tries=6):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme", "X-GitHub-Api-Version": "2022-11-28"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    data = json.dumps(body).encode() if body is not None else None
    for i in range(tries):
        req = urllib.request.Request(url, data=data, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.status == 202:  # GitHub is still computing repository statistics
                    time.sleep(3 + 3 * i)
                    continue
                return json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            if e.code in (502, 503) and i < tries - 1:
                time.sleep(3)
                continue
            raise
    return None


def graphql(query, **variables):
    out = api("https://api.github.com/graphql", {"query": query, "variables": variables})
    if out.get("errors"):
        raise RuntimeError(out["errors"])
    return out["data"]


def stats():
    if not TOKEN:  # public data only
        user = api(f"https://api.github.com/users/{USER}")
        repos = api(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner") or []
        return dict(repos=user["public_repos"], contributed=0, stars=sum(r["stargazers_count"] for r in repos),
                    followers=user["followers"], commits=None, add=None, rm=None)

    q = """query($login: String!, $cursor: String) { user(login: $login) {
      createdAt followers { totalCount }
      repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, REPOSITORY]) { totalCount }
      repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false) {
        totalCount pageInfo { hasNextPage endCursor } nodes { nameWithOwner stargazerCount } } } }"""
    repos, cursor = [], None
    while True:
        u = graphql(q, login=USER, cursor=cursor)["user"]
        repos += u["repositories"]["nodes"]
        if not u["repositories"]["pageInfo"]["hasNextPage"]:
            break
        cursor = u["repositories"]["pageInfo"]["endCursor"]

    # commits: contributionsCollection covers at most one year per query
    commits = 0
    start = dt.datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    cq = """query($login: String!, $from: DateTime!, $to: DateTime!) { user(login: $login) {
      contributionsCollection(from: $from, to: $to) { totalCommitContributions restrictedContributionsCount } } }"""
    while start < now:
        end = min(start + dt.timedelta(days=365), now)
        c = graphql(cq, login=USER, **{"from": start.isoformat(), "to": end.isoformat()})["user"]["contributionsCollection"]
        commits += c["totalCommitContributions"]
        start = end

    # lines of code: your additions and deletions in each repository you own
    add = rm = 0
    for r in repos:
        try:
            contributors = api(f"https://api.github.com/repos/{r['nameWithOwner']}/stats/contributors") or []
        except urllib.error.HTTPError:
            continue
        for c in contributors if isinstance(contributors, list) else []:
            if (c.get("author") or {}).get("login", "").lower() == USER.lower():
                add += sum(w["a"] for w in c["weeks"])
                rm += sum(w["d"] for w in c["weeks"])

    return dict(repos=u["repositories"]["totalCount"], contributed=u["repositoriesContributedTo"]["totalCount"],
                stars=sum(r["stargazerCount"] for r in repos), followers=u["followers"]["totalCount"],
                commits=commits, add=add, rm=rm)


def uptime(start, today):
    y, m, d = today.year - start.year, today.month - start.month, today.day - start.day
    if d < 0:
        m -= 1
        prev = today.replace(day=1) - dt.timedelta(days=1)
        d += prev.day
    if m < 0:
        y -= 1
        m += 12
    part = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
    return ", ".join([part(y, "year")] * (y > 0) + [part(m, "month"), part(d, "day")])


# ---------------------------------------------------------------- SVG
def span(cls, s):
    return f'<tspan class="{cls}">{escape(s)}</tspan>' if s else ""


def kv(key, value, width):
    """'. Key: ..... value' padded with dots to width characters."""
    dots = width - len(key) - len(value) - 6
    return [("text", ". "), ("key", key), ("text", ":"), ("dots", " " + "." * max(dots, 1) + " "), ("value", value)]


def info_lines(s):
    n = lambda v: "n/a" if v is None else f"{v:,}"
    out = []
    for item in INFO:
        kind = item[0]
        if kind == "title":
            out.append([("value", item[1]), ("text", " " + "-" * (WIDTH - len(item[1]) - 1))])
        elif kind == "section":
            out.append([("text", "- "), ("value", item[1]), ("text", " " + "-" * (WIDTH - len(item[1]) - 3))])
        elif kind == "blank":
            out.append([("text", ". ")])
        elif kind == "kv":
            out.append(kv(item[1], item[2].format(uptime=uptime(CAREER_START, dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date())), WIDTH))
        elif kind == "stats1":
            left = kv("Repos", f"{n(s['repos'])} {{Contributed: {n(s['contributed'])}}}", 36)
            out.append(left + [("text", " | ")] + kv("Stars", n(s["stars"]), WIDTH - 39)[1:])
        elif kind == "stats2":
            left = kv("Commits", n(s["commits"]), 36)
            out.append(left + [("text", " | ")] + kv("Followers", n(s["followers"]), WIDTH - 39)[1:])
        elif kind == "loc":
            if s["add"] is None:
                out.append(kv("Lines of Code on GitHub", "n/a", WIDTH))
            else:
                total = s["add"] - s["rm"]
                tail = f" ( {s['add']:,}++, {s['rm']:,}-- )"
                line = kv("Lines of Code on GitHub", f"{total:,}", WIDTH - len(tail))
                out.append(line + [("text", " ( "), ("add", f"{s['add']:,}++"), ("text", ", "), ("rm", f"{s['rm']:,}--"), ("text", " )")])
    return out


def svg(theme, art, lines):
    t = THEMES[theme]
    lh, fs, cw = 20, 16, 9.6
    art_w = max(len(a) for a in art)
    x_info = 15 + int((art_w + 3) * cw)
    rows = max(len(art), len(lines))
    width = x_info + int(WIDTH * cw) + 20
    height = 30 + rows * lh
    parts = [f'<?xml version="1.0" encoding="UTF-8"?>',
             f'<svg xmlns="http://www.w3.org/2000/svg" font-family="ConsolasFallback,Consolas,\'Courier New\',monospace" '
             f'width="{width}px" height="{height}px" font-size="{fs}px">',
             "<style>",
             f".text {{fill: {t['text']};}} .key {{fill: {t['key']};}} .value {{fill: {t['value']};}} "
             f".dots {{fill: {t['dots']};}} .add {{fill: {t['add']};}} .rm {{fill: {t['rm']};}} .art {{fill: {t['art']};}}",
             "text, tspan {white-space: pre;}",
             "</style>",
             f'<rect width="{width}px" height="{height}px" fill="{t["bg"]}" rx="15"/>',
             f'<text x="15" y="30" class="art">']
    for i, a in enumerate(art):
        parts.append(f'<tspan x="15" y="{30 + i * lh}">{escape(a)}</tspan>')
    parts.append("</text>")
    parts.append(f'<text x="{x_info}" y="30" class="text">')
    for i, segs in enumerate(lines):
        parts.append(f'<tspan x="{x_info}" y="{30 + i * lh}">' + "".join(span(c, s) for c, s in segs) + "</tspan>")
    parts.append("</text>")
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    art = open(os.path.join(here, "ascii.txt"), encoding="utf-8").read().rstrip("\n").split("\n")
    s = stats()
    print("stats:", s)
    lines = info_lines(s)
    for theme in THEMES:
        with open(os.path.join(here, f"{theme}_mode.svg"), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg(theme, art, lines))


if __name__ == "__main__":
    main()

"""Generate live, themed GitHub stat SVGs (languages + contribution telemetry)."""
import collections
import datetime as dt
import json
import os
import sys
import urllib.request

USER = os.environ.get("USERNAME") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "rahuljangrabca"
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
OUT = sys.argv[1] if len(sys.argv) > 1 else "output"
MONO = "'JetBrains Mono','Fira Code',Consolas,'Courier New',monospace"
SANS = "'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif"
EXCLUDE = set()

QUERY = """
query($login: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      nodes { languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions totalIssueContributions totalRepositoryContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
  }
}"""


def gql():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        raise SystemExit(data["errors"])
    return data["data"]["user"]


def anim(attr, start, end, begin, dur):
    total = begin + dur
    return (f'<animate attributeName="{attr}" values="{start};{start};{end}" '
            f'keyTimes="0;{begin / total:.3f};1" dur="{total:.2f}s" fill="freeze"/>')


def frame(w, h, title, right, accent, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{title}">
<defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#22d3ee"/><stop offset="1" stop-color="#a855f7"/></linearGradient>
<pattern id="dots" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="1" cy="1" r="1" fill="#1e293b"/></pattern></defs>
<rect width="{w}" height="{h}" rx="18" fill="#020617"/><rect width="{w}" height="{h}" rx="18" fill="url(#dots)"/>
<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="18" fill="none" stroke="{accent}" stroke-opacity="0.35"/>
<circle cx="30" cy="36" r="5" fill="#22c55e"><animate attributeName="opacity" values="1;0.3;1" dur="1.4s" repeatCount="indefinite"/></circle>
<text x="44" y="41" font-family="{MONO}" font-size="15" font-weight="700" letter-spacing="3" fill="#e2e8f0">{title}</text>
<text x="{w - 24}" y="41" text-anchor="end" font-family="{MONO}" font-size="11" fill="#64748b">{right}</text>
{body}</svg>'''


def languages_svg(user):
    sizes, colors = collections.Counter(), {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            if name in EXCLUDE:
                continue
            sizes[name] += e["size"]
            colors[name] = e["node"]["color"] or "#94a3b8"
    total = sum(sizes.values()) or 1
    top = sizes.most_common(6)
    w, h = 1000, 120 + 44 * len(top)
    body, x = "", 24.0
    for i, (name, size) in enumerate(top):
        seg = (w - 48) * size / total
        body += f'<rect x="{x:.1f}" y="62" width="{seg:.1f}" height="14" fill="{colors[name]}">{anim("width", 0, round(seg, 1), 0.2 + i * 0.15, 0.6)}</rect>'
        x += seg
    body += f'<rect x="24" y="62" width="{w - 48}" height="14" rx="7" fill="none" stroke="#020617" stroke-width="3"/>'
    for i, (name, size) in enumerate(top):
        pct = 100 * size / total
        y = 112 + i * 44
        bw = 640 * size / top[0][1]
        body += f'''<circle cx="34" cy="{y - 4}" r="6" fill="{colors[name]}"/>
<text x="50" y="{y}" font-family="{SANS}" font-size="15" font-weight="700" fill="#f1f5f9">{name}</text>
<rect x="230" y="{y - 11}" width="640" height="10" rx="5" fill="#1e293b"/>
<rect x="230" y="{y - 11}" width="{bw:.1f}" height="10" rx="5" fill="{colors[name]}">{anim("width", 0, round(bw, 1), 0.4 + i * 0.15, 0.9)}</rect>
<text x="{w - 24}" y="{y}" text-anchor="end" font-family="{MONO}" font-size="14" font-weight="700" fill="{colors[name]}">{pct:.1f}%</text>'''
    return frame(w, h, "LANGUAGE.MATRIX", "live · by bytes across owned repos", "#22d3ee", body)


def streaks(days):
    today = dt.date.today()
    counts = [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for d in days]
    counts = [c for c in counts if c[0] <= today]
    longest = run = 0
    for _, n in counts:
        run = run + 1 if n else 0
        longest = max(longest, run)
    current = 0
    for i, (day, n) in enumerate(reversed(counts)):
        if n:
            current += 1
        elif i == 0 and day == today:
            continue
        else:
            break
    return current, longest


def telemetry_svg(user):
    cc = user["contributionsCollection"]
    cal = cc["contributionCalendar"]
    days = [d for wk in cal["weeks"] for d in wk["contributionDays"]]
    weekly = [sum(d["contributionCount"] for d in wk["contributionDays"]) for wk in cal["weeks"]]
    current, longest = streaks(days)
    best = max(days, key=lambda d: d["contributionCount"])
    active = sum(1 for d in days if d["contributionCount"])
    cards = [
        (str(cal["totalContributions"]), "CONTRIBUTIONS · 1Y", "#22d3ee"),
        (f"{current}d", "CURRENT STREAK", "#f59e0b"),
        (f"{longest}d", "LONGEST STREAK", "#f472b6"),
        (str(active), "ACTIVE DAYS", "#22c55e"),
        (str(best["contributionCount"]), "BEST DAY", "#a78bfa"),
    ]
    w, h = 1000, 400
    cw = (w - 48 - 4 * 14) / 5
    body = ""
    for i, (v, label, c) in enumerate(cards):
        x = 24 + i * (cw + 14)
        body += f'''<g>{anim("opacity", 0, 1, i * 0.12, 0.5)}<rect x="{x:.1f}" y="64" width="{cw:.1f}" height="88" rx="12" fill="#0f172a" stroke="{c}" stroke-opacity="0.55"/>
<rect x="{x:.1f}" y="64" width="{cw:.1f}" height="4" rx="2" fill="{c}"/>
<text x="{x + cw / 2:.1f}" y="114" text-anchor="middle" font-family="{SANS}" font-weight="800" font-size="30" fill="{c}">{v}</text>
<text x="{x + cw / 2:.1f}" y="138" text-anchor="middle" font-family="{MONO}" font-size="10.5" letter-spacing="1.2" fill="#94a3b8">{label}</text></g>'''
    gx, gy, gw, gh = 40, 200, w - 80, 150
    peak = max(weekly) or 1
    bw = gw / len(weekly)
    body += f'<text x="24" y="186" font-family="{MONO}" font-size="12" letter-spacing="2" fill="#22d3ee">▸ WEEKLY CONTRIBUTIONS // LAST 52 WEEKS</text>'
    for k in range(1, 4):
        yy = gy + gh - gh * k / 3
        body += f'<line x1="{gx}" y1="{yy:.1f}" x2="{gx + gw}" y2="{yy:.1f}" stroke="#1e293b" stroke-dasharray="3 5"/>'
        body += f'<text x="{gx - 8}" y="{yy + 4:.1f}" text-anchor="end" font-family="{MONO}" font-size="10" fill="#475569">{round(peak * k / 3)}</text>'
    pts = []
    for i, n in enumerate(weekly):
        bh = max(gh * n / peak, 1.5 if n else 0)
        x = gx + i * bw
        pts.append(f"{x + bw / 2:.1f},{gy + gh - gh * n / peak:.1f}")
        body += f'<rect x="{x + 1.5:.1f}" y="{gy + gh - bh:.1f}" width="{bw - 3:.1f}" height="{bh:.1f}" rx="2" fill="url(#g)" opacity="0.85">{anim("height", 0, round(bh, 1), 0.3 + i * 0.02, 0.4)}{anim("y", gy + gh, round(gy + gh - bh, 1), 0.3 + i * 0.02, 0.4)}</rect>'
    body += f'<polyline points="{" ".join(pts)}" fill="none" stroke="#f472b6" stroke-width="2" stroke-opacity="0.9" stroke-linejoin="round"/>'
    body += f'<line x1="{gx}" y1="{gy + gh}" x2="{gx + gw}" y2="{gy + gh}" stroke="#334155"/>'
    first = dt.date.fromisoformat(days[0]["date"]).strftime("%b %Y")
    body += f'<text x="{gx}" y="{gy + gh + 22}" font-family="{MONO}" font-size="10" fill="#64748b">{first}</text>'
    body += f'<text x="{gx + gw}" y="{gy + gh + 22}" text-anchor="end" font-family="{MONO}" font-size="10" fill="#64748b">now</text>'
    sub = f'{cc["totalCommitContributions"]} commits · {cc["totalPullRequestContributions"]} PRs · {cc["totalIssueContributions"]} issues · {cc["totalRepositoryContributions"]} repos'
    return frame(w, h, "CONTRIBUTION.TELEMETRY", sub, "#a855f7", body)


def main():
    if not TOKEN:
        raise SystemExit("GITHUB_TOKEN is required")
    user = gql()
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "languages.svg"), "w", encoding="utf-8") as f:
        f.write(languages_svg(user))
    with open(os.path.join(OUT, "contrib-telemetry.svg"), "w", encoding="utf-8") as f:
        f.write(telemetry_svg(user))


if __name__ == "__main__":
    main()

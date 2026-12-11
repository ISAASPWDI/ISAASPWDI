import json
import os
import sys
import urllib.request
from datetime import date

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

THEMES = {
    "assets/telemetry.svg": {"bg": "#ffffff", "border": "#d0d7de", "text": "#1f2328", "accent": "#0969da", "muted": "#59636e", "ok": "#116329", "grid": "#eaeef2"},
    "assets/dark/telemetry.svg": {"bg": "#0d1117", "border": "#30363d", "text": "#e6edf3", "accent": "#58a6ff", "muted": "#8b949e", "ok": "#7ee787", "grid": "#21262d"},
}

WIDTH, HEIGHT = 900, 318
LEFT, RIGHT, TOP, BOTTOM = 64, 872, 118, 262
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def fetch_calendar(login, token):
    body = json.dumps({"query": QUERY, "variables": {"login": login}}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", data=body, headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    return payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]


def flatten(calendar):
    return [(date.fromisoformat(d["date"]), d["contributionCount"]) for w in calendar["weeks"] for d in w["contributionDays"]]


def weekly(days):
    weeks = [days[i:i + 7] for i in range(0, len(days), 7)]
    return [(w[0][0], sum(c for _, c in w)) for w in weeks]


def streaks(days):
    longest = run = 0
    for _, count in days:
        run = run + 1 if count else 0
        longest = max(longest, run)
    current = 0
    for index, (_, count) in enumerate(reversed(days)):
        if count:
            current += 1
        elif index > 0:
            break
    return current, longest


def stats(calendar):
    days = flatten(calendar)
    current, longest = streaks(days)
    best_day, best_count = max(days, key=lambda d: d[1])
    return {
        "total": calendar["totalContributions"],
        "active": sum(1 for _, c in days if c),
        "current": current,
        "longest": longest,
        "best": f"{best_count} ({best_day.strftime('%d %b')})",
        "weeks": weekly(days),
    }


def points(weeks):
    peak = max((c for _, c in weeks), default=0) or 1
    step = (RIGHT - LEFT) / max(len(weeks) - 1, 1)
    return [(LEFT + i * step, BOTTOM - c / peak * (BOTTOM - TOP)) for i, (_, c) in enumerate(weeks)], peak


def axis(weeks, peak, t):
    parts = []
    for fraction in (0, 0.5, 1):
        y = BOTTOM - fraction * (BOTTOM - TOP)
        parts.append(f'<line x1="{LEFT}" y1="{y:.1f}" x2="{RIGHT}" y2="{y:.1f}" stroke="{t["grid"]}" stroke-width="1"/>')
        parts.append(f'<text x="{LEFT - 10}" y="{y + 4:.1f}" fill="{t["muted"]}" font-size="11" text-anchor="end">{round(peak * fraction)}</text>')
    step = (RIGHT - LEFT) / max(len(weeks) - 1, 1)
    seen = set()
    for i, (start, _) in enumerate(weeks):
        if start.month not in seen and start.day <= 7:
            seen.add(start.month)
            parts.append(f'<text x="{LEFT + i * step:.1f}" y="{BOTTOM + 20}" fill="{t["muted"]}" font-size="11" text-anchor="middle">{MONTHS[start.month - 1]}</text>')
    return "".join(parts)


def chart(weeks, t):
    coords, peak = points(weeks)
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    area = f"{LEFT},{BOTTOM} {line} {RIGHT},{BOTTOM}"
    dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="{t["accent"]}"/>' for x, y in coords)
    return (axis(weeks, peak, t)
            + f'<polygon points="{area}" fill="url(#fade)"/>'
            + f'<polyline points="{line}" fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linejoin="round"/>'
            + dots)


def header(s, t):
    cells = [("contributions", f'{s["total"]:,}'), ("active days", s["active"]), ("current streak", f'{s["current"]}d'), ("longest streak", f'{s["longest"]}d'), ("best day", s["best"])]
    width = (RIGHT - 28) / len(cells)
    out = [f'<text x="28" y="38" fill="{t["accent"]}" font-size="14.5" font-weight="700">$ git log --since="1 year" --stat | telemetry</text>']
    for i, (label, value) in enumerate(cells):
        x = 28 + i * width
        out.append(f'<text x="{x:.1f}" y="70" fill="{t["ok"]}" font-size="18" font-weight="700">{value}</text>')
        out.append(f'<text x="{x:.1f}" y="90" fill="{t["muted"]}" font-size="11.5">{label}</text>')
    return "".join(out)


def render(s, t):
    return (f'<svg width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" xmlns="http://www.w3.org/2000/svg">'
            f'<defs><style>text{{font-family:\'JetBrains Mono\',\'Fira Code\',\'SFMono-Regular\',Consolas,monospace;}}</style>'
            f'<linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{t["accent"]}" stop-opacity="0.35"/><stop offset="1" stop-color="{t["accent"]}" stop-opacity="0.02"/></linearGradient></defs>'
            f'<rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="12" ry="12" fill="{t["bg"]}" stroke="{t["border"]}" stroke-width="1"/>'
            + header(s, t) + chart(s["weeks"], t)
            + f'<text x="{RIGHT}" y="{HEIGHT - 12}" fill="{t["muted"]}" font-size="10.5" text-anchor="end">weekly contributions · updated {date.today().isoformat()}</text>'
            + "</svg>")


def main():
    login = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GITHUB_LOGIN", "ISAASPWDI")
    s = stats(fetch_calendar(login, os.environ["GITHUB_TOKEN"]))
    for path, theme in THEMES.items():
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(render(s, theme))


if __name__ == "__main__":
    main()

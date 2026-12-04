#!/usr/bin/env python3
"""Profile auto-updater: GitHub API -> chess board + Pac-Man + stats graphs + README.

Fetches your real data from the GitHub GraphQL API (contributions, commits, PRs,
issues, repos, recent pushes) and generates, with ZERO third-party dependencies:

  assets/chess-board.svg          8x8 board, one square per day (last 64 days)
  assets/pacman-contribution.svg  ANIMATED Pac-Man + ghost eating your contribution graph
  assets/stats-monthly.svg        ANIMATED monthly contribution bars
  assets/stats-weekly.svg         ANIMATED weekly contribution line
  assets/stats-weekday.svg        STATIC contributions-by-weekday bars
  assets/tech-stack.svg           ANIMATED most-used languages (auto-detected from your repos)

Also rewrites the banner headline + typing text + tech-stack section with your top languages.

Then rewrites the auto-generated blocks of README.md (and this code listing).

Usage:  GH_TOKEN=... python scripts/update_profile.py      (real data)
        python scripts/update_profile.py --demo           (fake data, preview only)
"""
import os, sys, json, re, random, calendar, datetime as dt, urllib.request
from urllib.parse import quote, quote_plus
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "alam292"
TOKEN = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOW = dt.datetime.now(dt.timezone.utc)

FONT = "Fira Code,Consolas,monospace"
SYMBOLS = "Segoe UI Symbol,Noto Sans Symbols 2,DejaVu Sans,Arial Unicode MS,sans-serif"
BG, TXT, DIM, RED = "#0D1117", "#C9D1D9", "#8B949E", "#E63946"
LEVELS = ["#5c1a1a", "#8b0000", "#d62828", "#ff4d4d"]          # light -> heavy red
RANKS = [(0, "Pawn", "♟"), (100, "Knight", "♞"), (500, "Bishop", "♝"),
         (1000, "Rook", "♜"), (2000, "Queen", "♛"), (5000, "King", "♚")]
DAY_PIECE = [(15, "♛"), (10, "♜"), (6, "♝"), (3, "♞"), (1, "♟")]

QUERY = """
query($login:String!){ user(login:$login){
  repositories(ownerAffiliations:OWNER,isFork:false){totalCount}
  forkedRepos: repositories(ownerAffiliations:OWNER,isFork:true){totalCount}
  stars: repositories(first:100,ownerAffiliations:OWNER,isFork:false){
    nodes{ stargazerCount forkCount } }
  recent: repositories(first:20,ownerAffiliations:OWNER,orderBy:{field:PUSHED_AT,direction:DESC}){
    nodes{
      name url description pushedAt stargazerCount forkCount isPrivate
      primaryLanguage{ name color }
      defaultBranchRef{ target{ ... on Commit{
        history(first:10){ nodes{ messageHeadline committedDate url oid } }
      } } }
    } }
  langs: repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){
    nodes{ languages(first:10,orderBy:{field:SIZE,direction:DESC}){ edges{ size node{ name color } } } } }
  pullRequests(first:20,orderBy:{field:CREATED_AT,direction:DESC}){
    totalCount
    nodes{ title url state createdAt repository{ nameWithOwner } } }
  openPRs: pullRequests(states:OPEN){ totalCount }
  mergedPRs: pullRequests(states:MERGED){ totalCount }
  closedPRs: pullRequests(states:CLOSED){ totalCount }
  issues(first:20,orderBy:{field:CREATED_AT,direction:DESC}){
    totalCount
    nodes{ title url state createdAt repository{ nameWithOwner } } }
  openIssues: issues(states:OPEN){ totalCount }
  closedIssues: issues(states:CLOSED){ totalCount }
  contributionsCollection{
    totalCommitContributions totalPullRequestContributions
    totalIssueContributions totalRepositoryContributions
    contributionCalendar{ totalContributions
      weeks{contributionDays{date contributionCount}} } } } }
"""

# ----------------------------------------------------------------------------- data
def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {TOKEN}", "User-Agent": "profile-updater"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in data:
        sys.exit(f"GitHub API error: {data['errors']}")
    return data["data"]["user"]

def demo():
    random.seed(7)
    today = dt.date.today()
    start = today - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)          # back to Sunday
    days, d = [], start
    while d <= today:
        days.append({"date": d.isoformat(), "contributionCount": random.choice([0, 0, 0, 1, 2, 3, 5, 8, 12, 17])})
        d += dt.timedelta(days=1)
    weeks = [{"contributionDays": days[i:i + 7]} for i in range(0, len(days), 7)]
    total = sum(x["contributionCount"] for x in days)
    mk = lambda n, c, z: {"size": z, "node": {"name": n, "color": c}}
    langs = {"nodes": [{"languages": {"edges": [mk("Python", "#3572A5", 90000), mk("Jupyter Notebook", "#DA5B0B", 60000), mk("HTML", "#e34c26", 20000)]}},
                       {"languages": {"edges": [mk("Python", "#3572A5", 40000), mk("JavaScript", "#f1e05a", 30000), mk("CSS", "#563d7c", 9000)]}},
                       {"languages": {"edges": [mk("SQL", "#e38c00", 15000), mk("Shell", "#89e051", 3000)]}}]}
    ts = lambda d_off: (NOW - dt.timedelta(days=d_off)).isoformat()
    demo_commits = lambda r: {"target": {"history": {"nodes": [
        {"messageHeadline": f"feat: update {r} analytics pipeline", "committedDate": ts(0), "url": f"https://github.com/{USER}/{r}/commit/a1b2c3d", "oid": "a1b2c3d4e5"},
        {"messageHeadline": f"fix: clean null handling in {r}", "committedDate": ts(2), "url": f"https://github.com/{USER}/{r}/commit/f6e5d4c", "oid": "f6e5d4c3b2"},
    ]}}}
    return {
        "repositories": {"totalCount": 18},
        "forkedRepos": {"totalCount": 3},
        "stars": {"nodes": [{"stargazerCount": 12, "forkCount": 4}, {"stargazerCount": 8, "forkCount": 2}]},
        "langs": langs,
        "recent": {"nodes": [
            {"name": "ecommerce-sales-analysis", "url": f"https://github.com/{USER}/ecommerce-sales-analysis",
             "description": "End-to-end Python & SQL sales dashboard", "pushedAt": ts(0), "stargazerCount": 12, "forkCount": 4,
             "isPrivate": False, "primaryLanguage": {"name": "Python", "color": "#3572A5"}, "defaultBranchRef": demo_commits("ecommerce-sales-analysis")},
            {"name": "customer-churn-sql", "url": f"https://github.com/{USER}/customer-churn-sql",
             "description": "Cohort & retention analysis in PostgreSQL", "pushedAt": ts(3), "stargazerCount": 8, "forkCount": 2,
             "isPrivate": False, "primaryLanguage": {"name": "SQL", "color": "#e38c00"}, "defaultBranchRef": demo_commits("customer-churn-sql")},
            {"name": "portfolio-dashboard", "url": f"https://github.com/{USER}/portfolio-dashboard",
             "description": "Interactive analytics portfolio", "pushedAt": ts(7), "stargazerCount": 5, "forkCount": 1,
             "isPrivate": False, "primaryLanguage": {"name": "JavaScript", "color": "#f1e05a"}, "defaultBranchRef": demo_commits("portfolio-dashboard")},
        ]},
        "pullRequests": {"totalCount": 21, "nodes": [
            {"title": "Add automated KPI trend charts", "url": f"https://github.com/{USER}/ecommerce-sales-analysis/pull/4",
             "state": "MERGED", "createdAt": ts(1), "repository": {"nameWithOwner": f"{USER}/ecommerce-sales-analysis"}},
            {"title": "Optimize SQL cohort query", "url": f"https://github.com/{USER}/customer-churn-sql/pull/2",
             "state": "OPEN", "createdAt": ts(4), "repository": {"nameWithOwner": f"{USER}/customer-churn-sql"}},
        ]},
        "openPRs": {"totalCount": 1}, "mergedPRs": {"totalCount": 18}, "closedPRs": {"totalCount": 2},
        "issues": {"totalCount": 6, "nodes": [
            {"title": "Handle missing currency column in Q4 CSV", "url": f"https://github.com/{USER}/ecommerce-sales-analysis/issues/3",
             "state": "CLOSED", "createdAt": ts(2), "repository": {"nameWithOwner": f"{USER}/ecommerce-sales-analysis"}},
            {"title": "Add dark mode toggle to dashboard", "url": f"https://github.com/{USER}/portfolio-dashboard/issues/1",
             "state": "OPEN", "createdAt": ts(6), "repository": {"nameWithOwner": f"{USER}/portfolio-dashboard"}},
        ]},
        "openIssues": {"totalCount": 2}, "closedIssues": {"totalCount": 4},
        "contributionsCollection": {"totalCommitContributions": 342, "totalPullRequestContributions": 21,
          "totalIssueContributions": 6, "totalRepositoryContributions": 8,
          "contributionCalendar": {"totalContributions": total, "weeks": weeks}}}

def streaks(days):
    counts = [d["contributionCount"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    i = len(counts) - 1
    if i >= 0 and counts[i] == 0:
        i -= 1                                    # today not counted yet -> streak still alive
    cur = 0
    while i >= 0 and counts[i]:
        cur += 1; i -= 1
    return cur, longest

def rank_info(total):
    idx = max(i for i, r in enumerate(RANKS) if total >= r[0])
    return idx, (RANKS[idx + 1] if idx + 1 < len(RANKS) else None)

def row_of(date_str):                              # Sunday = 0 ... Saturday = 6
    return (dt.date.fromisoformat(date_str).weekday() + 1) % 7

def heat(n, mx):
    return LEVELS[min(3, max(0, -(-n * 4 // mx) - 1))] if n else None

def svg_open(w, h):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
            f'<rect width="{w}" height="{h}" rx="14" fill="{BG}"/>']

def title(o, w, text, sub=None):
    o.append(f'<text x="{w/2}" y="30" text-anchor="middle" font-family="{FONT}" font-size="16" font-weight="700" fill="{RED}">{escape(text)}</text>')
    if sub:
        o.append(f'<text x="{w/2}" y="48" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{DIM}">{escape(sub)}</text>')

# ----------------------------------------------------------------------------- chess board
def piece_for(n):
    for t, g in DAY_PIECE:
        if n >= t:
            return g
    return ""

def draw_chess(days64, total, cur, longest, rk):
    SQ, OX, OY = 52, 30, 100
    W, H = OX * 2 + SQ * 8, OY + SQ * 8 + 74
    mx = max([d["contributionCount"] for d in days64] + [1])
    o = svg_open(W, H)
    title(o, W, f"{rk[2]}\uFE0E {USER} · {rk[1]} rank")
    o.append(f'<text x="{W/2}" y="58" text-anchor="middle" font-family="{FONT}" font-size="13" fill="{TXT}">{total} contributions (1 yr) · streak {cur}d · best {longest}d</text>')
    o.append(f'<text x="{W/2}" y="78" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{DIM}">each square = 1 day · last 64 days · brighter = more commits</text>')
    o.append(f'<rect x="{OX-4}" y="{OY-4}" width="{SQ*8+8}" height="{SQ*8+8}" rx="4" fill="#8B0000"/>')
    for i, d in enumerate(days64):
        r, c = divmod(i, 8)
        x, y, n = OX + c * SQ, OY + r * SQ, d["contributionCount"]
        fill = heat(n, mx) or ("#1c2128" if (r + c) % 2 == 0 else "#161b22")
        o.append(f'<rect x="{x}" y="{y}" width="{SQ}" height="{SQ}" fill="{fill}"><title>{d["date"]}: {n}</title></rect>')
        last = i == len(days64) - 1
        g = "♚" if last else piece_for(n)
        if last:
            o.append(f'<rect x="{x+2}" y="{y+2}" width="{SQ-4}" height="{SQ-4}" fill="none" stroke="#FFF" stroke-width="2"><animate attributeName="opacity" values="1;0.25;1" dur="2s" repeatCount="indefinite"/></rect>')
        if g:
            o.append(f'<text x="{x+SQ/2}" y="{y+SQ/2+15}" text-anchor="middle" font-size="{SQ-12}" font-family="{SYMBOLS}" fill="#FFF" stroke="#000" stroke-width="1" paint-order="stroke">{g}\uFE0E</text>')
    o.append(f'<text x="{W/2}" y="{H-36}" text-anchor="middle" font-family="{FONT}" font-size="12" fill="{TXT}">♟ 1-2   ♞ 3-5   ♝ 6-9   ♜ 10-14   ♛ 15+   ♚ today</text>')
    o.append(f'<text x="{W/2}" y="{H-14}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{DIM}">auto-updated {NOW:%Y-%m-%d %H:%M} UTC via GitHub API</text></svg>')
    return "\n".join(o)

# ----------------------------------------------------------------------------- Pac-Man
def draw_pacman(weeks, total, cur):
    P, C, OX, OY, STEP, LAG = 17, 14, 34, 66, 0.06, 14
    cols = len(weeks)
    W, H = OX * 2 + cols * P, OY + 7 * P + 52
    cells = {}
    for c, w in enumerate(weeks):
        for d in w["contributionDays"]:
            cells[(c, row_of(d["date"]))] = d
    mx = max([d["contributionCount"] for d in cells.values()] + [1])
    path, row_start = [], []                                   # zig-zag: row by row
    for r in range(7):
        row_start.append(len(path))
        rng = range(cols) if r % 2 == 0 else range(cols - 1, -1, -1)
        path += [(c, r) for c in rng if (c, r) in cells]
    T = len(path) * STEP + 3.0

    def ctr(c, r):
        return OX + c * P + C / 2, OY + r * P + C / 2
    kt = lambda times: ";".join(f"{x / T:.5f}" for x in times)
    pos = [ctr(*p) for p in path]

    o = svg_open(W, H)
    title(o, W, f"PAC-MAN · {USER}", f"{total} contributions · current streak {cur} days · eating my graph")
    seen, last_c = set(), -9
    for c, w in enumerate(weeks):                              # month labels
        m = dt.date.fromisoformat(w["contributionDays"][0]["date"]).month
        if m not in seen and c < cols - 2 and c - last_c >= 3:
            seen.add(m); last_c = c
            o.append(f'<text x="{OX + c*P}" y="{OY-8}" font-family="{FONT}" font-size="10" fill="{DIM}">{calendar.month_abbr[m]}</text>')
    for (c, r), d in cells.items():                            # empty maze squares
        o.append(f'<rect x="{OX+c*P}" y="{OY+r*P}" width="{C}" height="{C}" rx="3" fill="#161b22"/>')
    t_of = {p: i * STEP for i, p in enumerate(path)}
    for (c, r), d in cells.items():                            # pellets that get eaten
        col = heat(d["contributionCount"], mx)
        if not col:
            continue
        o.append(f'<rect x="{OX+c*P}" y="{OY+r*P}" width="{C}" height="{C}" rx="3" fill="{col}"><title>{d["date"]}: {d["contributionCount"]}</title>'
                 f'<animate attributeName="opacity" dur="{T:.2f}s" repeatCount="indefinite" calcMode="discrete" keyTimes="0;{t_of[(c,r)]/T:.5f}" values="1;0"/></rect>')
    times = [i * STEP for i in range(len(path))] + [T]
    # ghost (red) chasing LAG cells behind
    gp = [pos[max(i - LAG, 0)] for i in range(len(path))]
    gv = ";".join(f"{x:.1f} {y:.1f}" for x, y in gp + [gp[-1]])
    o.append(f'<g transform="translate({gp[0][0]:.1f} {gp[0][1]:.1f})"><animateTransform attributeName="transform" type="translate" dur="{T:.2f}s" repeatCount="indefinite" keyTimes="{kt(times)}" values="{gv}"/>'
             f'<path d="M-8,8 L-8,-1 A8,8 0 0 1 8,-1 L8,8 L5.3,5.5 L2.7,8 L0,5.5 L-2.7,8 L-5.3,5.5 Z" fill="{RED}"/>'
             '<circle cx="-3" cy="-2" r="2.4" fill="#fff"/><circle cx="3" cy="-2" r="2.4" fill="#fff"/>'
             '<circle cx="-2.4" cy="-2" r="1.1" fill="#12328f"/><circle cx="3.6" cy="-2" r="1.1" fill="#12328f"/></g>')
    # Pac-Man (yellow) with chomping mouth, flips direction every row
    pv = ";".join(f"{x:.1f} {y:.1f}" for x, y in pos + [pos[-1]])
    flip_t = [row_start[r] * STEP for r in range(7) if row_start[r] < len(path)]
    flip_v = ";".join("1 1" if r % 2 == 0 else "-1 1" for r in range(len(flip_t)))
    opn, cls = "M0,0 L8.3,-4.4 A9.4,9.4 0 1 0 8.3,4.4 Z", "M0,0 L9.4,-0.1 A9.4,9.4 0 1 0 9.4,0.1 Z"
    o.append(f'<g transform="translate({pos[0][0]:.1f} {pos[0][1]:.1f})"><animateTransform attributeName="transform" type="translate" dur="{T:.2f}s" repeatCount="indefinite" keyTimes="{kt(times)}" values="{pv}"/>'
             f'<g><animateTransform attributeName="transform" type="scale" dur="{T:.2f}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kt(flip_t)}" values="{flip_v}"/>'
             f'<path d="{opn}" fill="#FFD60A"><animate attributeName="d" dur="0.3s" repeatCount="indefinite" values="{opn};{cls};{opn}"/></path></g></g>')
    ly = H - 18
    o.append(f'<text x="{OX}" y="{ly}" font-family="{FONT}" font-size="10" fill="{DIM}">Less</text>')
    for i, col in enumerate(["#161b22"] + LEVELS):
        o.append(f'<rect x="{OX+30+i*16}" y="{ly-10}" width="12" height="12" rx="2" fill="{col}"/>')
    o.append(f'<text x="{OX+30+5*16+4}" y="{ly}" font-family="{FONT}" font-size="10" fill="{DIM}">More</text>')
    o.append(f'<text x="{W-OX}" y="{ly}" text-anchor="end" font-family="{FONT}" font-size="10" fill="{DIM}">auto-updated {NOW:%Y-%m-%d %H:%M} UTC</text></svg>')
    return "\n".join(o)

# ----------------------------------------------------------------------------- stats graphs
def monthly(days):
    m = {}
    for d in days:
        m[d["date"][:7]] = m.get(d["date"][:7], 0) + d["contributionCount"]
    return sorted(m.items())[-12:]

def draw_monthly(days):
    data = monthly(days)
    W, H, base, maxh, T = 480, 270, 226, 140, 7.0
    mx = max([v for _, v in data] + [1])
    o = svg_open(W, H)
    title(o, W, "Monthly contributions", "animated · last 12 months")
    slot = (W - 40) / len(data)
    for i, (k, v) in enumerate(data):
        x, h = 24 + i * slot + (slot - 22) / 2, max(2, v / mx * maxh)
        s, e = 0.4 + i * 0.25, 0.4 + i * 0.25 + 0.7
        col = "#ff4d4d" if v == mx else "#b22222"
        o.append(f'<rect x="{x:.1f}" y="{base-h:.1f}" width="22" height="{h:.1f}" rx="3" fill="{col}">'
                 f'<animate attributeName="height" dur="{T}s" repeatCount="indefinite" keyTimes="0;{s/T:.4f};{e/T:.4f};1" values="0;0;{h:.1f};{h:.1f}"/>'
                 f'<animate attributeName="y" dur="{T}s" repeatCount="indefinite" keyTimes="0;{s/T:.4f};{e/T:.4f};1" values="{base};{base};{base-h:.1f};{base-h:.1f}"/></rect>')
        o.append(f'<text x="{x+11:.1f}" y="{base-h-5:.1f}" text-anchor="middle" font-family="{FONT}" font-size="10" fill="{TXT}" opacity="0">{v}'
                 f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="0;{e/T:.4f}" values="0;1"/></text>')
        o.append(f'<text x="{x+11:.1f}" y="{base+16}" text-anchor="middle" font-family="{FONT}" font-size="10" fill="{DIM}">{calendar.month_abbr[int(k[5:])]}</text>')
    o.append(f'<line x1="20" y1="{base}" x2="{W-20}" y2="{base}" stroke="#30363d"/></svg>')
    return "\n".join(o)

def draw_weekday(days):
    names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    tot = [0] * 7
    for d in days:
        tot[row_of(d["date"])] += d["contributionCount"]
    W, H, base, maxh = 480, 270, 226, 140
    mx = max(tot + [1])
    o = svg_open(W, H)
    title(o, W, "Contributions by weekday", "static · last 12 months")
    slot = (W - 40) / 7
    for i, v in enumerate(tot):
        x, h = 24 + i * slot + (slot - 34) / 2, max(2, v / mx * maxh)
        col = "#ff4d4d" if v == mx else "#8b0000"
        o.append(f'<rect x="{x:.1f}" y="{base-h:.1f}" width="34" height="{h:.1f}" rx="4" fill="{col}"/>')
        o.append(f'<text x="{x+17:.1f}" y="{base-h-5:.1f}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{TXT}">{v}</text>')
        o.append(f'<text x="{x+17:.1f}" y="{base+16}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{DIM}">{names[i]}</text>')
    o.append(f'<line x1="20" y1="{base}" x2="{W-20}" y2="{base}" stroke="#30363d"/></svg>')
    return "\n".join(o)

def draw_weekly(weeks):
    tot = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
    W, H, L, R, top, base, T = 980, 250, 44, 24, 70, 206, 8.0
    mx = max(tot + [1])
    xs = [L + i * (W - L - R) / max(1, len(tot) - 1) for i in range(len(tot))]
    ys = [base - v / mx * (base - top) for v in tot]
    pts = " L".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    length = sum(((xs[i+1]-xs[i])**2 + (ys[i+1]-ys[i])**2) ** 0.5 for i in range(len(xs) - 1)) + 10
    peak = tot.index(max(tot))
    o = svg_open(W, H)
    o.insert(2, '<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#E63946" stop-opacity=".55"/><stop offset="1" stop-color="#E63946" stop-opacity="0"/></linearGradient></defs>')
    title(o, W, "Weekly contributions", f"animated · peak week: {max(tot)} contributions")
    for frac in (0, .5, 1):
        y = base - frac * (base - top)
        o.append(f'<line x1="{L}" y1="{y:.1f}" x2="{W-R}" y2="{y:.1f}" stroke="#21262d"/><text x="{L-6}" y="{y+4:.1f}" text-anchor="end" font-family="{FONT}" font-size="10" fill="{DIM}">{int(mx*frac)}</text>')
    o.append(f'<path d="M{xs[0]:.1f},{base} L{pts} L{xs[-1]:.1f},{base} Z" fill="url(#g)" opacity="0">'
             f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" keyTimes="0;0.5;1" values="0;1;1"/></path>')
    o.append(f'<path d="M{pts}" fill="none" stroke="{RED}" stroke-width="2.5" stroke-linejoin="round" stroke-dasharray="{length:.0f}" stroke-dashoffset="0">'
             f'<animate attributeName="stroke-dashoffset" dur="{T}s" repeatCount="indefinite" keyTimes="0;0.5;1" values="{length:.0f};0;0"/></path>')
    o.append(f'<circle cx="{xs[peak]:.1f}" cy="{ys[peak]:.1f}" r="4" fill="#FFF"><animate attributeName="r" values="3;6;3" dur="1.6s" repeatCount="indefinite"/></circle>')
    seen, last_i = set(), -9
    for i, w in enumerate(weeks):
        m = dt.date.fromisoformat(w["contributionDays"][0]["date"]).month
        if m not in seen and i < len(weeks) - 2 and i - last_i >= 3:
            seen.add(m); last_i = i
            o.append(f'<text x="{xs[i]:.1f}" y="{base+18}" font-family="{FONT}" font-size="10" fill="{DIM}">{calendar.month_abbr[m]}</text>')
    o.append('</svg>')
    return "\n".join(o)

# ----------------------------------------------------------------------------- activity filters & dashboard
def filter_window(days, n):
    sub = days[-n:] if len(days) >= n else days
    tot = sum(d["contributionCount"] for d in sub)
    act = sum(1 for d in sub if d["contributionCount"])
    best = max(sub, key=lambda d: d["contributionCount"]) if sub else {"date": "-", "contributionCount": 0}
    avg = tot / max(1, len(sub))
    return {"days": sub, "total": tot, "active": act, "len": len(sub), "best": best, "avg": avg}

def draw_activity_filters(days, cc):
    W, H = 980, 210
    o = svg_open(W, H)
    title(o, W, "Activity Overview · Day / Week / Month / Year", f"auto-updated {NOW:%Y-%m-%d %H:%M} UTC")
    windows = [
        ("DAY (24h)", filter_window(days, 1), "today"),
        ("WEEK (7d)", filter_window(days, 7), "last 7 days"),
        ("MONTH (30d)", filter_window(days, 30), "last 30 days"),
        ("YEAR (365d)", filter_window(days, len(days)), f"{cc['totalCommitContributions']} commits"),
    ]
    cw, gap, ox, oy, ch = 220, 16, 26, 68, 118
    for i, (label, w, sub_lbl) in enumerate(windows):
        x = ox + i * (cw + gap)
        o.append(f'<rect x="{x}" y="{oy}" width="{cw}" height="{ch}" rx="10" fill="#161b22" stroke="#30363d"/>')
        o.append(f'<rect x="{x}" y="{oy}" width="{cw}" height="4" rx="2" fill="{RED}"/>')
        o.append(f'<text x="{x+16}" y="{oy+26}" font-family="{FONT}" font-size="11" font-weight="700" fill="{DIM}">{escape(label)}</text>')
        o.append(f'<text x="{x+16}" y="{oy+62}" font-family="{FONT}" font-size="28" font-weight="700" fill="#FFF">{w["total"]}</text>')
        o.append(f'<text x="{x+16}" y="{oy+82}" font-family="{FONT}" font-size="11" fill="{TXT}">{w["active"]}/{w["len"]} active · {w["avg"]:.1f}/day</text>')
        o.append(f'<text x="{x+16}" y="{oy+102}" font-family="{FONT}" font-size="10" fill="{RED}">{escape(sub_lbl)} · peak {w["best"]["contributionCount"]}</text>')
    o.append('</svg>')
    return "\n".join(o)

def md_safe(s, limit=58):
    s = (s or "").replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip()
    return (s[:limit - 1] + "…") if len(s) > limit else s

def count_recent(items, key, days_ago):
    cutoff = (NOW.date() - dt.timedelta(days=days_ago)).isoformat()
    return sum(1 for x in items if (x.get(key) or "")[:10] >= cutoff)

def collect_recent_commits(u, limit=6):
    items = []
    for r in u["recent"]["nodes"]:
        hist = ((r.get("defaultBranchRef") or {}).get("target") or {}).get("history", {}).get("nodes", [])
        for c in hist:
            items.append({
                "repo": r["name"], "repo_url": r["url"],
                "msg": c["messageHeadline"], "date": c["committedDate"][:10],
                "ts": c["committedDate"], "url": c["url"], "sha": c["oid"][:7],
            })
    items.sort(key=lambda x: x["ts"], reverse=True)
    return items[:limit] if limit is not None else items

def state_badge(state):
    return {"MERGED": "🟣 `MERGED`", "OPEN": "🟢 `OPEN`", "CLOSED": "🔴 `CLOSED`"}.get(state, f"`{state}`")

def activity_dashboard_block(u, days, cur, longest):
    cc = u["contributionsCollection"]
    d1, d2 = (days[-1] if days else {"date": "-", "contributionCount": 0}), (days[-2] if len(days) > 1 else {"date": "-", "contributionCount": 0})
    w7, w30, w365 = filter_window(days, 7), filter_window(days, 30), filter_window(days, len(days))
    delta = d1["contributionCount"] - d2["contributionCount"]
    delta_txt = f"+{delta}" if delta > 0 else str(delta)

    # 7-day bar table
    week_rows = "\n".join(
        f'| {d["date"]} ({dt.date.fromisoformat(d["date"]).strftime("%a")}) | **{d["contributionCount"]}** | {"🟥" * min(10, d["contributionCount"]) or "▫️"} |'
        for d in w7["days"]
    )
    # Monthly last 4 weeks breakdown
    month_weeks = []
    for idx in range(0, len(w30["days"]), 7):
        chunk = w30["days"][idx:idx + 7]
        month_weeks.append(f'| {chunk[0]["date"]} → {chunk[-1]["date"]} | **{sum(x["contributionCount"] for x in chunk)}** | {sum(1 for x in chunk if x["contributionCount"])}/{len(chunk)} |')
    month_rows = "\n".join(month_weeks)

    # Pull Requests
    prs = u.get("pullRequests", {"totalCount": 0, "nodes": []})
    pr_open = u.get("openPRs", {}).get("totalCount", sum(1 for p in prs["nodes"] if p["state"] == "OPEN"))
    pr_merged = u.get("mergedPRs", {}).get("totalCount", sum(1 for p in prs["nodes"] if p["state"] == "MERGED"))
    pr_closed = u.get("closedPRs", {}).get("totalCount", sum(1 for p in prs["nodes"] if p["state"] == "CLOSED"))
    pr_recent_30d = count_recent(prs["nodes"], "createdAt", 30)
    pr_rows = "\n".join(
        f'| {state_badge(p["state"])} | [`{p["repository"]["nameWithOwner"]}`](https://github.com/{p["repository"]["nameWithOwner"]}) | [{md_safe(p["title"])}]({p["url"]}) | {p["createdAt"][:10]} |'
        for p in prs["nodes"][:5]
    ) or "| — | — | No recent pull requests found | — |"

    # Issues
    iss = u.get("issues", {"totalCount": 0, "nodes": []})
    iss_open = u.get("openIssues", {}).get("totalCount", sum(1 for i in iss["nodes"] if i["state"] == "OPEN"))
    iss_closed = u.get("closedIssues", {}).get("totalCount", sum(1 for i in iss["nodes"] if i["state"] == "CLOSED"))
    iss_recent_30d = count_recent(iss["nodes"], "createdAt", 30)
    iss_rows = "\n".join(
        f'| {state_badge(i["state"])} | [`{i["repository"]["nameWithOwner"]}`](https://github.com/{i["repository"]["nameWithOwner"]}) | [{md_safe(i["title"])}]({i["url"]}) | {i["createdAt"][:10]} |'
        for i in iss["nodes"][:5]
    ) or "| — | — | No recent issues opened | — |"

    # Commits
    all_recent_commits = collect_recent_commits(u, limit=None)
    commits_7d = count_recent(all_recent_commits, "date", 7)
    commits_30d = count_recent(all_recent_commits, "date", 30)
    commits = all_recent_commits[:6]
    commit_rows = "\n".join(
        f'| [`{c["repo"]}`]({c["repo_url"]}) | [{md_safe(c["msg"], 52)}]({c["url"]}) | [`{c["sha"]}`]({c["url"]}) | {c["date"]} |'
        for c in commits
    ) or "| — | No recent commits found | — | — |"

    # Repositories
    owned_count = u["repositories"]["totalCount"]
    forked_count = u.get("forkedRepos", {}).get("totalCount", 0)
    total_repos = owned_count + forked_count
    repos_active_7d = count_recent(u["recent"]["nodes"], "pushedAt", 7)
    repos_active_30d = count_recent(u["recent"]["nodes"], "pushedAt", 30)
    total_stars = sum(n["stargazerCount"] for n in u.get("stars", {}).get("nodes", []))
    total_forks = sum(n["forkCount"] for n in u.get("stars", {}).get("nodes", []))
    repo_rows = "\n".join(
        f'| [`{r["name"]}`]({r["url"]}) | {(r.get("primaryLanguage") or {}).get("name", "—")} | ⭐ {r["stargazerCount"]} · 🍴 {r["forkCount"]} | {md_safe(r.get("description") or "No description", 44)} | {r["pushedAt"][:10]} |'
        for r in u["recent"]["nodes"][:6]
    ) or "| — | — | — | No recent repositories | — |"

    return f"""<div align="center">

<img src="{raw('activity-filters.svg')}" alt="Activity Filters: Day, Week, Month, Year" width="100%"/>

### 🔢 Activity Summary (Numbers)

| Category | Total | Recent Activity |
|:---------|:-----:|:----------------|
| **🔀 Pull Requests** | **{prs["totalCount"]}** | **{pr_recent_30d}** in last 30d · **{cc["totalPullRequestContributions"]}** this year · 🟢 {pr_open} open · 🟣 {pr_merged} merged · 🔴 {pr_closed} closed |
| **🐛 Issues** | **{iss["totalCount"]}** | **{iss_recent_30d}** in last 30d · **{cc["totalIssueContributions"]}** this year · 🟢 {iss_open} open · 🔴 {iss_closed} closed |
| **📊 Contributions** | **{w365["total"]}** | **{d1["contributionCount"]}** today · **{w7["total"]}** (7d) · **{w30["total"]}** (30d) · 🔥 **{cur}d** streak |
| **💾 Commits** | **{cc["totalCommitContributions"]}** | **{commits_7d}** in last 7d · **{commits_30d}** in last 30d |
| **📦 Repositories** | **{total_repos}** | **{repos_active_7d}** active (7d) · **{repos_active_30d}** active (30d) · **{cc["totalRepositoryContributions"]}** created this year |

### 🎛️ Contributions — Activity & History (`Day` | `Week` | `Month` | `Year`)

| Timeframe | Contributions | Active Days | Daily Avg | Peak Day |
|:---------:|:-------------:|:-----------:|:---------:|:--------:|
| **📅 Day (Today)** | **{d1["contributionCount"]}** ({delta_txt} vs yesterday) | {1 if d1["contributionCount"] else 0} / 1 | {d1["contributionCount"]:.1f} | {d1["date"]} |
| **📆 Week (7d)** | **{w7["total"]}** | {w7["active"]} / {w7["len"]} | {w7["avg"]:.1f} | {w7["best"]["contributionCount"]} on {w7["best"]["date"]} |
| **🗓️ Month (30d)** | **{w30["total"]}** | {w30["active"]} / {w30["len"]} | {w30["avg"]:.1f} | {w30["best"]["contributionCount"]} on {w30["best"]["date"]} |
| **📈 Year (365d)** | **{w365["total"]}** | {w365["active"]} / {w365["len"]} | {w365["avg"]:.1f} | {w365["best"]["contributionCount"]} on {w365["best"]["date"]} |

</div>

<details>
<summary><b>📅 Day Filter — Today's Snapshot ({d1["date"]})</b></summary>

- **Today's Contributions:** `{d1["contributionCount"]}` (`{delta_txt}` vs `{d2["date"]}`: `{d2["contributionCount"]}`)
- **Current Streak:** `{cur}` days (Longest: `{longest}` days)

</details>

<details open>
<summary><b>📆 Week Filter — Last 7 Days Breakdown ({w7["total"]} contributions)</b></summary>

| Date | Contributions | Activity |
|:-----|:-------------:|:---------|
{week_rows}

</details>

<details>
<summary><b>🗓️ Month Filter — Last 30 Days Breakdown ({w30["total"]} contributions)</b></summary>

| Week Range | Contributions | Active Days |
|:-----------|:-------------:|:-----------:|
{month_rows}

</details>

<details>
<summary><b>📈 Year Filter — Annual Summary ({w365["total"]} contributions)</b></summary>

| Total Contributions | Commits | Pull Requests | Issues | Repos Created | Longest Streak |
|:-------------------:|:-------:|:-------------:|:------:|:-------------:|:--------------:|
| **{w365["total"]}** | **{cc["totalCommitContributions"]}** | **{cc["totalPullRequestContributions"]}** | **{cc["totalIssueContributions"]}** | **{cc["totalRepositoryContributions"]}** | **{longest} days** |

</details>

---

### 🔀 Pull Requests
| Total PRs | This Year | Recent (30d) | Open | Merged | Closed |
|:---------:|:---------:|:------------:|:----:|:------:|:------:|
| **{prs["totalCount"]}** | **{cc["totalPullRequestContributions"]}** | **{pr_recent_30d}** | **{pr_open}** | **{pr_merged}** | **{pr_closed}** |

| Status | Repository | Pull Request | Created |
|:------:|:-----------|:-------------|:-------:|
{pr_rows}

---

### 🐛 Issues
| Total Issues | This Year | Recent (30d) | Open | Closed |
|:------------:|:---------:|:------------:|:----:|:------:|
| **{iss["totalCount"]}** | **{cc["totalIssueContributions"]}** | **{iss_recent_30d}** | **{iss_open}** | **{iss_closed}** |

| Status | Repository | Issue | Created |
|:------:|:-----------|:------|:-------:|
{iss_rows}

---

### 💾 Commits
| Commits (This Year) | Recent (7d) | Recent (30d) |
|:-------------------:|:-----------:|:------------:|
| **{cc["totalCommitContributions"]}** | **{commits_7d}** | **{commits_30d}** |

| Repository | Commit Message | SHA | Date |
|:-----------|:---------------|:---:|:----:|
{commit_rows}

---

### 📦 Repositories
| Total Repos | Owned | Forked | Active (7d) | Active (30d) | Created (This Year) | Stars | Forks |
|:-----------:|:-----:|:------:|:-----------:|:------------:|:-------------------:|:-----:|:-----:|
| **{total_repos}** | **{owned_count}** | **{forked_count}** | **{repos_active_7d}** | **{repos_active_30d}** | **{cc["totalRepositoryContributions"]}** | **{total_stars}** | **{total_forks}** |

| Repository | Language | Stats | Description | Last Pushed |
|:-----------|:--------:|:-----:|:------------|:-----------:|
{repo_rows}

<sub>🤖 Auto-updated via GitHub GraphQL API: {NOW:%Y-%m-%d %H:%M} UTC</sub>"""

# ----------------------------------------------------------------------------- tech stack (from GitHub languages)
SLUG = {"Python": "python", "JavaScript": "javascript", "TypeScript": "typescript", "HTML": "html5", "CSS": "css3",
        "Jupyter Notebook": "jupyter", "Java": "openjdk", "C++": "cplusplus", "C": "c", "C#": "csharp",
        "Shell": "gnubash", "PowerShell": "powershell", "PLpgSQL": "postgresql", "TSQL": "microsoftsqlserver",
        "R": "r", "Go": "go", "PHP": "php", "Ruby": "ruby", "Rust": "rust", "Kotlin": "kotlin", "Swift": "swift",
        "Dart": "dart", "Vue": "vuedotjs", "SCSS": "sass", "Dockerfile": "docker", "MATLAB": "mathworks"}

def collect_langs(u):
    agg = {}
    for repo in u["langs"]["nodes"]:
        for e in repo["languages"]["edges"]:
            n = e["node"]["name"]
            a = agg.setdefault(n, {"name": n, "size": 0, "repos": 0, "color": e["node"]["color"] or "#E63946"})
            a["size"] += e["size"]; a["repos"] += 1
    return sorted(agg.values(), key=lambda a: -a["size"])

def badge(l):
    col = l["color"].lstrip("#")
    r, g, b = (int(col[i:i + 2], 16) for i in (0, 2, 4))
    logo_col = "black" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "white"
    label = quote(l["name"].replace("-", "--"), safe="")
    logo = f"&logo={SLUG[l['name']]}" if l["name"] in SLUG else ""
    return f"![{l['name']}](https://img.shields.io/badge/{label}-{col}?style=for-the-badge{logo}&logoColor={logo_col})"

def draw_techstack(langs):
    top = langs[:8]
    total = sum(l["size"] for l in langs) or 1
    W, T = 600, 6.0
    H = 76 + len(top) * 34
    o = svg_open(W, H)
    title(o, W, "Most used languages", "auto-detected from my public GitHub repos")
    mx = max(l["size"] for l in top) / total if top else 1
    for i, l in enumerate(top):
        y, share = 66 + i * 34, l["size"] / total
        w = max(4, share / mx * 340)
        s0, e0 = 0.3 + i * 0.2, 0.3 + i * 0.2 + 0.8
        o.append(f'<text x="24" y="{y+14}" font-family="{FONT}" font-size="13" fill="{TXT}">{escape(l["name"])}</text>')
        o.append(f'<rect x="170" y="{y}" width="340" height="20" rx="5" fill="#161b22"/>')
        o.append(f'<rect x="170" y="{y}" width="{w:.1f}" height="20" rx="5" fill="{l["color"]}">'
                 f'<animate attributeName="width" dur="{T}s" repeatCount="indefinite" keyTimes="0;{s0/T:.4f};{e0/T:.4f};1" values="0;0;{w:.1f};{w:.1f}"/></rect>')
        o.append(f'<text x="{W-24}" y="{y+14}" text-anchor="end" font-family="{FONT}" font-size="13" font-weight="700" fill="{RED}">{share*100:.1f}%</text>')
    o.append('</svg>')
    return "\n".join(o)

def banner_block(langs):
    top = [l["name"] for l in langs[:4]] or ["Python"]
    desc = quote("♟ " + " | ".join(top) + " ♟", safe="")
    banner = ("https://capsule-render.vercel.app/api?type=venom&color=0:0D1117,50:8B0000,100:E63946&height=220&section=header"
              f"&text=Md%20MatlooB%20Alam&fontSize=58&fontColor=FFFFFF&fontAlignY=40&desc={desc}&descAlignY=62&descSize=20&animation=fadeIn")
    lines = ["♟ Every Move Is Backed by Data", "Most Used Stack: " + " | ".join([l["name"] for l in langs[:5]]),
             "Turning Data into Decisions 🧠", "Think Like a Grandmaster, Analyze Like a Pro ♛"]
    typing = ("https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=22&pause=1000&color=E63946&center=true&vCenter=true&width=760&lines="
              + ";".join(quote_plus(x) for x in lines))
    return f'<img width="100%" src="{banner}"/>\n\n<img src="{typing}" alt="Typing SVG" />'

def tech_block(langs):
    total = sum(l["size"] for l in langs) or 1
    pieces = ["♚ King", "♛ Queen", "♜ Rook", "♝ Bishop", "♞ Knight", "♟ Pawn"]
    rows = "\n".join(f'| {pc} | **{l["name"]}** | {l["size"] / total * 100:.1f}% | {l["repos"]} |'
                     for pc, l in zip(pieces, langs))
    badges = "\n".join(badge(l) for l in langs[:12])
    return f"""<div align="center">

<img src="{raw('tech-stack.svg')}" alt="Most used languages" width="600"/>

| Piece | Language | Share of my code | Repos |
|:-----:|:---------|:----------------:|:-----:|
{rows}

{badges}

</div>

<sub>🤖 Auto-detected from my public repositories · updated {NOW:%Y-%m-%d %H:%M} UTC</sub>"""

# ----------------------------------------------------------------------------- README
def marker(name, kind):                      # built dynamically so this file never contains a full marker
    return "<!--" + name + ":" + kind + "-->"

def put_block(text, name, content):
    a, b = marker(name, "START"), marker(name, "END")
    i, j = text.find(a), text.find(b)
    if i < 0 or j < i:
        print(f"WARNING: markers for {name} not found in README"); return text
    return text[:i + len(a)] + "\n" + content + "\n" + text[j:]

def raw(name):
    return f"https://raw.githubusercontent.com/{USER}/{USER}/{BRANCH}/assets/{name}?v={int(NOW.timestamp())}"

def chess_block(u, total, cur, longest, days, idx, nxt):
    cc = u["contributionsCollection"]
    active = sum(1 for d in days if d["contributionCount"])
    best = max(days, key=lambda d: d["contributionCount"])
    rows = "\n".join(
        f'| {g}&#xFE0E; | {"**"+n+"**" if i == idx else n} | {lo}+ | '
        f'{"🔴 **Current**" if i == idx else ("✅ Cleared" if i < idx else ("⏳ Next" if i == idx + 1 else "🔒"))} |'
        for i, (lo, n, g) in enumerate(RANKS))
    if nxt:
        prog = f"https://img.shields.io/badge/{quote('Progress to ' + nxt[1])}-{total}%2F{nxt[0]}-E63946?style=for-the-badge&labelColor=0D1117"
        line = f"**{nxt[0] - total}** more contributions to reach **{nxt[1]} {nxt[2]}**"
    else:
        prog = "https://img.shields.io/badge/Max%20Rank-King-E63946?style=for-the-badge&labelColor=0D1117"
        line = "👑 Max rank reached"
    recent = "\n".join(f'- [`{r["name"]}`]({r["url"]}) · pushed {r["pushedAt"][:10]}' for r in u["recent"]["nodes"])
    return f"""<div align="center">

<img src="{raw('chess-board.svg')}" alt="Contribution chess board" width="476"/>

![Progress]({prog})

{line}

| Piece | Rank | Contributions | Status |
|:-----:|:-----|:-------------:|:------:|
{rows}

| 🔥 Current streak | 🏆 Longest streak | 📅 Active days | ⭐ Best day |
|:-:|:-:|:-:|:-:|
| **{cur}** days | **{longest}** days | **{active}** / {len(days)} | **{best["contributionCount"]}** on {best["date"]} |

| 📊 Contributions | 💾 Commits | 🔀 Pull requests | 🐛 Issues | 📦 Repos created |
|:-:|:-:|:-:|:-:|:-:|
| **{total}** | **{cc["totalCommitContributions"]}** | **{cc["totalPullRequestContributions"]}** | **{cc["totalIssueContributions"]}** | **{cc["totalRepositoryContributions"]}** |

</div>

**🚀 Latest pushes**

{recent}

<sub>🤖 Auto-updated: {NOW:%Y-%m-%d %H:%M} UTC</sub>"""

def pacman_block():
    return f"""<div align="center">

<img src="{raw('pacman-contribution.svg')}" alt="Pac-Man eating my contribution graph" width="100%"/>

### 📊 Statistics Graphs

<img src="{raw('stats-monthly.svg')}" alt="Monthly contributions (animated)" width="49%"/>
<img src="{raw('stats-weekday.svg')}" alt="Contributions by weekday (static)" width="49%"/>

<img src="{raw('stats-weekly.svg')}" alt="Weekly contributions (animated)" width="100%"/>

</div>"""

def code_block():
    src = open(os.path.abspath(__file__), encoding="utf-8").read()
    fence = "`" * 3
    return (f"<details>\n<summary><b>🐍 Click to view the full Python code (chess + Pac-Man + stats engine)</b></summary>\n\n"
            f"{fence}python\n{src}\n{fence}\n\n</details>")

# ----------------------------------------------------------------------------- main
def main():
    u = demo() if "--demo" in sys.argv else fetch()
    cal = u["contributionsCollection"]["contributionCalendar"]
    weeks = [w for w in cal["weeks"] if w["contributionDays"]]
    days = [d for w in weeks for d in w["contributionDays"]]
    total = cal["totalContributions"]
    cur, longest = streaks(days)
    idx, nxt = rank_info(total)
    langs = collect_langs(u)

    assets = os.path.join(ROOT, "assets")
    os.makedirs(assets, exist_ok=True)
    files = {"chess-board.svg": draw_chess(days[-64:], total, cur, longest, RANKS[idx]),
             "pacman-contribution.svg": draw_pacman(weeks, total, cur),
             "stats-monthly.svg": draw_monthly(days),
             "stats-weekday.svg": draw_weekday(days),
             "stats-weekly.svg": draw_weekly(weeks),
             "tech-stack.svg": draw_techstack(langs),
             "activity-filters.svg": draw_activity_filters(days, u["contributionsCollection"])}
    for name, svg in files.items():
        with open(os.path.join(assets, name), "w", encoding="utf-8") as f:
            f.write(svg)

    path = os.path.join(ROOT, "README.md")
    with open(path, encoding="utf-8") as f:
        s = f.read()
    s = put_block(s, "BANNER", banner_block(langs))
    s = put_block(s, "ACTIVITY_DASHBOARD", activity_dashboard_block(u, days, cur, longest))
    s = put_block(s, "TECH_STACK", tech_block(langs))
    s = re.sub(r"(?m)^Arsenal\s*:.*$", "Arsenal   : " + " | ".join(l["name"] for l in langs[:4]), s)
    s = put_block(s, "CHESS_STATS", chess_block(u, total, cur, longest, days, idx, nxt))
    s = put_block(s, "PACMAN_STATS", pacman_block())
    s = put_block(s, "PYTHON_CODE", code_block())
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    print(f"updated: {total} contributions, streak {cur}/{longest}, rank {RANKS[idx][1]}, top stack: {[l['name'] for l in langs[:4]]}")

if __name__ == "__main__":
    main()

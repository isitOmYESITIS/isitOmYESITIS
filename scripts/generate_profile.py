#!/usr/bin/env python3
"""
Monochrome Fluid Hybrid Profile SVG Generator for Om Makwana (@isitOmYESITIS).
Pure Python stdlib (zero pip dependencies).
Fetches strictly PUBLIC data from GitHub REST API and LeetCode GraphQL API,
falls back gracefully to assets/cache.json on transient errors, and never
touches private repositories.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
CACHE_PATH = ASSETS / "cache.json"

PRIMARY_USER = "isitOmYESITIS"
BACKUP_USER = "Omkmakwana-SUPPORT"
LEETCODE_USER = "Om_Makwana"

# Pure Monochrome Palette (Obsidian -> Zinc -> Silver -> White)
BG = "#09090b"
SURFACE = "#0f0f12"
SURFACE_ALT = "#141418"
BORDER = "#27272a"
BORDER_HI = "#3f3f46"
WHITE = "#ffffff"
TEXT = "#f4f4f5"
SILVER = "#d4d4d8"
ASH = "#a1a1aa"
GRAY = "#71717a"
SLATE = "#52525b"
CHARCOAL = "#27272a"
DARK_TILE = "#151519"

MONO = "'JetBrains Mono','Fira Code','SF Mono','Cascadia Code','Consolas',ui-monospace,monospace"
SANS = "'Inter','Segoe UI','Helvetica Neue',Arial,system-ui,sans-serif"


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def http_json(url: str, *, method: str = "GET", payload: dict | None = None, headers: dict | None = None) -> Any:
    req_headers = {"User-Agent": "isitOmYESITIS-mono-profile/1.0", "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if data is not None:
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def gh_headers() -> dict[str, str]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    h = {"Accept": "application/vnd.github+json"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def load_cache() -> dict[str, Any]:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "updated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "leetcode": {
            "username": LEETCODE_USER,
            "streak": 193,
            "total_active_days": 196,
            "ranking": 803583,
            "solved_all": 222,
            "solved_easy": 59,
            "solved_medium": 110,
            "solved_hard": 53,
            "total_easy": 983,
            "total_medium": 2168,
            "total_hard": 1006,
            "calendar": {},
        },
        "github": {
            "repo_stars": {
                "HellDive": 3,
                "C.O.N.D.U.I.T": 1,
                "Lenovo-LOQ-15IRX9-EFI": 4,
                "HHGoa-Builder-ID": 0,
            },
            "public_repos": 42,
            "followers": 8,
        },
    }


def fetch_leetcode(fallback: dict[str, Any]) -> dict[str, Any]:
    query = """
    query getProfile($username: String!) {
      allQuestionsCount {
        difficulty
        count
      }
      matchedUser(username: $username) {
        username
        submitStats: submitStatsGlobal {
          acSubmissionNum {
            difficulty
            count
          }
        }
        userCalendar {
          streak
          totalActiveDays
          submissionCalendar
        }
        profile {
          ranking
        }
      }
    }
    """
    try:
        res = http_json(
            "https://leetcode.com/graphql",
            method="POST",
            payload={"query": query, "variables": {"username": LEETCODE_USER}},
        )
        data = res.get("data", {})
        user = data.get("matchedUser")
        if not user:
            return fallback

        ac = {row["difficulty"]: int(row["count"]) for row in user["submitStats"]["acSubmissionNum"]}
        totals = {row["difficulty"]: int(row["count"]) for row in data.get("allQuestionsCount", [])}
        cal_obj = user.get("userCalendar") or {}
        raw_cal = cal_obj.get("submissionCalendar") or "{}"
        calendar = json.loads(raw_cal) if isinstance(raw_cal, str) else raw_cal
        calendar = {str(k): int(v) for k, v in calendar.items()}

        return {
            "username": user.get("username", LEETCODE_USER),
            "streak": int(cal_obj.get("streak", fallback["streak"])),
            "total_active_days": int(cal_obj.get("totalActiveDays", fallback["total_active_days"])),
            "ranking": int((user.get("profile") or {}).get("ranking", fallback["ranking"])),
            "solved_all": ac.get("All", fallback["solved_all"]),
            "solved_easy": ac.get("Easy", fallback["solved_easy"]),
            "solved_medium": ac.get("Medium", fallback["solved_medium"]),
            "solved_hard": ac.get("Hard", fallback["solved_hard"]),
            "total_easy": max(totals.get("Easy", fallback.get("total_easy", 983)), 1),
            "total_medium": max(totals.get("Medium", fallback.get("total_medium", 2168)), 1),
            "total_hard": max(totals.get("Hard", fallback.get("total_hard", 1006)), 1),
            "calendar": calendar,
        }
    except Exception as exc:
        print(f"[warn] LeetCode fetch failed, using cache: {exc}")
        return fallback


def fetch_github(fallback: dict[str, Any]) -> dict[str, Any]:
    headers = gh_headers()
    try:
        u1 = http_json(f"https://api.github.com/users/{PRIMARY_USER}", headers=headers)
        u2 = http_json(f"https://api.github.com/users/{BACKUP_USER}", headers=headers)
        r1 = http_json(f"https://api.github.com/users/{PRIMARY_USER}/repos?per_page=100", headers=headers)
        r2 = http_json(f"https://api.github.com/users/{BACKUP_USER}/repos?per_page=100", headers=headers)
        repo_stars = dict(fallback.get("repo_stars", {}))
        for r in r1 + r2:
            if not r.get("fork") and not r.get("private"):
                repo_stars[r["name"]] = int(r.get("stargazers_count", 0))
        return {
            "repo_stars": repo_stars,
            "public_repos": int(u1.get("public_repos", 0)) + int(u2.get("public_repos", 0)),
            "followers": int(u1.get("followers", 0)) + int(u2.get("followers", 0)),
        }
    except Exception as exc:
        print(f"[warn] GitHub fetch failed, using cache: {exc}")
        return fallback


def compute_current_streak(calendar: dict[str, int], fallback_streak: int) -> int:
    if not calendar:
        return fallback_streak
    active_dates = set()
    for ts_str, count in calendar.items():
        if count > 0:
            active_dates.add(dt.datetime.fromtimestamp(int(ts_str), tz=dt.timezone.utc).date())
    if not active_dates:
        return fallback_streak
    latest = max(active_dates)
    today = dt.datetime.now(dt.timezone.utc).date()
    if (today - latest).days > 1:
        return 0
    streak = 0
    cur = latest
    while cur in active_dates:
        streak += 1
        cur -= dt.timedelta(days=1)
    return streak


def seamless_wave_path(period: int, y_base: float, amp: float, bottom_y: float, phase: float = 0.0) -> str:
    """Build a 2-period seamless horizontal wave polygon from x=0 to x=2*period."""
    pts = []
    steps = 64
    total_w = period * 2
    for i in range(steps + 1):
        x = total_w * i / steps
        y = y_base + amp * math.sin((2 * math.pi * x / period) + phase) + (amp * 0.28) * math.sin((4 * math.pi * x / period) + phase * 1.4)
        pts.append(f"{x:.1f},{y:.1f}")
    return f"M 0,{bottom_y} L " + " L ".join(pts) + f" L {total_w},{bottom_y} Z"


def render_hero_banner() -> str:
    w, h = 1200, 290
    w1 = seamless_wave_path(1200, 206, 22, h, phase=0.2)
    w2 = seamless_wave_path(1200, 226, 18, h, phase=2.1)
    w3 = seamless_wave_path(1200, 248, 13, h, phase=4.0)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Om Makwana — AI Engineer">
  <defs>
    <linearGradient id="hbBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#09090b"/>
      <stop offset="50%" stop-color="#111114"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
    <radialGradient id="topGlow" cx="50%" cy="18%" r="58%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.14"/>
      <stop offset="55%" stop-color="#a1a1aa" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="#09090b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sheenGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.075"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="titleGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#d4d4d8"/>
      <stop offset="50%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#d4d4d8"/>
    </linearGradient>
    <linearGradient id="wave1" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#27272a" stop-opacity="0.03"/>
    </linearGradient>
    <linearGradient id="wave2" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#d4d4d8" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#18181b" stop-opacity="0.06"/>
    </linearGradient>
    <linearGradient id="wave3" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#71717a" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#09090b" stop-opacity="0.88"/>
    </linearGradient>
    <linearGradient id="dividerGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#f4f4f5" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <filter id="softBlur" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="16"/>
    </filter>
    <clipPath id="hbClip">
      <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="18"/>
    </clipPath>
  </defs>

  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes driftSlow {{ from {{ transform: translateX(0px); }} to {{ transform: translateX(-1200px); }} }}
    @keyframes driftMed  {{ from {{ transform: translateX(-1200px); }} to {{ transform: translateX(0px); }} }}
    @keyframes driftFast {{ from {{ transform: translateX(0px); }} to {{ transform: translateX(-1200px); }} }}
    @keyframes sheen {{ 0% {{ transform: translateX(-320px); opacity: 0; }} 35% {{ opacity: 1; }} 100% {{ transform: translateX(1320px); opacity: 0; }} }}
    @keyframes orbFloat1 {{ 0%, 100% {{ transform: translate(0px, 0px); }} 50% {{ transform: translate(34px, -18px); }} }}
    @keyframes orbFloat2 {{ 0%, 100% {{ transform: translate(0px, 0px); }} 50% {{ transform: translate(-28px, 16px); }} }}
    @keyframes pulseDot {{ 0%, 100% {{ opacity: 1; r: 3.4; }} 50% {{ opacity: 0.35; r: 5.5; }} }}
    @keyframes moteUp {{ 0% {{ transform: translateY(0px); opacity: 0; }} 25% {{ opacity: 0.65; }} 80% {{ opacity: 0.35; }} 100% {{ transform: translateY(-130px); opacity: 0; }} }}
    @keyframes curBlink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    @keyframes phrase1 {{ 0%, 30% {{ opacity: 1; }} 34%, 96% {{ opacity: 0; }} 100% {{ opacity: 1; }} }}
    @keyframes phrase2 {{ 0%, 30% {{ opacity: 0; }} 34%, 63% {{ opacity: 1; }} 67%, 100% {{ opacity: 0; }} }}
    @keyframes phrase3 {{ 0%, 63% {{ opacity: 0; }} 67%, 96% {{ opacity: 1; }} 100% {{ opacity: 0; }} }}

    .w1 {{ animation: driftSlow 26s linear infinite; }}
    .w2 {{ animation: driftMed 19s linear infinite; }}
    .w3 {{ animation: driftFast 13s linear infinite; }}
    .sheen {{ animation: sheen 8s ease-in-out infinite; }}
    .orb1 {{ animation: orbFloat1 11s ease-in-out infinite; }}
    .orb2 {{ animation: orbFloat2 13s ease-in-out infinite; }}
    .pdot {{ animation: pulseDot 2.2s ease-in-out infinite; }}
    .cur {{ animation: curBlink 1.1s steps(1) infinite; }}
    .m1 {{ animation: moteUp 7s ease-in-out infinite; }}
    .m2 {{ animation: moteUp 9s ease-in-out 2s infinite; }}
    .m3 {{ animation: moteUp 8s ease-in-out 4s infinite; }}
    .m4 {{ animation: moteUp 10s ease-in-out 1s infinite; }}
    .m5 {{ animation: moteUp 7.5s ease-in-out 3.2s infinite; }}
    .ph1 {{ animation: phrase1 9s ease-in-out infinite; }}
    .ph2 {{ animation: phrase2 9s ease-in-out infinite; }}
    .ph3 {{ animation: phrase3 9s ease-in-out infinite; }}
  </style>

  <g clip-path="url(#hbClip)">
    <rect width="{w}" height="{h}" fill="url(#hbBg)"/>
    <rect width="{w}" height="{h}" fill="url(#topGlow)"/>

    <!-- Soft fluid monochrome aurora orbs -->
    <ellipse class="orb1" cx="260" cy="86" rx="190" ry="95" fill="#ffffff" fill-opacity="0.06" filter="url(#softBlur)"/>
    <ellipse class="orb2" cx="940" cy="118" rx="210" ry="100" fill="#d4d4d8" fill-opacity="0.05" filter="url(#softBlur)"/>

    <!-- Subtle diagonal sheen sweep -->
    <polygon class="sheen" points="0,0 180,0 80,{h} -100,{h}" fill="url(#sheenGrad)"/>

    <!-- Floating micro motes -->
    <circle class="m1" cx="170" cy="210" r="1.6" fill="#e4e4e7"/>
    <circle class="m2" cx="350" cy="228" r="1.3" fill="#a1a1aa"/>
    <circle class="m3" cx="820" cy="218" r="1.7" fill="#f4f4f5"/>
    <circle class="m4" cx="1010" cy="230" r="1.4" fill="#a1a1aa"/>
    <circle class="m5" cx="620" cy="238" r="1.2" fill="#d4d4d8"/>

    <!-- Layered fluid monochrome sine waves -->
    <path class="w1" d="{w1}" fill="url(#wave1)"/>
    <path class="w2" d="{w2}" fill="url(#wave2)"/>
    <path class="w3" d="{w3}" fill="url(#wave3)"/>

    <!-- Open to internships pill -->
    <rect x="444" y="34" width="312" height="26" rx="13" fill="#141418" fill-opacity="0.88" stroke="#3f3f46" stroke-width="1"/>
    <circle class="pdot" cx="464" cy="47" r="3.4" fill="{WHITE}"/>
    <text x="478" y="51" class="mono" font-size="10.4" font-weight="600" letter-spacing="1.2" fill="{SILVER}">OPEN TO REMOTE / WFH INTERNSHIPS</text>

    <!-- Main centered display title -->
    <text x="600" y="128" text-anchor="middle" class="sans" font-size="60" font-weight="800" letter-spacing="-1.2" fill="url(#titleGrad)">Om Makwana</text>

    <!-- Subtle hairline shimmer divider -->
    <rect x="380" y="142" width="440" height="1.2" rx="1" fill="url(#dividerGrad)"/>

    <!-- Role subtitle -->
    <text x="600" y="170" text-anchor="middle" class="sans" font-size="18.5" font-weight="400" letter-spacing="0.4" fill="{SILVER}">AI Engineer  ·  CS Student (AI)  ·  Year 3 / Semester 6</text>

    <!-- Cross-fading rotating subtitle phrases -->
    <g class="mono" font-size="12.5" letter-spacing="0.9" fill="{ASH}">
      <text class="ph1" x="600" y="202" text-anchor="middle">&gt; Building privacy-first Rust agents &amp; autonomous AI systems<tspan class="cur" fill="{WHITE}"> ▌</tspan></text>
      <text class="ph2" x="600" y="202" text-anchor="middle">&gt; Cross-model LLM orchestration · PyTorch · FastAPI<tspan class="cur" fill="{WHITE}"> ▌</tspan></text>
      <text class="ph3" x="600" y="202" text-anchor="middle">&gt; Vadodara, India · 193-day LeetCode peak streak · @isitOmYESITIS<tspan class="cur" fill="{WHITE}"> ▌</tspan></text>
    </g>

    <!-- Bottom micro metadata inside wave -->
    <text x="600" y="268" text-anchor="middle" class="mono" font-size="10.2" letter-spacing="1.6" fill="{ASH}">ISITOMYESITIS  ·  VADODARA, GUJARAT, IN  ·  HES ALL THAT !!!</text>
  </g>

  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="18" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
"""


def render_tech_stack() -> str:
    w, h = 1200, 268
    groups = [
        ("AI & BACKEND", ["Python", "PyTorch", "LLMs", "FastAPI", "Pydantic", "Multi-Agent", "Uvicorn"]),
        ("SYSTEMS & NATIVE", ["Rust", "C", "Tauri v2", "OpenCore", "ASL", "Linux", "Docker", "Git"]),
        ("WEB & FULL-STACK", ["TypeScript", "JavaScript", "SolidJS", "React", "MERN", "MEAN", "Java", "HTML5", "CSS3"]),
        ("DATA & TOOLING", ["SQL", "PostgreSQL", "MySQL", "MongoDB", "SQLite", "Tailwind", "Vite", "Vercel"]),
    ]

    rows_svg = []
    y = 54
    for label, items in groups:
        # Left category label
        rows_svg.append(
            f'<text x="34" y="{y + 20}" class="mono" font-size="10.2" font-weight="700" letter-spacing="1.4" fill="{ASH}">{esc(label)}</text>'
        )
        px = 216
        for item in items:
            pw = max(56, len(item) * 7.6 + 26)
            rows_svg.append(
                f'<rect x="{px:.1f}" y="{y}" width="{pw:.1f}" height="30" rx="7" fill="{SURFACE_ALT}" stroke="{BORDER}" stroke-width="1"/>'
                f'<circle cx="{px + 12:.1f}" cy="{y + 15}" r="2.3" fill="{SILVER}" fill-opacity="0.75"/>'
                f'<text x="{px + pw / 2 + 4:.1f}" y="{y + 19}" text-anchor="middle" class="mono" font-size="10.8" font-weight="600" fill="{TEXT}">{esc(item)}</text>'
            )
            px += pw + 8
        if y < 200:
            rows_svg.append(f'<line x1="34" y1="{y + 42}" x2="{w - 34}" y2="{y + 42}" stroke="#1c1c20" stroke-width="1"/>')
        y += 52

    total_tech = sum(len(g[1]) for g in groups)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Tech Stack">
  <defs>
    <linearGradient id="tsBg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#111114"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
    <linearGradient id="tsShimmer" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="tsClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14"/></clipPath>
  </defs>
  <style>
    .mono {{ font-family: {MONO}; }}
    @keyframes tsSweep {{ 0% {{ transform: translateX(-280px); }} 100% {{ transform: translateX(1320px); }} }}
    .sweep {{ animation: tsSweep 9s ease-in-out infinite; }}
  </style>
  <g clip-path="url(#tsClip)">
    <rect width="{w}" height="{h}" fill="url(#tsBg)"/>
    <rect class="sweep" x="0" y="0" width="220" height="{h}" fill="url(#tsShimmer)"/>
    <line x1="0" y1="38" x2="{w}" y2="38" stroke="#1f1f23" stroke-width="1"/>
    <text x="34" y="24" class="mono" font-size="10.8" font-weight="700" letter-spacing="1.6" fill="{TEXT}">TECH STACK</text>
    <text x="{w - 34}" y="24" text-anchor="end" class="mono" font-size="10" letter-spacing="1.1" fill="{GRAY}">{total_tech} TECHNOLOGIES  ·  MONOCHROME EDITION</text>
    {"".join(rows_svg)}
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
"""


def render_leetcode_streak(data: dict[str, Any]) -> str:
    lc = data["leetcode"]
    streak = lc["streak"]
    active_days = lc["total_active_days"]
    ranking = lc["ranking"]
    solved = lc["solved_all"]
    easy = lc["solved_easy"]
    med = lc["solved_medium"]
    hard = lc["solved_hard"]
    t_easy = lc.get("total_easy", 983)
    t_med = lc.get("total_medium", 2168)
    t_hard = lc.get("total_hard", 1006)
    calendar: dict[str, int] = lc.get("calendar") or {}
    total_subs = sum(int(v) for v in calendar.values()) if calendar else solved
    cur_streak = compute_current_streak(calendar, streak)

    w, h = 1200, 412

    # Monochrome circular streak ring
    r = 62
    circ = 2 * math.pi * r
    pct = min(1.0, max(0.05, streak / 365.0))
    dash = circ * pct
    angle = -math.pi / 2 + 2 * math.pi * pct
    cx_r, cy_r = 152, 134
    tip_x = cx_r + r * math.cos(angle)
    tip_y = cy_r + r * math.sin(angle)

    def bar(label: str, count: int, total: int, shade: str, y_pos: int) -> str:
        bw = 420
        fw = max(8.0, min(bw, bw * count / max(total, 1)))
        pct_v = count / max(total, 1) * 100.0
        return (
            f'<text x="394" y="{y_pos}" class="mono" font-size="10.8" font-weight="700" letter-spacing="1.2" fill="{shade}">{label}</text>'
            f'<text x="814" y="{y_pos}" text-anchor="end" class="mono" font-size="11.5" fill="{TEXT}"><tspan font-weight="700" fill="{shade}">{count}</tspan><tspan fill="{GRAY}"> / {total}  ({pct_v:.1f}%)</tspan></text>'
            f'<rect x="394" y="{y_pos + 8}" width="{bw}" height="9" rx="4.5" fill="#1b1b20"/>'
            f'<rect x="394" y="{y_pos + 8}" width="{fw:.1f}" height="9" rx="4.5" fill="{shade}"/>'
        )

    # 52-week monochrome heatmap
    date_counts: dict[dt.date, int] = {}
    for ts_str, cnt in calendar.items():
        d = dt.datetime.fromtimestamp(int(ts_str), tz=dt.timezone.utc).date()
        date_counts[d] = date_counts.get(d, 0) + int(cnt)

    today = dt.datetime.now(dt.timezone.utc).date()
    end_date = today + dt.timedelta(days=(5 - today.weekday()) % 7)
    start_date = end_date - dt.timedelta(days=53 * 7 - 1)

    cell = 14
    gap = 4.5
    gx0 = 132
    gy0 = 248
    cells = []
    months = []
    seen_m: set[tuple[int, int]] = set()
    last_col = -99
    m_names = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

    for col in range(53):
        cd = start_date + dt.timedelta(days=col * 7)
        key = (cd.year, cd.month)
        if key not in seen_m and col < 51 and (col - last_col) >= 3:
            seen_m.add(key)
            last_col = col
            months.append(f'<text x="{gx0 + col * (cell + gap):.1f}" y="{gy0 - 9}" class="mono" font-size="9" fill="{GRAY}">{m_names[cd.month]}</text>')
        for row in range(7):
            d = start_date + dt.timedelta(days=col * 7 + row)
            if d > today:
                continue
            cnt = date_counts.get(d, 0)
            if cnt == 0:
                fill = DARK_TILE
            elif cnt == 1:
                fill = "#3f3f46"
            elif cnt <= 3:
                fill = "#71717a"
            elif cnt <= 7:
                fill = "#d4d4d8"
            else:
                fill = WHITE
            rx = gx0 + col * (cell + gap)
            ry = gy0 + row * (cell + gap)
            cells.append(f'<rect x="{rx:.1f}" y="{ry:.1f}" width="{cell}" height="{cell}" rx="3" fill="{fill}"><title>{d.isoformat()}: {cnt} submission(s)</title></rect>')

    days_lbl = [
        f'<text x="{gx0 - 10}" y="{gy0 + r_i * (cell + gap) + 10.5:.1f}" text-anchor="end" class="mono" font-size="8.5" fill="{GRAY}">{lbl}</text>'
        for r_i, lbl in [(1, "MON"), (3, "WED"), (5, "FRI")]
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="LeetCode Streak — {streak} Days">
  <defs>
    <linearGradient id="lcBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#111114"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
    <linearGradient id="ringGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#71717a"/>
    </linearGradient>
    <linearGradient id="lcSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.045"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <filter id="whiteGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3.5" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="lcClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  </defs>
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes ringBreathe {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.6; }} }}
    @keyframes sheenSlide {{ 0% {{ transform: translateX(-300px); }} 100% {{ transform: translateX(1300px); }} }}
    .ring {{ animation: ringBreathe 3.2s ease-in-out infinite; }}
    .sheen {{ animation: sheenSlide 10s ease-in-out infinite; }}
  </style>

  <g clip-path="url(#lcClip)">
    <rect width="{w}" height="{h}" fill="url(#lcBg)"/>
    <rect class="sheen" x="0" y="0" width="240" height="{h}" fill="url(#lcSheen)"/>

    <!-- Header bar -->
    <rect x="0" y="0" width="{w}" height="40" fill="#141418"/>
    <line x1="0" y1="40" x2="{w}" y2="40" stroke="{BORDER}" stroke-width="1"/>
    <circle cx="28" cy="20" r="3.5" fill="{WHITE}"/>
    <text x="42" y="24" class="mono" font-size="11.2" font-weight="700" letter-spacing="1.4" fill="{TEXT}">LEETCODE STREAK  <tspan fill="{SLATE}">//</tspan>  <tspan fill="{SILVER}">u/{esc(lc["username"])}</tspan></text>
    <text x="{w - 28}" y="24" text-anchor="end" class="mono" font-size="10.2" fill="{ASH}">RANK <tspan fill="{WHITE}" font-weight="700">#{ranking:,}</tspan>  ·  AUTO-UPDATED VIA GRAPHQL</text>

    <!-- Orbital streak ring -->
    <circle cx="{cx_r}" cy="{cy_r}" r="{r}" fill="none" stroke="#1f1f24" stroke-width="10"/>
    <circle class="ring" cx="{cx_r}" cy="{cy_r}" r="{r}" fill="none" stroke="url(#ringGrad)" stroke-width="10" stroke-linecap="round"
            stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 {cx_r} {cy_r})" filter="url(#whiteGlow)"/>
    <circle cx="{tip_x:.2f}" cy="{tip_y:.2f}" r="5" fill="{WHITE}" filter="url(#whiteGlow)"/>
    <text x="{cx_r}" y="{cy_r - 16}" text-anchor="middle" class="mono" font-size="9.5" letter-spacing="1.4" fill="{ASH}">MAX STREAK</text>
    <text x="{cx_r}" y="{cy_r + 20}" text-anchor="middle" class="sans" font-size="42" font-weight="800" fill="{WHITE}">{streak}</text>
    <text x="{cx_r}" y="{cy_r + 36}" text-anchor="middle" class="mono" font-size="9.5" letter-spacing="1.5" fill="{GRAY}">DAYS</text>

    <rect x="66" y="204" width="172" height="22" rx="5" fill="#18181b" stroke="{BORDER_HI}" stroke-width="1"/>
    <text x="152" y="219" text-anchor="middle" class="mono" font-size="9.8" fill="{SILVER}">● {active_days} ACTIVE DAYS</text>

    <line x1="258" y1="58" x2="258" y2="216" stroke="{BORDER}" stroke-width="1"/>

    <!-- Solved count -->
    <text x="326" y="90" text-anchor="middle" class="mono" font-size="10" letter-spacing="1.3" fill="{GRAY}">SOLVED</text>
    <text x="326" y="146" text-anchor="middle" class="sans" font-size="52" font-weight="800" fill="{WHITE}">{solved}</text>
    <text x="326" y="168" text-anchor="middle" class="mono" font-size="10" fill="{ASH}">/{t_easy + t_med + t_hard:,} TOTAL</text>
    <rect x="278" y="182" width="96" height="23" rx="5" fill="#18181b" stroke="{BORDER_HI}" stroke-width="1"/>
    <text x="326" y="197" text-anchor="middle" class="mono" font-size="9.6" fill="{SILVER}">{(hard / max(solved, 1) * 100):.1f}% HARD</text>

    <!-- Monochrome tiered difficulty bars -->
    {bar("EASY", easy, t_easy, "#d4d4d8", 78)}
    {bar("MEDIUM", med, t_med, "#a1a1aa", 130)}
    {bar("HARD", hard, t_hard, "#ffffff", 182)}

    <!-- Stats summary box -->
    <g transform="translate(850, 58)">
      <rect x="0" y="0" width="320" height="156" rx="10" fill="#141418" stroke="{BORDER}" stroke-width="1"/>
      <text x="18" y="25" class="mono" font-size="9.8" letter-spacing="1.3" fill="{SILVER}">STREAK SUMMARY</text>
      <line x1="18" y1="34" x2="302" y2="34" stroke="{BORDER}" stroke-width="1"/>

      <text x="18" y="60" class="mono" font-size="10.4" fill="{GRAY}">CURRENT STREAK</text>
      <text x="302" y="60" text-anchor="end" class="mono" font-size="12" font-weight="700" fill="{WHITE}">{cur_streak} {"DAY" if cur_streak == 1 else "DAYS"}</text>

      <text x="18" y="88" class="mono" font-size="10.4" fill="{GRAY}">PEAK STREAK</text>
      <text x="302" y="88" text-anchor="end" class="mono" font-size="12" font-weight="700" fill="{SILVER}">{streak} {"DAY" if streak == 1 else "DAYS"}</text>

      <text x="18" y="116" class="mono" font-size="10.4" fill="{GRAY}">SUBMISSIONS</text>
      <text x="302" y="116" text-anchor="end" class="mono" font-size="12" font-weight="700" fill="{SILVER}">{total_subs:,}</text>

      <text x="18" y="144" class="mono" font-size="10.4" fill="{GRAY}">MED + HARD SHARE</text>
      <text x="302" y="144" text-anchor="end" class="mono" font-size="12" font-weight="700" fill="{WHITE}">{((med + hard) / max(solved, 1) * 100):.1f}%</text>
    </g>

    <!-- Heatmap -->
    <line x1="28" y1="226" x2="{w - 28}" y2="226" stroke="#1f1f23" stroke-width="1"/>
    <text x="28" y="294" class="mono" font-size="9.5" letter-spacing="1.2" fill="{ASH}">52-WEEK</text>
    <text x="28" y="309" class="mono" font-size="9.5" letter-spacing="1.2" fill="{WHITE}">HEATMAP</text>
    {"".join(months)}
    {"".join(days_lbl)}
    {"".join(cells)}

    <!-- Footer legend (clean gap below squares) -->
    <g transform="translate(1038, 386)">
      <text x="-8" y="10" text-anchor="end" class="mono" font-size="8.5" fill="{GRAY}">LESS</text>
      <rect x="0" y="1" width="11" height="11" rx="2" fill="{DARK_TILE}"/>
      <rect x="14" y="1" width="11" height="11" rx="2" fill="#3f3f46"/>
      <rect x="28" y="1" width="11" height="11" rx="2" fill="#71717a"/>
      <rect x="42" y="1" width="11" height="11" rx="2" fill="#d4d4d8"/>
      <rect x="56" y="1" width="11" height="11" rx="2" fill="{WHITE}"/>
      <text x="74" y="10" class="mono" font-size="8.5" fill="{GRAY}">MORE</text>
    </g>
    <text x="132" y="396" class="mono" font-size="9" fill="{GRAY}">UPDATED: {esc(data["updated_utc"])}  ·  SOURCE: leetcode.com/graphql</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
"""


def render_connect_button(label: str, icon_svg: str, width: int = 160) -> str:
    h = 44
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h}" viewBox="0 0 {width} {h}" role="img" aria-label="{esc(label)}">
  <defs>
    <linearGradient id="btnBg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#18181b"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
  </defs>
  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{h - 1.5}" rx="10" fill="url(#btnBg)" stroke="{BORDER_HI}" stroke-width="1"/>
  <g transform="translate(18, 13)" color="{WHITE}">{icon_svg}</g>
  <text x="46" y="26.5" font-family="{MONO}" font-size="11.2" font-weight="600" letter-spacing="1" fill="{TEXT}">{esc(label)}</text>
  <path d="M{width - 16},17 L{width - 11},22 L{width - 16},27" fill="none" stroke="{GRAY}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def render_connect_buttons() -> dict[str, str]:
    icons = {
        "btn-email.svg": (
            "EMAIL",
            '<rect x="1" y="3" width="16" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M1.5 4.5 L9 10 L16.5 4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>',
        ),
        "btn-linkedin.svg": (
            "LINKEDIN",
            '<rect x="1.5" y="1.5" width="15" height="15" rx="3" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="5.5" cy="5.8" r="1.2" fill="currentColor"/><path d="M5.5 8.5 V13 M9 13 V8.5 M9 10.5 C9 8.6 12.8 8.6 12.8 10.6 V13" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
        ),
        "btn-leetcode.svg": (
            "LEETCODE",
            '<path d="M11.5 2 L5 9 L11.5 16 M8.5 9 H15.5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
        ),
        "btn-x.svg": (
            "X / TWIT",
            '<path d="M3 2.5 L15 15.5 M15 2.5 L3 15.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
        ),
        "btn-instagram.svg": (
            "INSTA",
            '<rect x="2" y="2" width="14" height="14" rx="4" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="9" cy="9" r="3.2" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="13" cy="5" r="0.9" fill="currentColor"/>',
        ),
        "btn-discord.svg": (
            "DISCORD",
            '<path d="M3.5 5.5 C6 4 12 4 14.5 5.5 L15.5 12.5 C13.5 14 12 14.2 11 13.5 L10 12.2 C9.3 12.4 8.7 12.4 8 12.2 L7 13.5 C6 14.2 4.5 14 2.5 12.5 Z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/><circle cx="6.8" cy="9.2" r="1.1" fill="currentColor"/><circle cx="11.2" cy="9.2" r="1.1" fill="currentColor"/>',
        ),
        "btn-backup.svg": (
            "ALT GH",
            '<circle cx="9" cy="9" r="7" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M6.5 13 V11 C5 11.4 4.5 10.2 4 9.7 M11.5 13 V10.5 C11.5 9.8 11.2 9.4 10.8 9.2 C12.2 9 13.5 8.5 13.5 6.8 C13.5 6.2 13.2 5.6 12.8 5.2 L12.9 3.8 C12 3.8 11.3 4.3 11 4.6 C9.7 4.3 8.3 4.3 7 4.6 C6.7 4.3 6 3.8 5.1 3.8 L5.2 5.2 C4.8 5.6 4.5 6.2 4.5 6.8 C4.5 8.5 5.8 9 7.2 9.2 C6.8 9.4 6.5 9.8 6.5 10.5" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>',
        ),
    }
    return {fname: render_connect_button(label, icon) for fname, (label, icon) in icons.items()}


def render_footer_wave() -> str:
    w, h = 1200, 118
    w1 = seamless_wave_path(1200, 56, 15, h, phase=1.0)
    w2 = seamless_wave_path(1200, 74, 12, h, phase=3.5)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Footer">
  <defs>
    <linearGradient id="fwBg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#09090b"/>
      <stop offset="100%" stop-color="#141418"/>
    </linearGradient>
    <linearGradient id="fw1" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#18181b" stop-opacity="0.2"/>
    </linearGradient>
    <linearGradient id="fw2" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#a1a1aa" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#09090b" stop-opacity="0.95"/>
    </linearGradient>
    <clipPath id="fwClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14"/></clipPath>
  </defs>
  <style>
    @keyframes fDrift1 {{ from {{ transform: translateX(0px); }} to {{ transform: translateX(-1200px); }} }}
    @keyframes fDrift2 {{ from {{ transform: translateX(-1200px); }} to {{ transform: translateX(0px); }} }}
    @keyframes fBlink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    .fw1 {{ animation: fDrift1 22s linear infinite; }}
    .fw2 {{ animation: fDrift2 15s linear infinite; }}
    .cur {{ animation: fBlink 1.1s steps(1) infinite; }}
  </style>
  <g clip-path="url(#fwClip)">
    <rect width="{w}" height="{h}" fill="url(#fwBg)"/>
    <path class="fw1" d="{w1}" fill="url(#fw1)"/>
    <path class="fw2" d="{w2}" fill="url(#fw2)"/>
    <text x="600" y="64" text-anchor="middle" font-family="{MONO}" font-size="11.2" letter-spacing="1.6" fill="{SILVER}">OM MAKWANA  ·  OPEN TO REMOTE / WFH INTERNSHIPS  ·  <tspan fill="{WHITE}">OMKMAKWANA21@GMAIL.COM</tspan><tspan class="cur" fill="{WHITE}"> ▌</tspan></text>
    <text x="600" y="92" text-anchor="middle" font-family="{SANS}" font-size="12" fill="{GRAY}">“Hes All That !!!”</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" fill="none" stroke="{BORDER}" stroke-width="1"/>
</svg>
"""


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    cache = load_cache()
    lc = fetch_leetcode(cache["leetcode"])
    gh = fetch_github(cache["github"])
    data = {
        "updated_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "leetcode": lc,
        "github": gh,
    }
    CACHE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")

    outputs: dict[str, str] = {
        "hero-banner.svg": render_hero_banner(),
        "tech-stack.svg": render_tech_stack(),
        "leetcode-streak.svg": render_leetcode_streak(data),
        "footer-wave.svg": render_footer_wave(),
    }
    outputs.update(render_connect_buttons())

    for fname, content in outputs.items():
        (ASSETS / fname).write_text(content, encoding="utf-8")
        print(f"wrote assets/{fname} ({len(content):,} bytes)")


if __name__ == "__main__":
    main()

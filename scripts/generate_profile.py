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
import re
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
            "contributions_total": 318,
            "contributions_days": {},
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


def fetch_github_contributions(fallback_total: int, fallback_days: dict[str, int]) -> tuple[int, dict[str, int]]:
    """Fetch public (plus anonymized private if enabled) GitHub contributions straight from GitHub HTML."""
    url = f"https://github.com/users/{PRIMARY_USER}/contributions"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; isitOmYESITIS-profile/1.0)"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            page = resp.read().decode("utf-8", errors="replace")

        # Map element id -> exact count from <tool-tip>
        id_counts: dict[str, int] = {}
        for m in re.finditer(r'<tool-tip[^>]*for="(contribution-day-component-\d+-\d+)"[^>]*>([^<]+)</tool-tip>', page):
            el_id, text = m.group(1), m.group(2).strip()
            cm = re.match(r"([\d,]+)\s+contribution", text)
            if cm:
                id_counts[el_id] = int(cm.group(1).replace(",", ""))
            else:
                id_counts[el_id] = 0

        # Map date -> count (using data-level fallback if tooltip text changes)
        days: dict[str, int] = {}
        for m in re.finditer(
            r'<td[^>]*data-date="(\d{4}-\d{2}-\d{2})"[^>]*id="(contribution-day-component-\d+-\d+)"[^>]*data-level="(\d+)"',
            page,
        ):
            d_str, el_id, level = m.group(1), m.group(2), int(m.group(3))
            cnt = id_counts.get(el_id, 1 if level > 0 else 0)
            if cnt == 0 and level > 0:
                cnt = 1
            days[d_str] = cnt

        if not days:
            return fallback_total, fallback_days

        total_m = re.search(r'id="js-contribution-activity-description"[^>]*>\s*([\d,]+)\s+contribution', page, re.S)
        total = int(total_m.group(1).replace(",", "")) if total_m else sum(days.values())
        return total, dict(sorted(days.items()))
    except Exception as exc:
        print(f"[warn] GitHub contributions HTML fetch failed, using cache: {exc}")
        return fallback_total, fallback_days


def compute_gh_streaks(days: dict[str, int]) -> dict[str, Any]:
    if not days:
        return {"current": 0, "cur_start": "", "cur_end": "", "longest": 0, "long_start": "", "long_end": "", "active_days": 0}
    sorted_items = sorted(days.items())
    today = dt.datetime.now(dt.timezone.utc).date()

    # Longest streak across the calendar
    longest = 0
    long_start = long_end = ""
    run = 0
    run_start = ""
    prev_date: dt.date | None = None
    active_days = 0

    for d_str, cnt in sorted_items:
        cur_date = dt.date.fromisoformat(d_str)
        if cnt > 0:
            active_days += 1
            if prev_date is not None and (cur_date - prev_date).days == 1 and run > 0:
                run += 1
            else:
                run = 1
                run_start = d_str
            if run >= longest:
                longest = run
                long_start = run_start
                long_end = d_str
        else:
            run = 0
        prev_date = cur_date

    # Current streak ending at latest active day if today or yesterday
    day_map = {dt.date.fromisoformat(k): v for k, v in sorted_items}
    latest_candidates = [d for d in day_map if d <= today]
    cur = 0
    cur_start = cur_end = ""
    if latest_candidates:
        probe = max(latest_candidates)
        if day_map.get(probe, 0) == 0:
            probe -= dt.timedelta(days=1)
        if day_map.get(probe, 0) > 0:
            cur_end = probe.isoformat()
            while day_map.get(probe, 0) > 0:
                cur += 1
                cur_start = probe.isoformat()
                probe -= dt.timedelta(days=1)

    return {
        "current": cur,
        "cur_start": cur_start,
        "cur_end": cur_end,
        "longest": longest,
        "long_start": long_start,
        "long_end": long_end,
        "active_days": active_days,
    }


def fmt_short_date(d_str: str) -> str:
    if not d_str:
        return "—"
    d = dt.date.fromisoformat(d_str)
    return d.strftime("%b ") + str(d.day)


def fetch_github(fallback: dict[str, Any]) -> dict[str, Any]:
    headers = gh_headers()
    contrib_total, contrib_days = fetch_github_contributions(
        int(fallback.get("contributions_total", 318)),
        dict(fallback.get("contributions_days", {})),
    )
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
            "contributions_total": contrib_total,
            "contributions_days": contrib_days,
        }
    except Exception as exc:
        print(f"[warn] GitHub fetch failed, using cache: {exc}")
        out = dict(fallback)
        out["contributions_total"] = contrib_total
        out["contributions_days"] = contrib_days
        return out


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


def mono_pills(items: list[str], x: float, y: float, font_size: float = 10.0, pad_x: float = 11.0, h: int = 24, gap: float = 8.0) -> str:
    out = []
    cx = x
    for item in items:
        pw = max(48.0, len(item) * (font_size * 0.72) + pad_x * 2)
        out.append(
            f'<rect x="{cx:.1f}" y="{y:.1f}" width="{pw:.1f}" height="{h}" rx="6" fill="#141418" stroke="{BORDER}" stroke-width="1"/>'
            f'<text x="{cx + pw / 2:.1f}" y="{y + h * 0.65:.1f}" text-anchor="middle" class="mono" font-size="{font_size}" font-weight="500" fill="{SILVER}">{esc(item)}</text>'
        )
        cx += pw + gap
    return "".join(out)


def render_project_helldive(data: dict[str, Any]) -> str:
    stars = data["github"]["repo_stars"].get("HellDive", 3)
    w, h = 1200, 268
    pills = mono_pills(["Rust 1.100.1", "Tauri v2", "SolidJS", "12 Crates", "196 Tests", "4.55 MiB"], 42, 206, font_size=10.2, pad_x=11, h=26, gap=9)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="HellDive — Flagship Project">
  <defs>
    <linearGradient id="phdBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#131317"/>
      <stop offset="55%" stop-color="#0b0b0e"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
    <radialGradient id="phdGlow" cx="15%" cy="12%" r="60%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.10"/>
      <stop offset="100%" stop-color="#09090b" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="phdSheen" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <clipPath id="phdClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  </defs>
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes phdFlow {{ from {{ stroke-dashoffset: 24; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes phdSweep {{ 0% {{ transform: translateX(-320px); }} 100% {{ transform: translateX(1320px); }} }}
    @keyframes phdPulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    .flow {{ stroke-dasharray: 5 5; animation: phdFlow 1.8s linear infinite; }}
    .sweep {{ animation: phdSweep 9.5s ease-in-out infinite; }}
    .pdot {{ animation: phdPulse 2.2s ease-in-out infinite; }}
  </style>
  <g clip-path="url(#phdClip)">
    <rect width="{w}" height="{h}" fill="url(#phdBg)"/>
    <rect width="{w}" height="{h}" fill="url(#phdGlow)"/>
    <polygon class="sweep" points="0,0 180,0 90,{h} -90,{h}" fill="url(#phdSheen)"/>
    <rect x="0" y="0" width="{w}" height="2" fill="#f4f4f5" fill-opacity="0.28"/>

    <!-- Top meta badges -->
    <rect x="42" y="34" width="166" height="26" rx="13" fill="#18181c" stroke="{BORDER_HI}" stroke-width="1"/>
    <circle class="pdot" cx="58" cy="47" r="3.4" fill="{WHITE}"/>
    <text x="70" y="51" class="mono" font-size="10.2" font-weight="700" letter-spacing="1.2" fill="{WHITE}">FLAGSHIP  ·  01</text>

    <rect x="220" y="34" width="84" height="26" rx="13" fill="#141418" stroke="{BORDER}" stroke-width="1"/>
    <text x="262" y="51" text-anchor="middle" class="mono" font-size="10.2" fill="{SILVER}">★ {stars}</text>

    <rect x="316" y="34" width="114" height="26" rx="13" fill="#141418" stroke="{BORDER}" stroke-width="1"/>
    <text x="373" y="51" text-anchor="middle" class="mono" font-size="10" fill="{ASH}">APACHE-2.0</text>

    <!-- Title + Subtitle -->
    <text x="42" y="114" class="sans" font-size="44" font-weight="800" letter-spacing="-1.2" fill="{WHITE}">HellDive</text>
    <text x="234" y="109" class="mono" font-size="12" fill="{GRAY}">isitOmYESITIS / HellDive</text>

    <text x="42" y="149" class="sans" font-size="16" fill="{SILVER}">Open-source, model-agnostic, privacy-first <tspan fill="{WHITE}" font-weight="600">Windows 10/11 desktop agent</tspan>.</text>
    <text x="42" y="175" class="sans" font-size="14.8" fill="{ASH}">Pure Rust core, fail-closed L1–L4 safety gate, zero Python, and zero telemetry.</text>

    {pills}

    <!-- Right minimal monochrome pipeline panel -->
    <g transform="translate(690, 34)">
      <rect x="0" y="0" width="468" height="200" rx="14" fill="#0d0d10" stroke="{BORDER}" stroke-width="1"/>
      <text x="22" y="29" class="mono" font-size="9.8" font-weight="600" letter-spacing="1.4" fill="{GRAY}">ARCHITECTURE</text>
      <text x="446" y="29" text-anchor="end" class="mono" font-size="9.8" fill="{SILVER}">EXPLORE REPO  ↗</text>
      <line x1="22" y1="42" x2="446" y2="42" stroke="#1e1e23" stroke-width="1"/>

      <!-- Flowing connector lines -->
      <line x1="112" y1="104" x2="132" y2="104" stroke="{ASH}" stroke-width="1.5" class="flow"/>
      <line x1="224" y1="104" x2="244" y2="104" stroke="{ASH}" stroke-width="1.5" class="flow"/>
      <line x1="336" y1="104" x2="356" y2="104" stroke="{ASH}" stroke-width="1.5" class="flow"/>

      <!-- 4 clean monochrome boxes -->
      <rect x="20" y="72" width="92" height="64" rx="9" fill="#141418" stroke="{BORDER}" stroke-width="1"/>
      <text x="66" y="100" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{TEXT}">WIN32</text>
      <text x="66" y="118" text-anchor="middle" class="mono" font-size="8.8" fill="{GRAY}">Capture</text>

      <rect x="132" y="72" width="92" height="64" rx="9" fill="#141418" stroke="{BORDER}" stroke-width="1"/>
      <text x="178" y="100" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{TEXT}">PRIVACY</text>
      <text x="178" y="118" text-anchor="middle" class="mono" font-size="8.8" fill="{GRAY}">Mask/Scrub</text>

      <rect x="244" y="72" width="92" height="64" rx="9" fill="#1b1b20" stroke="{SILVER}" stroke-opacity="0.55" stroke-width="1.2"/>
      <text x="290" y="100" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{WHITE}">GATE</text>
      <text x="290" y="118" text-anchor="middle" class="mono" font-size="8.8" fill="{SILVER}">L1–L4 Safe</text>

      <rect x="356" y="72" width="92" height="64" rx="9" fill="#141418" stroke="{BORDER}" stroke-width="1"/>
      <text x="402" y="100" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{TEXT}">DRIVE</text>
      <text x="402" y="118" text-anchor="middle" class="mono" font-size="8.8" fill="{GRAY}">Esc×2 Stop</text>

      <text x="22" y="176" class="mono" font-size="9.5" fill="{GRAY}">KILL SWITCH: <tspan fill="{SILVER}">Esc × 2</tspan></text>
      <text x="446" y="176" text-anchor="end" class="mono" font-size="9.5" fill="{ASH}">OLLAMA  ·  BYO KEY  ·  OFFLINE</text>
    </g>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{BORDER_HI}" stroke-width="1.2"/>
</svg>
"""


def render_project_half_card(
    *,
    index_label: str,
    title: str,
    repo_slug: str,
    star_badge: str,
    desc1: str,
    desc2: str,
    tags: list[str],
    diagram_svg: str,
) -> str:
    w, h = 588, 286
    pills = mono_pills(tags, 32, 232, font_size=9.8, pad_x=10, h=24, gap=8)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">
  <defs>
    <linearGradient id="hcBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#121216"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
    <radialGradient id="hcGlow" cx="50%" cy="0%" r="70%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.065"/>
      <stop offset="100%" stop-color="#09090b" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="hcClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  </defs>
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes hcFlow {{ from {{ stroke-dashoffset: 20; }} to {{ stroke-dashoffset: 0; }} }}
    .flow {{ stroke-dasharray: 4 4; animation: hcFlow 1.8s linear infinite; }}
  </style>
  <g clip-path="url(#hcClip)">
    <rect width="{w}" height="{h}" fill="url(#hcBg)"/>
    <rect width="{w}" height="{h}" fill="url(#hcGlow)"/>

    <!-- Top meta -->
    <text x="32" y="34" class="mono" font-size="10" font-weight="600" letter-spacing="1.4" fill="{GRAY}">{esc(index_label)}</text>
    <rect x="{w - 102}" y="18" width="70" height="24" rx="12" fill="#141418" stroke="{BORDER}" stroke-width="1"/>
    <text x="{w - 67}" y="34" text-anchor="middle" class="mono" font-size="10" fill="{SILVER}">{esc(star_badge)}</text>

    <!-- Minimal monochrome schematic band -->
    <rect x="32" y="52" width="{w - 64}" height="68" rx="10" fill="#0d0d10" stroke="#1e1e23" stroke-width="1"/>
    {diagram_svg}

    <!-- Title + repo + airy description -->
    <text x="32" y="154" class="sans" font-size="25" font-weight="800" letter-spacing="-0.5" fill="{WHITE}">{esc(title)}</text>
    <text x="32" y="174" class="mono" font-size="10" fill="{GRAY}">{esc(repo_slug)}</text>

    <text x="32" y="198" class="sans" font-size="14" fill="{SILVER}">{esc(desc1)}</text>
    <text x="32" y="218" class="sans" font-size="14" fill="{ASH}">{esc(desc2)}</text>

    {pills}
    <text x="{w - 32}" y="248" text-anchor="end" class="mono" font-size="10.2" fill="{ASH}">REPO ↗</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
"""


def render_project_hhgoa() -> str:
    w, h = 1200, 152
    pills = mono_pills(["JavaScript", "HTML5", "CSS3", "Web Audio", "Vercel"], 210, 102, font_size=10, pad_x=11, h=24, gap=8)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="HHGoa-Builder-ID">
  <defs>
    <linearGradient id="hgBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#121216"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
    <clipPath id="hgClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  </defs>
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes scanY {{ 0%, 100% {{ transform: translateY(0px); opacity: 0.7; }} 50% {{ transform: translateY(72px); opacity: 0.25; }} }}
    .id-scan {{ animation: scanY 3.2s ease-in-out infinite; }}
  </style>
  <g clip-path="url(#hgClip)">
    <rect width="{w}" height="{h}" fill="url(#hgBg)"/>

    <!-- Left minimal monochrome ID badge emblem -->
    <g transform="translate(38, 30)">
      <rect x="0" y="0" width="144" height="92" rx="11" fill="#0d0d10" stroke="{BORDER_HI}" stroke-width="1"/>
      <circle cx="38" cy="46" r="18" fill="none" stroke="{SILVER}" stroke-width="1.5"/>
      <circle cx="38" cy="42" r="5.5" fill="{WHITE}"/>
      <path d="M26 59 Q38 48 50 59" fill="none" stroke="{WHITE}" stroke-width="1.6" stroke-linecap="round"/>
      <line x1="68" y1="36" x2="126" y2="36" stroke="{SILVER}" stroke-width="2.2" stroke-linecap="round"/>
      <line x1="68" y1="49" x2="114" y2="49" stroke="{GRAY}" stroke-width="1.8" stroke-linecap="round"/>
      <line x1="68" y1="62" x2="100" y2="62" stroke="{SLATE}" stroke-width="1.8" stroke-linecap="round"/>
      <line class="id-scan" x1="8" y1="10" x2="136" y2="10" stroke="{WHITE}" stroke-opacity="0.6" stroke-width="1.3"/>
    </g>

    <!-- Center copy -->
    <text x="210" y="34" class="mono" font-size="9.8" font-weight="600" letter-spacing="1.4" fill="{GRAY}">04  ·  LIVE WEB APP  ·  #FRAMEINGOA</text>
    <text x="210" y="64" class="sans" font-size="25" font-weight="800" letter-spacing="-0.5" fill="{WHITE}">HHGoa-Builder-ID</text>
    <text x="458" y="60" class="mono" font-size="10.5" fill="{GRAY}">Omkmakwana-SUPPORT / HHGoa-Builder-ID</text>
    <text x="210" y="88" class="sans" font-size="14.2" fill="{SILVER}">Official Hacker House Goa 2026 X PFP Frame &amp; Builder ID generator with interactive themes &amp; Web Audio.</text>
    {pills}

    <!-- Right status pill -->
    <rect x="978" y="54" width="182" height="42" rx="10" fill="#18181c" stroke="{BORDER_HI}" stroke-width="1"/>
    <text x="1069" y="79" text-anchor="middle" class="mono" font-size="11" font-weight="600" letter-spacing="1" fill="{WHITE}">VIEW PROJECT  ↗</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{BORDER}" stroke-width="1.2"/>
</svg>
"""


def render_project_cards(data: dict[str, Any]) -> dict[str, str]:
    stars = data["github"]["repo_stars"]
    conduit_stars = stars.get("C.O.N.D.U.I.T", 1)
    efi_stars = stars.get("Lenovo-LOQ-15IRX9-EFI", 4)

    conduit_diag = f"""
      <line x1="186" y1="86" x2="226" y2="86" stroke="{ASH}" stroke-width="1.5" class="flow"/>
      <line x1="362" y1="86" x2="402" y2="86" stroke="{ASH}" stroke-width="1.5" class="flow"/>
      <rect x="58" y="66" width="128" height="40" rx="7" fill="#141418" stroke="{BORDER}"/>
      <text x="122" y="83" text-anchor="middle" class="mono" font-size="8.6" fill="{GRAY}">STAGE 01</text>
      <text x="122" y="97" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{TEXT}">GATHER</text>

      <rect x="226" y="66" width="136" height="40" rx="7" fill="#18181c" stroke="{SILVER}" stroke-opacity="0.45"/>
      <text x="294" y="83" text-anchor="middle" class="mono" font-size="8.6" fill="{ASH}">STAGE 02</text>
      <text x="294" y="97" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{WHITE}">PEER EVAL</text>

      <rect x="402" y="66" width="128" height="40" rx="7" fill="#141418" stroke="{BORDER}"/>
      <text x="466" y="83" text-anchor="middle" class="mono" font-size="8.6" fill="{GRAY}">STAGE 03</text>
      <text x="466" y="97" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{TEXT}">SYNTHESIS</text>"""

    efi_diag = f"""
      <line x1="194" y1="86" x2="232" y2="86" stroke="{ASH}" stroke-width="1.5" class="flow"/>
      <line x1="356" y1="86" x2="394" y2="86" stroke="{ASH}" stroke-width="1.5" class="flow"/>
      <rect x="58" y="66" width="136" height="40" rx="7" fill="#141418" stroke="{BORDER}"/>
      <text x="126" y="83" text-anchor="middle" class="mono" font-size="9.2" font-weight="700" fill="{TEXT}">i5-13450HX</text>
      <text x="126" y="97" text-anchor="middle" class="mono" font-size="8.4" fill="{GRAY}">RTX 3050 · 16G</text>

      <rect x="232" y="66" width="124" height="40" rx="7" fill="#18181c" stroke="{SILVER}" stroke-opacity="0.45"/>
      <text x="294" y="83" text-anchor="middle" class="mono" font-size="9.2" font-weight="700" fill="{WHITE}">OPENCORE</text>
      <text x="294" y="97" text-anchor="middle" class="mono" font-size="8.4" fill="{ASH}">ACPI / KEXTS</text>

      <rect x="394" y="66" width="136" height="40" rx="7" fill="#141418" stroke="{BORDER}"/>
      <text x="462" y="83" text-anchor="middle" class="mono" font-size="9.2" font-weight="700" fill="{TEXT}">macOS 15.8.3</text>
      <text x="462" y="97" text-anchor="middle" class="mono" font-size="8.4" fill="{GRAY}">SEQUOIA</text>"""

    return {
        "project-helldive.svg": render_project_helldive(data),
        "project-conduit.svg": render_project_half_card(
            index_label="02  ·  AI ORCHESTRATION",
            title="C.O.N.D.U.I.T",
            repo_slug="Omkmakwana-SUPPORT / C.O.N.D.U.I.T",
            star_badge=f"★ {conduit_stars}",
            desc1="Cross-model orchestration bus letting multiple",
            desc2="AI agents debate, peer-rank & synthesize answers.",
            tags=["Python", "FastAPI", "React 19", "LLMs"],
            diagram_svg=conduit_diag,
        ),
        "project-efi.svg": render_project_half_card(
            index_label="03  ·  BARE-METAL EFI",
            title="Lenovo-LOQ-15IRX9-EFI",
            repo_slug="Omkmakwana-SUPPORT / Lenovo-LOQ-15IRX9-EFI",
            star_badge=f"★ {efi_stars}",
            desc1="Hardware-tuned OpenCore Hackintosh EFI booting",
            desc2="macOS Sequoia 15.8.3 on Intel 13th Gen hardware.",
            tags=["OpenCore", "ASL", "RTL8852BE", "15.8.3"],
            diagram_svg=efi_diag,
        ),
        "project-hhgoa.svg": render_project_hhgoa(),
    }


def render_github_streak(data: dict[str, Any]) -> str:
    gh = data["github"]
    total = int(gh.get("contributions_total", 0))
    days: dict[str, int] = gh.get("contributions_days") or {}
    st = compute_gh_streaks(days)

    cur = st["current"]
    lng = st["longest"]
    cur_range = f"{fmt_short_date(st['cur_start'])} – {fmt_short_date(st['cur_end'])}" if cur else "No active streak"
    lng_range = f"{fmt_short_date(st['long_start'])} – {fmt_short_date(st['long_end'])}" if lng else "—"

    w, h = 1200, 224

    # Center streak ring
    r = 52
    circ = 2 * math.pi * r
    pct = min(1.0, max(0.08, cur / max(30, lng, 1)))
    dash = circ * pct
    cx_r, cy_r = 600, 108

    # Mini last-14-days sparkline strip at bottom inside footer band
    sorted_days = sorted(days.items())[-14:] if days else []
    max_cnt = max((c for _, c in sorted_days), default=1) or 1
    spark = []
    if sorted_days:
        sx0 = 420
        step = 26
        for idx, (d_str, cnt) in enumerate(sorted_days):
            bx = sx0 + idx * step
            bh = 4 if cnt == 0 else max(7, min(20, int(round(20 * (math.log1p(cnt) / math.log1p(max_cnt))))))
            by = 200 - bh
            fill = "#232329" if cnt == 0 else (WHITE if cnt >= max_cnt * 0.5 else ("#d4d4d8" if cnt >= 5 else "#71717a"))
            spark.append(f'<rect x="{bx}" y="{by}" width="18" height="{bh}" rx="3" fill="{fill}"><title>{d_str}: {cnt}</title></rect>')

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub Streak — {cur} Days">
  <defs>
    <linearGradient id="ghsBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#111114"/>
      <stop offset="100%" stop-color="#09090b"/>
    </linearGradient>
    <linearGradient id="ghsRing" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#a1a1aa"/>
    </linearGradient>
    <linearGradient id="ghsSheen" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="50%" stop-color="#ffffff" stop-opacity="0.045"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
    <filter id="ghsGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <clipPath id="ghsClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  </defs>
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes ghsBreathe {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.65; }} }}
    @keyframes ghsSweep {{ 0% {{ transform: translateX(-280px); }} 100% {{ transform: translateX(1320px); }} }}
    .ring {{ animation: ghsBreathe 3s ease-in-out infinite; }}
    .sweep {{ animation: ghsSweep 10s ease-in-out infinite; }}
  </style>
  <g clip-path="url(#ghsClip)">
    <rect width="{w}" height="{h}" fill="url(#ghsBg)"/>
    <rect class="sweep" x="0" y="0" width="220" height="{h}" fill="url(#ghsSheen)"/>

    <!-- Dividers -->
    <line x1="400" y1="34" x2="400" y2="162" stroke="{BORDER}" stroke-width="1"/>
    <line x1="800" y1="34" x2="800" y2="162" stroke="{BORDER}" stroke-width="1"/>

    <!-- Left: Total Contributions -->
    <text x="200" y="96" text-anchor="middle" class="sans" font-size="48" font-weight="800" fill="{WHITE}">{total:,}</text>
    <text x="200" y="124" text-anchor="middle" class="mono" font-size="11.2" font-weight="600" letter-spacing="1.2" fill="{SILVER}">TOTAL CONTRIBUTIONS</text>
    <text x="200" y="146" text-anchor="middle" class="mono" font-size="10.2" fill="{GRAY}">LAST 365 DAYS  ·  {st['active_days']} ACTIVE</text>

    <!-- Center: Current Streak Ring -->
    <circle cx="{cx_r}" cy="{cy_r}" r="{r}" fill="none" stroke="#1f1f24" stroke-width="8"/>
    <circle class="ring" cx="{cx_r}" cy="{cy_r}" r="{r}" fill="none" stroke="url(#ghsRing)" stroke-width="8" stroke-linecap="round"
            stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 {cx_r} {cy_r})" filter="url(#ghsGlow)"/>
    <text x="{cx_r}" y="{cy_r + 12}" text-anchor="middle" class="sans" font-size="38" font-weight="800" fill="{WHITE}">{cur}</text>
    <text x="{cx_r}" y="{cy_r + 30}" text-anchor="middle" class="mono" font-size="8.8" letter-spacing="1.4" fill="{ASH}">{"DAY" if cur == 1 else "DAYS"}</text>
    <text x="{cx_r}" y="176" text-anchor="middle" class="mono" font-size="11" font-weight="700" letter-spacing="1.2" fill="{SILVER}" opacity="0">.</text>

    <!-- Right: Longest Streak -->
    <text x="1000" y="96" text-anchor="middle" class="sans" font-size="48" font-weight="800" fill="{WHITE}">{lng}</text>
    <text x="1000" y="124" text-anchor="middle" class="mono" font-size="11.2" font-weight="600" letter-spacing="1.2" fill="{SILVER}">LONGEST STREAK</text>
    <text x="1000" y="146" text-anchor="middle" class="mono" font-size="10.2" fill="{GRAY}">{esc(lng_range)}</text>

    <!-- Bottom live strip -->
    <line x1="28" y1="170" x2="{w - 28}" y2="170" stroke="#1e1e23" stroke-width="1"/>
    <text x="34" y="196" class="mono" font-size="10" font-weight="600" letter-spacing="1.1" fill="{SILVER}">CURRENT STREAK: <tspan fill="{WHITE}">{cur} {"DAY" if cur == 1 else "DAYS"}</tspan>  <tspan fill="{GRAY}">({esc(cur_range)})</tspan></text>
    {"".join(spark)}
    <text x="{w - 34}" y="196" text-anchor="end" class="mono" font-size="9.2" fill="{GRAY}">LAST 14 DAYS  ·  SYNCED {esc(data["updated_utc"])}</text>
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
        "github-streak.svg": render_github_streak(data),
        "footer-wave.svg": render_footer_wave(),
    }
    outputs.update(render_project_cards(data))
    outputs.update(render_connect_buttons())

    for fname, content in outputs.items():
        (ASSETS / fname).write_text(content, encoding="utf-8")
        print(f"wrote assets/{fname} ({len(content):,} bytes)")


if __name__ == "__main__":
    main()

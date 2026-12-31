#!/usr/bin/env python3
"""
Bespoke Futuristic Profile SVG Generator for Om Makwana (@isitOmYESITIS).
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
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
CACHE_PATH = ASSETS / "cache.json"

PRIMARY_USER = "isitOmYESITIS"
BACKUP_USER = "Omkmakwana-SUPPORT"
LEETCODE_USER = "Om_Makwana"

FEATURED_REPOS = [
    ("isitOmYESITIS", "HellDive"),
    ("Omkmakwana-SUPPORT", "C.O.N.D.U.I.T"),
    ("Omkmakwana-SUPPORT", "Lenovo-LOQ-15IRX9-EFI"),
    ("Omkmakwana-SUPPORT", "HHGoa-Builder-ID"),
]

# Design tokens
BG = "#05080d"
PANEL = "#090f17"
PANEL_ALT = "#0b131e"
BORDER = "#183040"
BORDER_BRIGHT = "#234a61"
EMERALD = "#00f5a0"
CYAN = "#00d9f5"
VIOLET = "#a78bfa"
AMBER = "#fbbf24"
ROSE = "#ff5c8a"
TEXT = "#f1f7ff"
SUBTEXT = "#94a8bd"
MUTED = "#4f677f"

MONO = "'JetBrains Mono','Fira Code','SF Mono','Cascadia Code','Consolas',ui-monospace,monospace"
SANS = "'Inter','Segoe UI','Helvetica Neue',Arial,system-ui,sans-serif"

LANG_COLORS = {
    "Rust": "#00f5a0",
    "TypeScript": "#38bdf8",
    "Python": "#a78bfa",
    "JavaScript": "#fbbf24",
    "CSS": "#f472b6",
    "HTML": "#fb7185",
    "ASL": "#34d399",
    "Shell": "#94a3b8",
    "PowerShell": "#60a5fa",
    "C": "#22d3ee",
    "Java": "#f97316",
}


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def http_json(url: str, *, method: str = "GET", payload: dict | None = None, headers: dict | None = None) -> Any:
    req_headers = {"User-Agent": "isitOmYESITIS-profile-hud/1.0", "Accept": "application/json"}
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
            "total_easy": 900,
            "total_medium": 1900,
            "total_hard": 850,
            "calendar": {},
        },
        "github": {
            "total_stars": 8,
            "orig_repos": 5,
            "total_public_repos": 42,
            "total_followers": 8,
            "member_since": "2022",
            "repo_stars": {
                "HellDive": 3,
                "C.O.N.D.U.I.T": 1,
                "Lenovo-LOQ-15IRX9-EFI": 4,
                "HHGoa-Builder-ID": 0,
            },
            "languages": {
                "Rust": 1397865,
                "TypeScript": 206170,
                "JavaScript": 132472,
                "Python": 109358,
                "CSS": 101271,
                "HTML": 26647,
                "ASL": 18419,
            },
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
            "total_easy": max(totals.get("Easy", fallback.get("total_easy", 900)), 1),
            "total_medium": max(totals.get("Medium", fallback.get("total_medium", 1900)), 1),
            "total_hard": max(totals.get("Hard", fallback.get("total_hard", 850)), 1),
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

        orig1 = [r for r in r1 if not r.get("fork") and not r.get("private")]
        orig2 = [r for r in r2 if not r.get("fork") and not r.get("private")]
        all_orig = orig1 + orig2

        total_stars = sum(int(r.get("stargazers_count", 0)) for r in all_orig)
        total_followers = int(u1.get("followers", 0)) + int(u2.get("followers", 0))
        total_public_repos = int(u1.get("public_repos", 0)) + int(u2.get("public_repos", 0))
        created = str(u1.get("created_at", "2022"))[:4]

        repo_stars = dict(fallback.get("repo_stars", {}))
        for r in all_orig:
            repo_stars[r["name"]] = int(r.get("stargazers_count", 0))

        lang_totals: dict[str, int] = {}
        for owner, name in FEATURED_REPOS:
            try:
                langs = http_json(f"https://api.github.com/repos/{owner}/{name}/languages", headers=headers)
                for k, v in langs.items():
                    lang_totals[k] = lang_totals.get(k, 0) + int(v)
            except Exception:
                pass

        if not lang_totals:
            lang_totals = fallback.get("languages", {})

        return {
            "total_stars": total_stars,
            "orig_repos": len(all_orig),
            "total_public_repos": total_public_repos,
            "total_followers": total_followers,
            "member_since": created,
            "repo_stars": repo_stars,
            "languages": lang_totals,
        }
    except Exception as exc:
        print(f"[warn] GitHub fetch failed, using cache: {exc}")
        return fallback


def compute_current_streak(calendar: dict[str, int], fallback_streak: int) -> int:
    """Compute live consecutive-day streak ending today or yesterday (UTC) from calendar."""
    if not calendar:
        return fallback_streak
    active_dates = set()
    for ts_str, count in calendar.items():
        if count > 0:
            d = dt.datetime.fromtimestamp(int(ts_str), tz=dt.timezone.utc).date()
            active_dates.add(d)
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


def corner_brackets(x: int, y: int, w: int, h: int, size: int = 14, color: str = EMERALD, opacity: float = 0.85) -> str:
    return (
        f'<g fill="none" stroke="{color}" stroke-width="1.6" stroke-opacity="{opacity}" stroke-linecap="square">'
        f'<path d="M{x},{y + size} L{x},{y} L{x + size},{y}"/>'
        f'<path d="M{x + w - size},{y} L{x + w},{y} L{x + w},{y + size}"/>'
        f'<path d="M{x},{y + h - size} L{x},{y + h} L{x + size},{y + h}"/>'
        f'<path d="M{x + w - size},{y + h} L{x + w},{y + h} L{x + w},{y + h - size}"/>'
        f'</g>'
    )


def common_defs() -> str:
    return f"""
  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#070c14"/>
      <stop offset="50%" stop-color="#05080d"/>
      <stop offset="100%" stop-color="#070f16"/>
    </linearGradient>
    <linearGradient id="panelGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#0f1826" stop-opacity="0.92"/>
      <stop offset="100%" stop-color="#070d15" stop-opacity="0.96"/>
    </linearGradient>
    <linearGradient id="emeraldCyan" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{EMERALD}"/>
      <stop offset="100%" stop-color="{CYAN}"/>
    </linearGradient>
    <linearGradient id="violetCyan" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{VIOLET}"/>
      <stop offset="100%" stop-color="{CYAN}"/>
    </linearGradient>
    <linearGradient id="cyanAmber" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{CYAN}"/>
      <stop offset="100%" stop-color="{AMBER}"/>
    </linearGradient>
    <radialGradient id="glowEmerald" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{EMERALD}" stop-opacity="0.22"/>
      <stop offset="65%" stop-color="{EMERALD}" stop-opacity="0.04"/>
      <stop offset="100%" stop-color="{EMERALD}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowCyan" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{CYAN}" stop-opacity="0.18"/>
      <stop offset="65%" stop-color="{CYAN}" stop-opacity="0.03"/>
      <stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowViolet" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/>
    </radialGradient>
    <pattern id="dotGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="1" cy="1" r="0.9" fill="#1e3547" fill-opacity="0.55"/>
    </pattern>
    <pattern id="fineGrid" width="28" height="28" patternUnits="userSpaceOnUse">
      <path d="M 28 0 L 0 0 0 28" fill="none" stroke="#122332" stroke-width="0.7" stroke-opacity="0.65"/>
    </pattern>
    <filter id="softGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="4" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
  </defs>"""


def render_hero(data: dict[str, Any]) -> str:
    lc = data["leetcode"]
    gh = data["github"]
    streak = lc["streak"]
    solved = lc["solved_all"]
    stars = gh["total_stars"]
    w, h = 1200, 368

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Om Makwana — AI Engineer and Systems Architect">
  {common_defs()}
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes spinSlow {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
    @keyframes spinRev {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
    @keyframes pulseDot {{ 0%, 100% {{ opacity: 1; r: 4; }} 50% {{ opacity: 0.35; r: 6.5; }} }}
    @keyframes scanBeam {{ 0% {{ transform: translateX(-180px); opacity: 0; }} 20% {{ opacity: 0.22; }} 80% {{ opacity: 0.22; }} 100% {{ transform: translateX(1260px); opacity: 0; }} }}
    @keyframes floatSlow {{ 0%, 100% {{ opacity: 0.55; }} 50% {{ opacity: 1; }} }}
    .orbit-cw {{ transform-origin: 970px 192px; animation: spinSlow 28s linear infinite; }}
    .orbit-ccw {{ transform-origin: 970px 192px; animation: spinRev 20s linear infinite; }}
    .radar {{ transform-origin: 970px 192px; animation: spinSlow 8s linear infinite; }}
    .beacon {{ animation: pulseDot 2.1s ease-in-out infinite; }}
    .scan {{ animation: scanBeam 7.5s ease-in-out infinite; }}
    .blink {{ animation: floatSlow 2.6s ease-in-out infinite; }}
  </style>

  <clipPath id="heroClip">
    <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="18"/>
  </clipPath>

  <g clip-path="url(#heroClip)">
    <rect width="{w}" height="{h}" fill="url(#bgGrad)"/>
    <rect width="{w}" height="{h}" fill="url(#fineGrid)"/>
    <ellipse cx="220" cy="140" rx="440" ry="260" fill="url(#glowEmerald)"/>
    <ellipse cx="980" cy="195" rx="340" ry="250" fill="url(#glowCyan)"/>

    <!-- Subtle perspective floor horizon lines -->
    <g stroke="#142b3b" stroke-width="0.8" opacity="0.55">
      <line x1="0" y1="316" x2="1200" y2="316"/>
      <line x1="0" y1="336" x2="1200" y2="336"/>
      <line x1="160" y1="316" x2="40" y2="368"/>
      <line x1="340" y1="316" x2="250" y2="368"/>
      <line x1="520" y1="316" x2="495" y2="368"/>
      <line x1="680" y1="316" x2="705" y2="368"/>
      <line x1="860" y1="316" x2="950" y2="368"/>
      <line x1="1040" y1="316" x2="1160" y2="368"/>
    </g>

    <!-- Moving atmospheric scan sheen -->
    <rect class="scan" x="0" y="0" width="120" height="{h}" fill="url(#emeraldCyan)" opacity="0.06"/>

    <!-- Top telemetry rail -->
    <rect x="0" y="0" width="{w}" height="44" fill="#070d16" fill-opacity="0.72"/>
    <line x1="0" y1="44" x2="{w}" y2="44" stroke="{BORDER}" stroke-width="1"/>
    <circle cx="34" cy="22" r="4" fill="{EMERALD}"/>
    <circle cx="50" cy="22" r="4" fill="{CYAN}" fill-opacity="0.55"/>
    <circle cx="66" cy="22" r="4" fill="{VIOLET}" fill-opacity="0.45"/>
    <text x="86" y="26" class="mono" font-size="11.5" letter-spacing="1.6" fill="{SUBTEXT}">NODE_01 // <tspan fill="{TEXT}">isitOmYESITIS</tspan>  ·  22.3072°N 73.1812°E  ·  VADODARA, IN</text>

    <!-- Internship live signal pill -->
    <rect x="852" y="10" width="318" height="24" rx="12" fill="#06251b" stroke="{EMERALD}" stroke-opacity="0.55" stroke-width="1"/>
    <circle class="beacon" cx="870" cy="22" r="4" fill="{EMERALD}"/>
    <text x="884" y="26" class="mono" font-size="10.5" font-weight="600" letter-spacing="1.2" fill="{EMERALD}">OPEN TO REMOTE / WFH INTERNSHIPS</text>

    <!-- Left identity column -->
    <g transform="translate(54, 78)">
      <!-- Role tag -->
      <rect x="0" y="0" width="292" height="26" rx="6" fill="#0b1724" stroke="{CYAN}" stroke-opacity="0.42" stroke-width="1"/>
      <text x="146" y="17" text-anchor="middle" class="mono" font-size="11" font-weight="600" letter-spacing="1.4" fill="{CYAN}">AI ENGINEER  ·  CS (AI) YR 3 / SEM 6</text>

      <!-- Hero name with layered hairline shadow -->
      <text x="0" y="102" class="sans" font-size="68" font-weight="800" letter-spacing="-1.5" fill="{EMERALD}" opacity="0.16">OM MAKWANA</text>
      <text x="0" y="99" class="sans" font-size="68" font-weight="800" letter-spacing="-1.5" fill="{TEXT}">OM MAKWANA</text>

      <!-- Gradient laser underline -->
      <rect x="2" y="114" width="230" height="3.5" rx="2" fill="url(#emeraldCyan)"/>
      <rect x="240" y="115" width="44" height="1.5" rx="1" fill="{CYAN}" opacity="0.55"/>
      <rect x="292" y="115" width="12" height="1.5" rx="1" fill="{EMERALD}" opacity="0.55"/>

      <!-- Crisp positioning line -->
      <text x="0" y="150" class="sans" font-size="19" font-weight="400" fill="#cbd5e1">Architecting autonomous <tspan fill="{EMERALD}" font-weight="600">AI agents</tspan>, bare-metal <tspan fill="{CYAN}" font-weight="600">Rust systems</tspan>,</text>
      <text x="0" y="176" class="sans" font-size="19" font-weight="400" fill="#cbd5e1">and cross-model <tspan fill="{VIOLET}" font-weight="600">LLM orchestration</tspan> — built for real control.</text>

      <!-- Bio & dual-node metadata pills -->
      <g transform="translate(0, 206)">
        <rect x="0" y="0" width="178" height="28" rx="6" fill="#0b131e" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
        <text x="14" y="18" class="mono" font-size="11" fill="{MUTED}">BIO <tspan fill="{TEXT}">“Hes All That !!!”</tspan></text>

        <rect x="190" y="0" width="234" height="28" rx="6" fill="#0b131e" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
        <text x="204" y="18" class="mono" font-size="11" fill="{MUTED}">ALT <tspan fill="{CYAN}">@Omkmakwana-SUPPORT</tspan></text>

        <rect x="436" y="0" width="206" height="28" rx="6" fill="#0b131e" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
        <text x="450" y="18" class="mono" font-size="11" fill="{MUTED}">EST <tspan fill="{EMERALD}">{esc(gh["member_since"])}</tspan>  ·  <tspan fill="{TEXT}">SYS.ONLINE</tspan></text>
      </g>
    </g>

    <!-- Right Orbital Telemetry Core -->
    <g>
      <!-- Outer static frame circle -->
      <circle cx="970" cy="192" r="134" fill="#070e17" fill-opacity="0.45" stroke="#163042" stroke-width="1"/>

      <!-- Crosshair ticks -->
      <g stroke="{CYAN}" stroke-opacity="0.35" stroke-width="1">
        <line x1="970" y1="50" x2="970" y2="70"/>
        <line x1="970" y1="314" x2="970" y2="334"/>
        <line x1="828" y1="192" x2="848" y2="192"/>
        <line x1="1092" y1="192" x2="1112" y2="192"/>
      </g>

      <!-- Radar sweep wedge -->
      <g class="radar">
        <path d="M970,192 L970,66 A126,126 0 0,1 1068,112 Z" fill="url(#emeraldCyan)" opacity="0.11"/>
        <line x1="970" y1="192" x2="970" y2="66" stroke="{EMERALD}" stroke-opacity="0.48" stroke-width="1.2"/>
      </g>

      <!-- Outer dashed CW orbit -->
      <g class="orbit-cw">
        <circle cx="970" cy="192" r="118" fill="none" stroke="{EMERALD}" stroke-opacity="0.35" stroke-width="1.2" stroke-dasharray="10 8 2 8"/>
        <circle cx="970" cy="74" r="4.5" fill="{EMERALD}" filter="url(#softGlow)"/>
        <circle cx="1072" cy="251" r="3" fill="{CYAN}" opacity="0.9"/>
      </g>

      <!-- Inner CCW orbit -->
      <g class="orbit-ccw">
        <circle cx="970" cy="192" r="88" fill="none" stroke="{CYAN}" stroke-opacity="0.38" stroke-width="1.2" stroke-dasharray="22 14 4 14"/>
        <circle cx="882" cy="192" r="3.5" fill="{VIOLET}" filter="url(#softGlow)"/>
      </g>

      <!-- Static inner core circle -->
      <circle cx="970" cy="192" r="64" fill="#060b12" stroke="url(#emeraldCyan)" stroke-width="2" filter="url(#softGlow)"/>
      <circle cx="970" cy="192" r="56" fill="none" stroke="#183244" stroke-width="1" stroke-dasharray="3 3"/>

      <!-- Crisp center telemetry readout -->
      <text x="970" y="171" text-anchor="middle" class="mono blink" font-size="9.5" letter-spacing="1.6" fill="{CYAN}">LC STREAK</text>
      <text x="970" y="205" text-anchor="middle" class="sans" font-size="38" font-weight="800" fill="{EMERALD}">{streak}</text>
      <text x="970" y="224" text-anchor="middle" class="mono" font-size="9.5" letter-spacing="1.4" fill="{SUBTEXT}">{solved} SOLVED · {stars}★</text>

      <!-- Corner callout pills flanking radar -->
      <rect x="758" y="88" width="96" height="24" rx="5" fill="#08121c" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
      <text x="806" y="104" text-anchor="middle" class="mono" font-size="10" fill="{EMERALD}">AI // LLM</text>

      <rect x="1084" y="88" width="84" height="24" rx="5" fill="#08121c" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
      <text x="1126" y="104" text-anchor="middle" class="mono" font-size="10" fill="{CYAN}">RUST</text>

      <rect x="754" y="274" width="100" height="24" rx="5" fill="#08121c" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
      <text x="804" y="290" text-anchor="middle" class="mono" font-size="10" fill="{VIOLET}">AGENTS</text>

      <rect x="1080" y="274" width="88" height="24" rx="5" fill="#08121c" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
      <text x="1124" y="290" text-anchor="middle" class="mono" font-size="10" fill="{AMBER}">DSA</text>
    </g>

    <!-- Bottom telemetry strip -->
    <text x="54" y="348" class="mono" font-size="10.5" letter-spacing="1.2" fill="{MUTED}">PROTOCOL: <tspan fill="{SUBTEXT}">ZERO-NOISE HUD v2.0</tspan>  ·  TELEMETRY: <tspan fill="{EMERALD}">LIVE AUTO-SYNC</tspan></text>
    <text x="1146" y="348" text-anchor="end" class="mono" font-size="10.5" letter-spacing="1.2" fill="{MUTED}">SYNC: <tspan fill="{SUBTEXT}">{esc(data["updated_utc"])}</tspan></text>
  </g>

  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="18" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
  {corner_brackets(14, 58, w - 28, h - 72, size=14, color=EMERALD, opacity=0.5)}
</svg>
"""


def render_nav_button(label: str, accent: str, icon_svg: str, width: int = 162) -> str:
    h = 44
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{h}" viewBox="0 0 {width} {h}" role="img" aria-label="{esc(label)}">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#0f1826"/>
      <stop offset="100%" stop-color="#070c14"/>
    </linearGradient>
  </defs>
  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{h - 1.5}" rx="10" fill="url(#bg)" stroke="{BORDER_BRIGHT}" stroke-width="1.1"/>
  <rect x="0.75" y="10" width="3" height="24" rx="1.5" fill="{accent}"/>
  <g transform="translate(16, 13)" color="{accent}">{icon_svg}</g>
  <text x="44" y="26.5" font-family="{MONO}" font-size="11.5" font-weight="600" letter-spacing="1.1" fill="{TEXT}">{esc(label)}</text>
  <path d="M{width - 16},16 L{width - 10},22 L{width - 16},28" fill="none" stroke="{accent}" stroke-width="1.5" stroke-opacity="0.65" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def render_nav_buttons() -> dict[str, str]:
    icons = {
        "nav-email.svg": (
            "EMAIL",
            EMERALD,
            '<rect x="1" y="3" width="16" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M1.5 4.5 L9 10 L16.5 4.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/>',
        ),
        "nav-linkedin.svg": (
            "LINKEDIN",
            "#38bdf8",
            '<rect x="1.5" y="1.5" width="15" height="15" rx="3" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="5.5" cy="5.8" r="1.2" fill="currentColor"/><path d="M5.5 8.5 V13 M9 13 V8.5 M9 10.5 C9 8.6 12.8 8.6 12.8 10.6 V13" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
        ),
        "nav-leetcode.svg": (
            "LEETCODE",
            AMBER,
            '<path d="M11.5 2 L5 9 L11.5 16 M8.5 9 H15.5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
        ),
        "nav-x.svg": (
            "X / TWIT",
            TEXT,
            '<path d="M3 2.5 L15 15.5 M15 2.5 L3 15.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
        ),
        "nav-instagram.svg": (
            "INSTA",
            "#f472b6",
            '<rect x="2" y="2" width="14" height="14" rx="4" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="9" cy="9" r="3.2" fill="none" stroke="currentColor" stroke-width="1.5"/><circle cx="13" cy="5" r="0.9" fill="currentColor"/>',
        ),
        "nav-discord.svg": (
            "DISCORD",
            VIOLET,
            '<path d="M3.5 5.5 C6 4 12 4 14.5 5.5 L15.5 12.5 C13.5 14 12 14.2 11 13.5 L10 12.2 C9.3 12.4 8.7 12.4 8 12.2 L7 13.5 C6 14.2 4.5 14 2.5 12.5 Z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/><circle cx="6.8" cy="9.2" r="1.1" fill="currentColor"/><circle cx="11.2" cy="9.2" r="1.1" fill="currentColor"/>',
        ),
        "nav-backup.svg": (
            "ALT GH",
            CYAN,
            '<circle cx="9" cy="9" r="7" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M6.5 13 V11 C5 11.4 4.5 10.2 4 9.7 M11.5 13 V10.5 C11.5 9.8 11.2 9.4 10.8 9.2 C12.2 9 13.5 8.5 13.5 6.8 C13.5 6.2 13.2 5.6 12.8 5.2 L12.9 3.8 C12 3.8 11.3 4.3 11 4.6 C9.7 4.3 8.3 4.3 7 4.6 C6.7 4.3 6 3.8 5.1 3.8 L5.2 5.2 C4.8 5.6 4.5 6.2 4.5 6.8 C4.5 8.5 5.8 9 7.2 9.2 C6.8 9.4 6.5 9.8 6.5 10.5" fill="none" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>',
        ),
    }
    return {fname: render_nav_button(label, color, icon) for fname, (label, color, icon) in icons.items()}


def chip_row(items: list[tuple[str, str]], x: int, y: int) -> str:
    out = []
    cx = x
    for label, color in items:
        cw = max(56, len(label) * 7.6 + 22)
        out.append(
            f'<rect x="{cx:.1f}" y="{y}" width="{cw:.1f}" height="24" rx="5" fill="#07121b" stroke="{color}" stroke-opacity="0.45" stroke-width="1"/>'
            f'<text x="{cx + cw / 2:.1f}" y="{y + 15.5}" text-anchor="middle" font-family="{MONO}" font-size="10" font-weight="600" letter-spacing="0.7" fill="{color}">{esc(label)}</text>'
        )
        cx += cw + 8
    return "".join(out)


def render_helldive_flagship(data: dict[str, Any]) -> str:
    stars = data["github"]["repo_stars"].get("HellDive", 3)
    w, h = 1200, 256
    chips = [
        ("RUST 1.100.1", EMERALD),
        ("TAURI V2", CYAN),
        ("SOLIDJS", "#38bdf8"),
        ("12 CRATES", VIOLET),
        ("196 TESTS", EMERALD),
        ("4.55 MiB", AMBER),
    ]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="HellDive — Flagship Project">
  {common_defs()}
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes flow {{ from {{ stroke-dashoffset: 36; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.4; }} }}
    .pulse-line {{ stroke-dasharray: 6 6; animation: flow 1.6s linear infinite; }}
    .live-dot {{ animation: pulse 2s ease-in-out infinite; }}
  </style>

  <clipPath id="hdClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  <g clip-path="url(#hdClip)">
    <rect width="{w}" height="{h}" fill="url(#panelGrad)"/>
    <rect width="{w}" height="{h}" fill="url(#dotGrid)"/>
    <ellipse cx="180" cy="128" rx="340" ry="200" fill="url(#glowEmerald)"/>
    <ellipse cx="980" cy="128" rx="280" ry="180" fill="url(#glowCyan)"/>

    <!-- Left glowing spine -->
    <rect x="0" y="28" width="4.5" height="{h - 56}" rx="2" fill="url(#emeraldCyan)"/>

    <!-- Flagship header badges -->
    <g transform="translate(42, 30)">
      <rect x="0" y="0" width="214" height="24" rx="5" fill="#06281c" stroke="{EMERALD}" stroke-opacity="0.65" stroke-width="1"/>
      <circle class="live-dot" cx="14" cy="12" r="3.5" fill="{EMERALD}"/>
      <text x="26" y="16" class="mono" font-size="10.2" font-weight="700" letter-spacing="1.2" fill="{EMERALD}">FLAGSHIP  ·  01  //  ON TOP</text>

      <rect x="224" y="0" width="96" height="24" rx="5" fill="#0b1622" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
      <text x="272" y="16" text-anchor="middle" class="mono" font-size="10.2" fill="{AMBER}">★ {stars} STARS</text>

      <rect x="330" y="0" width="114" height="24" rx="5" fill="#0b1622" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
      <text x="387" y="16" text-anchor="middle" class="mono" font-size="10.2" fill="{SUBTEXT}">APACHE-2.0</text>
    </g>

    <!-- Project Title + Tagline -->
    <text x="42" y="106" class="sans" font-size="44" font-weight="800" letter-spacing="-1" fill="{TEXT}">HellDive</text>
    <text x="226" y="100" class="mono" font-size="12" fill="{CYAN}">isitOmYESITIS/HellDive  ↗</text>

    <text x="42" y="140" class="sans" font-size="16" fill="#cbd5e1">Open-source, model-agnostic, privacy-first <tspan fill="{EMERALD}" font-weight="600">Windows 10/11 desktop agent</tspan>.</text>
    <text x="42" y="165" class="sans" font-size="15" fill="{SUBTEXT}">Zero Python · zero telemetry · pure Rust safety boundary with BYO or local LLMs.</text>

    <!-- Spec chips -->
    {chip_row(chips, 42, 196)}

    <!-- Right Blueprint Architecture Schematic -->
    <g transform="translate(650, 28)">
      <rect x="0" y="0" width="510" height="200" rx="12" fill="#050a11" fill-opacity="0.92" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
      <rect x="0" y="0" width="510" height="30" rx="12" fill="#0a1521"/>
      <rect x="0" y="18" width="510" height="12" fill="#0a1521"/>
      <line x1="0" y1="30" x2="510" y2="30" stroke="{BORDER}" stroke-width="1"/>
      <text x="16" y="19" class="mono" font-size="10" letter-spacing="1.2" fill="{CYAN}">ARCHITECTURE // FAIL-CLOSED PIPELINE</text>
      <text x="494" y="19" text-anchor="end" class="mono" font-size="9.5" fill="{EMERALD}">ZERO-I/O GATE</text>

      <!-- Connecting animated flow lines -->
      <line x1="118" y1="96" x2="144" y2="96" stroke="{EMERALD}" stroke-width="2" class="pulse-line"/>
      <line x1="242" y1="96" x2="268" y2="96" stroke="{CYAN}" stroke-width="2" class="pulse-line"/>
      <line x1="366" y1="96" x2="392" y2="96" stroke="{EMERALD}" stroke-width="2" class="pulse-line"/>

      <!-- Arrow heads -->
      <polygon points="144,96 137,92 137,100" fill="{EMERALD}"/>
      <polygon points="268,96 261,92 261,100" fill="{CYAN}"/>
      <polygon points="392,96 385,92 385,100" fill="{EMERALD}"/>

      <!-- 4 pipeline nodes -->
      <g>
        <rect x="20" y="64" width="98" height="64" rx="8" fill="#0a1623" stroke="{CYAN}" stroke-opacity="0.55" stroke-width="1.2"/>
        <text x="69" y="90" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="{CYAN}">WIN32/UIA</text>
        <text x="69" y="109" text-anchor="middle" class="mono" font-size="9" fill="{SUBTEXT}">GDI + Hooks</text>

        <rect x="144" y="64" width="98" height="64" rx="8" fill="#0a1623" stroke="{VIOLET}" stroke-opacity="0.55" stroke-width="1.2"/>
        <text x="193" y="90" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="{VIOLET}">PRIVACY</text>
        <text x="193" y="109" text-anchor="middle" class="mono" font-size="9" fill="{SUBTEXT}">Mask &amp; Scrub</text>

        <rect x="268" y="64" width="98" height="64" rx="8" fill="#062319" stroke="{EMERALD}" stroke-opacity="0.85" stroke-width="1.4"/>
        <text x="317" y="90" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="{EMERALD}">GATE L1-L4</text>
        <text x="317" y="109" text-anchor="middle" class="mono" font-size="9" fill="#b7f7de">Deny &gt; Ask</text>

        <rect x="392" y="64" width="98" height="64" rx="8" fill="#0a1623" stroke="{AMBER}" stroke-opacity="0.55" stroke-width="1.2"/>
        <text x="441" y="90" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="{AMBER}">MODES</text>
        <text x="441" y="109" text-anchor="middle" class="mono" font-size="9" fill="{SUBTEXT}">Guide / Drive</text>
      </g>

      <!-- Bottom guardrail footer inside blueprint -->
      <line x1="16" y1="154" x2="494" y2="154" stroke="{BORDER}" stroke-width="1"/>
      <circle cx="24" cy="176" r="3" fill="{EMERALD}"/>
      <text x="35" y="180" class="mono" font-size="9.5" fill="{SUBTEXT}">KILL SWITCH: <tspan fill="{TEXT}">Esc × 2</tspan></text>
      <text x="196" y="180" class="mono" font-size="9.5" fill="{SUBTEXT}">UI: <tspan fill="{CYAN}">WDA_EXCLUDEFROMCAPTURE</tspan></text>
      <text x="494" y="180" text-anchor="end" class="mono" font-size="9.5" fill="{EMERALD}">OLLAMA / BYO KEY</text>
    </g>
  </g>

  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{EMERALD}" stroke-opacity="0.45" stroke-width="1.2"/>
  {corner_brackets(10, 10, w - 20, h - 20, size=14, color=EMERALD, opacity=0.7)}
</svg>
"""


def render_project_card(
    *,
    slot: str,
    title: str,
    subtitle: str,
    desc1: str,
    desc2: str,
    badge_text: str,
    accent: str,
    secondary: str,
    chips: list[str],
    schematic_svg: str,
) -> str:
    w, h = 388, 266
    chip_elems = []
    cx = 22
    for c in chips:
        cw = max(46, len(c) * 7.2 + 18)
        chip_elems.append(
            f'<rect x="{cx:.1f}" y="218" width="{cw:.1f}" height="22" rx="4" fill="#07121b" stroke="{accent}" stroke-opacity="0.4" stroke-width="1"/>'
            f'<text x="{cx + cw / 2:.1f}" y="232.5" text-anchor="middle" font-family="{MONO}" font-size="9.4" font-weight="600" fill="{accent}">{esc(c)}</text>'
        )
        cx += cw + 7

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}">
  {common_defs()}
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes dashMove {{ from {{ stroke-dashoffset: 24; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes sweep {{ 0% {{ transform: translateY(0px); opacity: 0.7; }} 50% {{ transform: translateY(44px); opacity: 0.2; }} 100% {{ transform: translateY(0px); opacity: 0.7; }} }}
    .dash-flow {{ stroke-dasharray: 4 4; animation: dashMove 1.4s linear infinite; }}
    .id-scan {{ animation: sweep 2.8s ease-in-out infinite; }}
  </style>
  <clipPath id="pc"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14"/></clipPath>
  <g clip-path="url(#pc)">
    <rect width="{w}" height="{h}" fill="url(#panelGrad)"/>
    <rect width="{w}" height="{h}" fill="url(#dotGrid)" opacity="0.75"/>
    <ellipse cx="194" cy="0" rx="220" ry="120" fill="{accent}" fill-opacity="0.09"/>
    <rect x="0" y="0" width="{w}" height="3" fill="{accent}" fill-opacity="0.85"/>

    <!-- Top meta row -->
    <text x="22" y="29" class="mono" font-size="9.8" font-weight="600" letter-spacing="1.1" fill="{accent}">{esc(slot)}</text>
    <rect x="{w - 94}" y="14" width="72" height="21" rx="5" fill="#08131d" stroke="{secondary}" stroke-opacity="0.45" stroke-width="1"/>
    <text x="{w - 58}" y="28" text-anchor="middle" class="mono" font-size="9.5" fill="{secondary}">{esc(badge_text)}</text>

    <!-- Bespoke mini schematic frame -->
    <rect x="22" y="44" width="{w - 44}" height="74" rx="9" fill="#050a11" stroke="{BORDER}" stroke-width="1"/>
    {schematic_svg}

    <!-- Title + Subtitle + Description -->
    <text x="22" y="148" class="sans" font-size="22" font-weight="800" letter-spacing="-0.4" fill="{TEXT}">{esc(title)}</text>
    <text x="22" y="166" class="mono" font-size="9.6" fill="{MUTED}">{esc(subtitle)}</text>
    <text x="22" y="188" class="sans" font-size="13" fill="#cbd5e1">{esc(desc1)}</text>
    <text x="22" y="206" class="sans" font-size="13" fill="{SUBTEXT}">{esc(desc2)}</text>

    {"".join(chip_elems)}
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="14" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.1"/>
  {corner_brackets(8, 8, w - 16, h - 16, size=10, color=accent, opacity=0.55)}
</svg>
"""


def render_sub_cards(data: dict[str, Any]) -> dict[str, str]:
    stars = data["github"]["repo_stars"]
    conduit_stars = stars.get("C.O.N.D.U.I.T", 1)
    efi_stars = stars.get("Lenovo-LOQ-15IRX9-EFI", 4)

    conduit_schematic = f"""
      <g>
        <line x1="106" y1="81" x2="148" y2="81" stroke="{VIOLET}" stroke-width="1.8" class="dash-flow"/>
        <line x1="238" y1="81" x2="280" y2="81" stroke="{CYAN}" stroke-width="1.8" class="dash-flow"/>
        <rect x="38" y="61" width="68" height="40" rx="6" fill="#131026" stroke="{VIOLET}" stroke-opacity="0.75"/>
        <text x="72" y="79" text-anchor="middle" class="mono" font-size="8.6" font-weight="700" fill="{VIOLET}">STAGE 1</text>
        <text x="72" y="92" text-anchor="middle" class="mono" font-size="7.8" fill="{SUBTEXT}">GATHER</text>

        <rect x="148" y="61" width="90" height="40" rx="6" fill="#0d1828" stroke="{CYAN}" stroke-opacity="0.75"/>
        <text x="193" y="79" text-anchor="middle" class="mono" font-size="8.6" font-weight="700" fill="{CYAN}">STAGE 2</text>
        <text x="193" y="92" text-anchor="middle" class="mono" font-size="7.8" fill="{SUBTEXT}">PEER EVAL</text>

        <rect x="280" y="61" width="70" height="40" rx="6" fill="#072219" stroke="{EMERALD}" stroke-opacity="0.8"/>
        <text x="315" y="79" text-anchor="middle" class="mono" font-size="8.6" font-weight="700" fill="{EMERALD}">STAGE 3</text>
        <text x="315" y="92" text-anchor="middle" class="mono" font-size="7.8" fill="#b8f7de">SYNTH</text>
      </g>"""

    efi_schematic = f"""
      <g>
        <line x1="128" y1="81" x2="156" y2="81" stroke="{EMERALD}" stroke-width="1.6" class="dash-flow"/>
        <line x1="230" y1="81" x2="258" y2="81" stroke="{EMERALD}" stroke-width="1.6" class="dash-flow"/>
        <rect x="38" y="59" width="90" height="44" rx="6" fill="#081a14" stroke="{EMERALD}" stroke-opacity="0.6"/>
        <text x="83" y="78" text-anchor="middle" class="mono" font-size="8.5" font-weight="700" fill="{TEXT}">i5-13450HX</text>
        <text x="83" y="93" text-anchor="middle" class="mono" font-size="7.8" fill="{EMERALD}">RTX 3050 · 16G</text>

        <rect x="156" y="59" width="74" height="44" rx="6" fill="#0a241b" stroke="{EMERALD}" stroke-opacity="0.9"/>
        <text x="193" y="78" text-anchor="middle" class="mono" font-size="9" font-weight="700" fill="{EMERALD}">OPENCORE</text>
        <text x="193" y="93" text-anchor="middle" class="mono" font-size="7.5" fill="{SUBTEXT}">ACPI / KEXTS</text>

        <rect x="258" y="59" width="92" height="44" rx="6" fill="#081722" stroke="{CYAN}" stroke-opacity="0.65"/>
        <text x="304" y="78" text-anchor="middle" class="mono" font-size="8.5" font-weight="700" fill="{CYAN}">macOS 15.8.3</text>
        <text x="304" y="93" text-anchor="middle" class="mono" font-size="7.8" fill="{SUBTEXT}">SEQUOIA BOOT</text>
      </g>"""

    hhgoa_schematic = f"""
      <g>
        <rect x="38" y="56" width="110" height="50" rx="7" fill="#081824" stroke="{CYAN}" stroke-opacity="0.65"/>
        <circle cx="64" cy="81" r="13" fill="none" stroke="{EMERALD}" stroke-width="1.6"/>
        <circle cx="64" cy="78" r="4" fill="{CYAN}"/>
        <path d="M55 91 Q64 83 73 91" fill="none" stroke="{CYAN}" stroke-width="1.5" stroke-linecap="round"/>
        <line x1="86" y1="73" x2="136" y2="73" stroke="{EMERALD}" stroke-width="2" stroke-linecap="round"/>
        <line x1="86" y1="82" x2="128" y2="82" stroke="{SUBTEXT}" stroke-width="1.5" stroke-linecap="round"/>
        <line x1="86" y1="91" x2="120" y2="91" stroke="{MUTED}" stroke-width="1.5" stroke-linecap="round"/>
        <line class="id-scan" x1="40" y1="59" x2="146" y2="59" stroke="{EMERALD}" stroke-width="1.5"/>

        <text x="256" y="75" text-anchor="middle" class="mono" font-size="9.5" font-weight="700" fill="{AMBER}">#FRAMEINGOA // 2026</text>
        <text x="256" y="92" text-anchor="middle" class="mono" font-size="8.2" fill="{SUBTEXT}">hh-goa-builder-id-tawny</text>
        <text x="256" y="104" text-anchor="middle" class="mono" font-size="7.6" fill="{CYAN}">.vercel.app  ↗</text>
      </g>"""

    return {
        "card-conduit.svg": render_project_card(
            slot="02 // AI ORCHESTRATION",
            title="C.O.N.D.U.I.T",
            subtitle="Omkmakwana-SUPPORT/C.O.N.D.U.I.T  ↗",
            desc1="Cross-model AI bus routing queries across",
            desc2="agents with blind peer ranking & synthesis.",
            badge_text=f"★ {conduit_stars} STAR",
            accent=VIOLET,
            secondary=AMBER,
            chips=["PYTHON", "FASTAPI", "REACT 19", "LLMs"],
            schematic_svg=conduit_schematic,
        ),
        "card-efi.svg": render_project_card(
            slot="03 // BARE-METAL EFI",
            title="Lenovo-LOQ-EFI",
            subtitle="Omkmakwana-SUPPORT/Lenovo-LOQ-15IRX9-EFI ↗",
            desc1="Hardware-specific OpenCore EFI booting",
            desc2="macOS Sequoia 15.8.3 on Intel 13th Gen.",
            badge_text=f"★ {efi_stars} STARS",
            accent=EMERALD,
            secondary=AMBER,
            chips=["OPENCORE", "ASL", "RTL8852BE", "15.8.3"],
            schematic_svg=efi_schematic,
        ),
        "card-hhgoa.svg": render_project_card(
            slot="04 // LIVE WEB APP",
            title="HHGoa-Builder-ID",
            subtitle="Omkmakwana-SUPPORT/HHGoa-Builder-ID  ↗",
            desc1="Official Hacker House Goa 2026 frame &",
            desc2="Builder ID generator with Web Audio themes.",
            badge_text="LIVE ↗",
            accent=CYAN,
            secondary=EMERALD,
            chips=["JS", "HTML5", "CSS3", "VERCEL"],
            schematic_svg=hhgoa_schematic,
        ),
    }


def render_leetcode_hud(data: dict[str, Any]) -> str:
    lc = data["leetcode"]
    streak = lc["streak"]
    active_days = lc["total_active_days"]
    ranking = lc["ranking"]
    solved = lc["solved_all"]
    easy = lc["solved_easy"]
    med = lc["solved_medium"]
    hard = lc["solved_hard"]
    t_easy = lc.get("total_easy", 900)
    t_med = lc.get("total_medium", 1900)
    t_hard = lc.get("total_hard", 850)
    calendar: dict[str, int] = lc.get("calendar") or {}
    total_subs = sum(int(v) for v in calendar.values()) if calendar else solved
    hard_ratio = (hard / solved * 100.0) if solved else 0.0
    cur_streak = compute_current_streak(calendar, streak)

    w, h = 1200, 418

    # Circular streak arc (r=62, circumference ~ 389.56)
    r = 62
    circ = 2 * math.pi * r
    pct = min(1.0, max(0.05, streak / 365.0))
    dash = circ * pct
    # Tip angle starts at -90 deg (top)
    angle = -math.pi / 2 + 2 * math.pi * pct
    cx_ring, cy_ring = 152, 134
    tip_x = cx_ring + r * math.cos(angle)
    tip_y = cy_ring + r * math.sin(angle)

    # Progress bars helper
    def diff_bar(label: str, count: int, total: int, color: str, y_pos: int) -> str:
        bw = 420
        fill_w = max(8, min(bw, bw * (count / max(total, 1))))
        pct_val = count / max(total, 1) * 100
        return (
            f'<text x="394" y="{y_pos}" class="mono" font-size="11" font-weight="700" letter-spacing="1.2" fill="{color}">{label}</text>'
            f'<text x="814" y="{y_pos}" text-anchor="end" class="mono" font-size="12" fill="{TEXT}"><tspan font-weight="700" fill="{color}">{count}</tspan><tspan fill="{MUTED}"> / {total}  ({pct_val:.1f}%)</tspan></text>'
            f'<rect x="394" y="{y_pos + 8}" width="{bw}" height="9" rx="4.5" fill="#152536"/>'
            f'<rect x="394" y="{y_pos + 8}" width="{fill_w:.1f}" height="9" rx="4.5" fill="{color}"/>'
        )

    # Build real 52-week submission heatmap
    date_counts: dict[dt.date, int] = {}
    for ts_str, cnt in calendar.items():
        d = dt.datetime.fromtimestamp(int(ts_str), tz=dt.timezone.utc).date()
        date_counts[d] = date_counts.get(d, 0) + int(cnt)

    today = dt.datetime.now(dt.timezone.utc).date()
    # Align end to current week's Saturday (Sunday-start grid)
    end_date = today + dt.timedelta(days=(5 - today.weekday()) % 7)
    start_date = end_date - dt.timedelta(days=53 * 7 - 1)

    cell = 14
    gap = 4.5
    grid_x0 = 132
    grid_y0 = 250
    cells_svg = []
    month_labels = []
    seen_months: set[tuple[int, int]] = set()
    last_label_col = -99
    month_names = ["", "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

    for col in range(53):
        col_date_top = start_date + dt.timedelta(days=col * 7)
        key = (col_date_top.year, col_date_top.month)
        if key not in seen_months and col < 51 and (col - last_label_col) >= 3:
            seen_months.add(key)
            last_label_col = col
            month_labels.append(
                f'<text x="{grid_x0 + col * (cell + gap):.1f}" y="{grid_y0 - 9}" class="mono" font-size="9" fill="{MUTED}">{month_names[col_date_top.month]}</text>'
            )
        for row in range(7):
            d = start_date + dt.timedelta(days=col * 7 + row)
            if d > today:
                continue
            cnt = date_counts.get(d, 0)
            if cnt == 0:
                fill = "#0e1722"
                extra = ""
            elif cnt == 1:
                fill = "#065f46"
                extra = ""
            elif cnt <= 3:
                fill = "#059669"
                extra = ""
            elif cnt <= 7:
                fill = "#10b981"
                extra = ""
            else:
                fill = EMERALD
                extra = f' stroke="{CYAN}" stroke-opacity="0.55" stroke-width="0.6"'
            rx_x = grid_x0 + col * (cell + gap)
            ry_y = grid_y0 + row * (cell + gap)
            cells_svg.append(
                f'<rect x="{rx_x:.1f}" y="{ry_y:.1f}" width="{cell}" height="{cell}" rx="3" fill="{fill}"{extra}><title>{d.isoformat()}: {cnt} submission(s)</title></rect>'
            )

    day_labels = [
        f'<text x="{grid_x0 - 10}" y="{grid_y0 + r_idx * (cell + gap) + 10.5:.1f}" text-anchor="end" class="mono" font-size="8.5" fill="{MUTED}">{lbl}</text>'
        for r_idx, lbl in [(1, "MON"), (3, "WED"), (5, "FRI")]
    ]

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="LeetCode Telemetry — {streak} Day Streak">
  {common_defs()}
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes ringPulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.65; }} }}
    .ring-glow {{ animation: ringPulse 2.8s ease-in-out infinite; }}
  </style>
  <clipPath id="lcClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  <g clip-path="url(#lcClip)">
    <rect width="{w}" height="{h}" fill="url(#panelGrad)"/>
    <rect width="{w}" height="{h}" fill="url(#fineGrid)" opacity="0.45"/>
    <ellipse cx="160" cy="130" rx="220" ry="180" fill="url(#glowEmerald)"/>

    <!-- Header bar -->
    <rect x="0" y="0" width="{w}" height="40" fill="#070d16" fill-opacity="0.85"/>
    <line x1="0" y1="40" x2="{w}" y2="40" stroke="{BORDER}" stroke-width="1"/>
    <text x="28" y="25" class="mono" font-size="11.5" font-weight="700" letter-spacing="1.4" fill="{AMBER}">◈ LEETCODE STREAK TELEMETRY  <tspan fill="{MUTED}">//</tspan>  <tspan fill="{TEXT}">u/{esc(lc["username"])}</tspan></text>
    <text x="{w - 28}" y="25" text-anchor="end" class="mono" font-size="10.5" fill="{SUBTEXT}">GLOBAL RANK <tspan fill="{CYAN}" font-weight="700">#{ranking:,}</tspan>  ·  AUTO-UPDATED VIA GRAPHQL</text>

    <!-- Orbital Streak Ring -->
    <circle cx="{cx_ring}" cy="{cy_ring}" r="{r}" fill="none" stroke="#122230" stroke-width="10"/>
    <circle class="ring-glow" cx="{cx_ring}" cy="{cy_ring}" r="{r}" fill="none" stroke="url(#emeraldCyan)" stroke-width="10" stroke-linecap="round"
            stroke-dasharray="{dash:.2f} {circ:.2f}" transform="rotate(-90 {cx_ring} {cy_ring})" filter="url(#softGlow)"/>
    <circle cx="{tip_x:.2f}" cy="{tip_y:.2f}" r="5.5" fill="{TEXT}" filter="url(#softGlow)"/>
    <text x="{cx_ring}" y="{cy_ring - 16}" text-anchor="middle" class="mono" font-size="9.5" letter-spacing="1.4" fill="{CYAN}">MAX STREAK</text>
    <text x="{cx_ring}" y="{cy_ring + 20}" text-anchor="middle" class="sans" font-size="42" font-weight="800" fill="{EMERALD}">{streak}</text>
    <text x="{cx_ring}" y="{cy_ring + 36}" text-anchor="middle" class="mono" font-size="9.5" letter-spacing="1.5" fill="{SUBTEXT}">DAYS</text>

    <!-- Active days chip below ring -->
    <rect x="66" y="206" width="172" height="22" rx="5" fill="#062319" stroke="{EMERALD}" stroke-opacity="0.4" stroke-width="1"/>
    <text x="152" y="221" text-anchor="middle" class="mono" font-size="9.8" fill="{EMERALD}">● {active_days} ACTIVE DAYS</text>

    <!-- Divider -->
    <line x1="258" y1="58" x2="258" y2="218" stroke="{BORDER}" stroke-width="1"/>

    <!-- Solved Big Readout -->
    <text x="326" y="90" text-anchor="middle" class="mono" font-size="10" letter-spacing="1.3" fill="{MUTED}">SOLVED</text>
    <text x="326" y="146" text-anchor="middle" class="sans" font-size="52" font-weight="800" fill="{TEXT}">{solved}</text>
    <text x="326" y="168" text-anchor="middle" class="mono" font-size="10" fill="{CYAN}">/{t_easy + t_med + t_hard:,} TOTAL</text>
    <rect x="278" y="182" width="96" height="24" rx="5" fill="#171022" stroke="{ROSE}" stroke-opacity="0.45" stroke-width="1"/>
    <text x="326" y="198" text-anchor="middle" class="mono" font-size="9.6" fill="{ROSE}">{hard_ratio:.1f}% HARD</text>

    <!-- Difficulty Bars -->
    {diff_bar("EASY", easy, t_easy, EMERALD, 78)}
    {diff_bar("MEDIUM", med, t_med, AMBER, 130)}
    {diff_bar("HARD", hard, t_hard, ROSE, 182)}

    <!-- Right mini metrics panel -->
    <g transform="translate(850, 58)">
      <rect x="0" y="0" width="320" height="158" rx="10" fill="#060c13" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
      <text x="18" y="25" class="mono" font-size="9.8" letter-spacing="1.2" fill="{CYAN}">SIGNAL DIAGNOSTICS</text>
      <line x1="18" y1="34" x2="302" y2="34" stroke="{BORDER}" stroke-width="1"/>

      <text x="18" y="60" class="mono" font-size="10.5" fill="{SUBTEXT}">CURRENT STREAK</text>
      <text x="302" y="60" text-anchor="end" class="mono" font-size="12" font-weight="700" fill="{EMERALD}">{cur_streak} {"DAY" if cur_streak == 1 else "DAYS"}</text>

      <text x="18" y="88" class="mono" font-size="10.5" fill="{SUBTEXT}">PEAK STREAK</text>
      <text x="302" y="88" text-anchor="end" class="mono" font-size="12" font-weight="700" fill="{TEXT}">{streak} {"DAY" if streak == 1 else "DAYS"}</text>

      <text x="18" y="116" class="mono" font-size="10.5" fill="{SUBTEXT}">YEARLY SUBMISSIONS</text>
      <text x="302" y="116" text-anchor="end" class="mono" font-size="12" font-weight="700" fill="{CYAN}">{total_subs:,}</text>

      <text x="18" y="144" class="mono" font-size="10.5" fill="{SUBTEXT}">HARD / MEDIUM SHARE</text>
      <text x="302" y="144" text-anchor="end" class="mono" font-size="12" font-weight="700" fill="{AMBER}">{((hard + med) / max(solved, 1) * 100):.1f}%</text>
    </g>

    <!-- Heatmap container -->
    <line x1="28" y1="226" x2="{w - 28}" y2="226" stroke="{BORDER}" stroke-width="1" stroke-opacity="0.7"/>
    <text x="28" y="294" class="mono" font-size="9.5" letter-spacing="1.2" fill="{SUBTEXT}">52-WEEK</text>
    <text x="28" y="309" class="mono" font-size="9.5" letter-spacing="1.2" fill="{EMERALD}">HEATMAP</text>
    {"".join(month_labels)}
    {"".join(day_labels)}
    {"".join(cells_svg)}

    <!-- Heatmap legend -->
    <g transform="translate(1038, 389)">
      <text x="-8" y="10" text-anchor="end" class="mono" font-size="8.5" fill="{MUTED}">LESS</text>
      <rect x="0" y="1" width="11" height="11" rx="2" fill="#0e1722"/>
      <rect x="14" y="1" width="11" height="11" rx="2" fill="#065f46"/>
      <rect x="28" y="1" width="11" height="11" rx="2" fill="#059669"/>
      <rect x="42" y="1" width="11" height="11" rx="2" fill="#10b981"/>
      <rect x="56" y="1" width="11" height="11" rx="2" fill="{EMERALD}"/>
      <text x="74" y="10" class="mono" font-size="8.5" fill="{MUTED}">MORE</text>
    </g>
    <text x="132" y="399" class="mono" font-size="9" fill="{MUTED}">SYNCED: {esc(data["updated_utc"])}  ·  SOURCE: leetcode.com/graphql</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
  {corner_brackets(10, 48, w - 20, h - 58, size=12, color=AMBER, opacity=0.45)}
</svg>
"""


def render_neural_stack() -> str:
    w, h = 1200, 318

    quads = [
        (
            26,
            56,
            "01 // AI & INTELLIGENCE",
            VIOLET,
            ["Python", "PyTorch", "LLMs", "FastAPI", "Pydantic", "Multi-Agent", "Uvicorn"],
        ),
        (
            620,
            56,
            "02 // SYSTEMS & NATIVE",
            EMERALD,
            ["Rust", "C", "Tauri v2", "OpenCore", "ASL", "Linux", "Docker", "Git"],
        ),
        (
            26,
            184,
            "03 // FULL-STACK WEB",
            CYAN,
            ["TypeScript", "JavaScript", "SolidJS", "React 19", "MERN", "MEAN", "Java", "HTML5", "CSS3"],
        ),
        (
            620,
            184,
            "04 // DATA & TOOLING",
            AMBER,
            ["SQL", "PostgreSQL", "MySQL", "MongoDB", "SQLite", "Tailwind", "Vite", "Vercel"],
        ),
    ]

    total_tech = sum(len(q[4]) for q in quads)
    panels_svg = []
    for qx, qy, qtitle, qcolor, items in quads:
        pw, ph = 554, 110
        pills = []
        px = qx + 18
        py = qy + 44
        for item in items:
            iw = max(52, len(item) * 7.2 + 20)
            if px + iw > qx + pw - 14:
                px = qx + 18
                py += 31
            pills.append(
                f'<rect x="{px:.1f}" y="{py}" width="{iw:.1f}" height="24" rx="5" fill="#060e16" stroke="{qcolor}" stroke-opacity="0.48" stroke-width="1"/>'
                f'<text x="{px + iw / 2:.1f}" y="{py + 15.5}" text-anchor="middle" class="mono" font-size="10" font-weight="600" fill="{TEXT}">{esc(item)}</text>'
            )
            px += iw + 7

        panels_svg.append(
            f'<rect x="{qx}" y="{qy}" width="{pw}" height="{ph}" rx="11" fill="#08101a" stroke="{BORDER_BRIGHT}" stroke-width="1"/>'
            f'<rect x="{qx}" y="{qy + 18}" width="3.5" height="74" rx="1.75" fill="{qcolor}"/>'
            f'<text x="{qx + 18}" y="{qy + 29}" class="mono" font-size="10.8" font-weight="700" letter-spacing="1.3" fill="{qcolor}">{esc(qtitle)}</text>'
            f'{"".join(pills)}'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Neural Systems Tech Stack Matrix">
  {common_defs()}
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes busFlow {{ from {{ stroke-dashoffset: 32; }} to {{ stroke-dashoffset: 0; }} }}
    .bus {{ stroke-dasharray: 8 8; animation: busFlow 2s linear infinite; }}
  </style>
  <clipPath id="stClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  <g clip-path="url(#stClip)">
    <rect width="{w}" height="{h}" fill="url(#panelGrad)"/>
    <rect width="{w}" height="{h}" fill="url(#dotGrid)" opacity="0.65"/>
    <ellipse cx="600" cy="175" rx="220" ry="130" fill="url(#glowCyan)"/>

    <!-- Header bar -->
    <rect x="0" y="0" width="{w}" height="40" fill="#070d16" fill-opacity="0.85"/>
    <line x1="0" y1="40" x2="{w}" y2="40" stroke="{BORDER}" stroke-width="1"/>
    <text x="28" y="25" class="mono" font-size="11.5" font-weight="700" letter-spacing="1.4" fill="{CYAN}">◈ NEURAL SYSTEMS MATRIX  <tspan fill="{MUTED}">//</tspan>  <tspan fill="{TEXT}">VERIFIED STACK</tspan></text>
    <text x="{w - 28}" y="25" text-anchor="end" class="mono" font-size="10.2" fill="{SUBTEXT}">4 LAYERS  ·  {total_tech} TECHNOLOGIES</text>

    <!-- Animated center circuit bus lines -->
    <line x1="580" y1="111" x2="620" y2="111" stroke="{VIOLET}" stroke-width="1.6" class="bus"/>
    <line x1="580" y1="239" x2="620" y2="239" stroke="{CYAN}" stroke-width="1.6" class="bus"/>
    <line x1="600" y1="111" x2="600" y2="239" stroke="{EMERALD}" stroke-width="1.6" class="bus"/>

    {"".join(panels_svg)}

    <!-- Center diamond hub -->
    <g transform="translate(600, 175)">
      <polygon points="0,-20 20,0 0,20 -20,0" fill="#06121b" stroke="url(#emeraldCyan)" stroke-width="2" filter="url(#softGlow)"/>
      <circle cx="0" cy="0" r="4" fill="{EMERALD}"/>
    </g>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
</svg>
"""


def render_mission_telemetry(data: dict[str, Any]) -> str:
    gh = data["github"]
    langs: dict[str, int] = gh.get("languages") or {}
    total_bytes = max(sum(langs.values()), 1)
    top_langs = sorted(langs.items(), key=lambda kv: kv[1], reverse=True)[:6]

    w, h = 1200, 260

    # Spectrum bar
    bx, by, bw, bh = 468, 108, 326, 16
    bar_segs = []
    cur_x = bx
    for idx, (name, bcnt) in enumerate(top_langs):
        seg_w = max(4.0, bw * (bcnt / total_bytes))
        if idx == len(top_langs) - 1:
            seg_w = (bx + bw) - cur_x
        color = LANG_COLORS.get(name, CYAN)
        bar_segs.append(f'<rect x="{cur_x:.1f}" y="{by}" width="{max(seg_w - 1.5, 2):.1f}" height="{bh}" rx="3" fill="{color}"/>')
        cur_x += seg_w

    # 2-column language legend
    legend_svg = []
    for i, (name, bcnt) in enumerate(top_langs):
        lx = 468 + (i % 2) * 168
        ly = 148 + (i // 2) * 28
        pct = bcnt / total_bytes * 100.0
        color = LANG_COLORS.get(name, CYAN)
        legend_svg.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{color}"/>'
            f'<text x="{lx + 16}" y="{ly}" class="mono" font-size="10.8" fill="{TEXT}">{esc(name)}</text>'
            f'<text x="{lx + 150}" y="{ly}" text-anchor="end" class="mono" font-size="10.5" fill="{SUBTEXT}">{pct:.1f}%</text>'
        )

    def metric_tile(x: int, y: int, label: str, val: str, color: str) -> str:
        return (
            f'<rect x="{x}" y="{y}" width="186" height="66" rx="9" fill="#060d15" stroke="{BORDER_BRIGHT}" stroke-width="1"/>'
            f'<text x="{x + 16}" y="{y + 22}" class="mono" font-size="9.2" letter-spacing="1.1" fill="{MUTED}">{esc(label)}</text>'
            f'<text x="{x + 16}" y="{y + 50}" class="sans" font-size="25" font-weight="800" fill="{color}">{esc(val)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="GitHub Public Telemetry and Mission Status">
  {common_defs()}
  <style>
    .mono {{ font-family: {MONO}; }}
    .sans {{ font-family: {SANS}; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    .pdot {{ animation: pulse 2s ease-in-out infinite; }}
  </style>
  <clipPath id="mtClip"><rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16"/></clipPath>
  <g clip-path="url(#mtClip)">
    <rect width="{w}" height="{h}" fill="url(#panelGrad)"/>
    <rect width="{w}" height="{h}" fill="url(#fineGrid)" opacity="0.4"/>

    <!-- Header bar -->
    <rect x="0" y="0" width="{w}" height="40" fill="#070d16" fill-opacity="0.85"/>
    <line x1="0" y1="40" x2="{w}" y2="40" stroke="{BORDER}" stroke-width="1"/>
    <text x="28" y="25" class="mono" font-size="11.5" font-weight="700" letter-spacing="1.4" fill="{EMERALD}">◈ ORBITAL TELEMETRY  <tspan fill="{MUTED}">//</tspan>  <tspan fill="{TEXT}">PUBLIC DUAL-NODE STATS</tspan></text>
    <text x="{w - 28}" y="25" text-anchor="end" class="mono" font-size="10.2" fill="{MUTED}">NO PRIVATE REPOS EXPOSED  ·  {esc(PRIMARY_USER)} + {esc(BACKUP_USER)}</text>

    <!-- Left 2x2 metric tiles -->
    {metric_tile(28, 60, "PUBLIC STARS", str(gh["total_stars"]), AMBER)}
    <polygon points="184,96 187.2,102.5 194.4,103.5 189.2,108.5 190.4,115.6 184,112.2 177.6,115.6 178.8,108.5 173.6,103.5 180.8,102.5" fill="{AMBER}"/>
    {metric_tile(226, 60, "ORIGINAL BUILDS", str(gh["orig_repos"]), EMERALD)}
    {metric_tile(28, 138, "PUBLIC REPOS", str(gh["total_public_repos"]), CYAN)}
    {metric_tile(226, 138, "FOLLOWERS", str(gh["total_followers"]), VIOLET)}
    <text x="28" y="232" class="mono" font-size="9.5" fill="{MUTED}">ACTIVE SINCE <tspan fill="{TEXT}">{esc(gh["member_since"])}</tspan>  ·  LIVE GITHUB REST API</text>

    <!-- Center Language Spectrum Panel -->
    <rect x="444" y="60" width="374" height="176" rx="10" fill="#060d15" stroke="{BORDER_BRIGHT}" stroke-width="1"/>
    <text x="468" y="88" class="mono" font-size="10" letter-spacing="1.3" fill="{CYAN}">CODEBASE SPECTRUM (FEATURED REPOS)</text>
    <rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="3" fill="#0f1c29"/>
    {"".join(bar_segs)}
    {"".join(legend_svg)}

    <!-- Right Mission Status Panel -->
    <rect x="840" y="60" width="332" height="176" rx="10" fill="#060d15" stroke="{EMERALD}" stroke-opacity="0.45" stroke-width="1"/>
    <circle class="pdot" cx="866" cy="84" r="4" fill="{EMERALD}"/>
    <text x="880" y="88" class="mono" font-size="10" font-weight="700" letter-spacing="1.3" fill="{EMERALD}">MISSION PARAMETERS</text>
    <line x1="862" y1="100" x2="1150" y2="100" stroke="{BORDER}" stroke-width="1"/>

    <text x="862" y="128" class="mono" font-size="10" fill="{MUTED}">TRACK</text>
    <text x="1150" y="128" text-anchor="end" class="mono" font-size="10.8" fill="{TEXT}">CS (AI) · Yr 3 / Sem 6</text>

    <text x="862" y="156" class="mono" font-size="10" fill="{MUTED}">TARGET</text>
    <text x="1150" y="156" text-anchor="end" class="mono" font-size="10.8" fill="{EMERALD}">AI / Systems Internship</text>

    <text x="862" y="184" class="mono" font-size="10" fill="{MUTED}">WORK MODE</text>
    <text x="1150" y="184" text-anchor="end" class="mono" font-size="10.8" fill="{CYAN}">Remote / WFH Preferred</text>

    <text x="862" y="212" class="mono" font-size="10" fill="{MUTED}">BASE</text>
    <text x="1150" y="212" text-anchor="end" class="mono" font-size="10.8" fill="{SUBTEXT}">Vadodara, Gujarat, IN</text>
  </g>
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="16" fill="none" stroke="{BORDER_BRIGHT}" stroke-width="1.2"/>
</svg>
"""


def render_footer() -> str:
    w, h = 1200, 76
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Footer">
  <defs>
    <linearGradient id="fLine" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{EMERALD}" stop-opacity="0"/>
      <stop offset="25%" stop-color="{EMERALD}" stop-opacity="0.7"/>
      <stop offset="50%" stop-color="{CYAN}" stop-opacity="1"/>
      <stop offset="75%" stop-color="{EMERALD}" stop-opacity="0.7"/>
      <stop offset="100%" stop-color="{EMERALD}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <style>
    @keyframes blinkCur {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0; }} }}
    .cur {{ animation: blinkCur 1.1s steps(1) infinite; }}
  </style>
  <rect width="{w}" height="{h}" rx="12" fill="#05080d" stroke="{BORDER}" stroke-width="1"/>
  <rect x="40" y="18" width="{w - 80}" height="1.8" rx="1" fill="url(#fLine)"/>
  <circle cx="600" cy="18.9" r="3.5" fill="{EMERALD}"/>
  <text x="600" y="48" text-anchor="middle" font-family="{MONO}" font-size="11" letter-spacing="1.8" fill="{SUBTEXT}">END TRANSMISSION  //  <tspan fill="{TEXT}" font-weight="700">OM MAKWANA</tspan>  ·  <tspan fill="{EMERALD}">OPEN FOR REMOTE INTERNSHIPS</tspan>  ·  <tspan fill="{CYAN}">OMKMAKWANA21@GMAIL.COM</tspan><tspan class="cur" fill="{EMERALD}"> ▌</tspan></text>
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
        "hero.svg": render_hero(data),
        "helldive-flagship.svg": render_helldive_flagship(data),
        "leetcode-hud.svg": render_leetcode_hud(data),
        "neural-stack.svg": render_neural_stack(),
        "mission-telemetry.svg": render_mission_telemetry(data),
        "footer.svg": render_footer(),
    }
    outputs.update(render_nav_buttons())
    outputs.update(render_sub_cards(data))

    for fname, content in outputs.items():
        (ASSETS / fname).write_text(content, encoding="utf-8")
        print(f"wrote assets/{fname} ({len(content):,} bytes)")


if __name__ == "__main__":
    main()

"""프로필 README용 카드(SVG)를 GitHub API로 직접 만든다.

외부 카드 서버(github-readme-stats 공개 서버)가 멈춰서, 숫자를 직접 가져와 그린다.
실행: GITHUB_TOKEN(또는 gh 로그인) 이 있는 상태에서  python scripts/make_cards.py
결과: assets/stats.svg, assets/langs.svg, assets/pin-<레포>.svg
"""
import json
import os
import subprocess
import urllib.request
from datetime import datetime, timezone
from html import escape

USER = "shqudgn-crypto"
PINS = ["car-fuel-efficiency-analysis", "data_byeonghu", "KNA_smart_maintenance_4th"]
# 레포에 설명이 비어 있을 때 쓸 문구
FALLBACK = {"data_byeonghu": "제조 센서 데이터 분석 학습 기록",
            "KNA_smart_maintenance_4th": "파이썬 기초 주행 연습"}
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

BG, FG, SUB, LINE = "#0b0b0b", "#ffffff", "#a8a8a8", "#2a2a2a"
FONT = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"
SHADES = ["#ffffff", "#d0d0d0", "#a0a0a0", "#707070", "#4a4a4a", "#2e2e2e"]


def token():
    t = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if t:
        return t
    gh = os.environ.get("GH_PATH", "gh")
    return subprocess.run([gh, "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


TOKEN = token()


def api(path, data=None):
    url = path if path.startswith("http") else f"https://api.github.com{path}"
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None,
                                 headers={"Authorization": f"Bearer {TOKEN}",
                                          "Accept": "application/vnd.github+json",
                                          "User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def graphql(q):
    return api("https://api.github.com/graphql", {"query": q})["data"]


def checker(width, y=0, s=8, rows=2):
    cells = [f'<rect x="{c*s}" y="{y+r*s}" width="{s}" height="{s}" fill="{FG}"/>'
             for r in range(rows) for c in range(int(width // s) + 1) if (r + c) % 2 == 0]
    return f'<rect y="{y}" width="{width}" height="{rows*s}" fill="{BG}"/>' + "".join(cells)


def card(width, height, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">'
            f'<clipPath id="r"><rect width="{width}" height="{height}" rx="10"/></clipPath>'
            f'<g clip-path="url(#r)"><rect width="{width}" height="{height}" fill="{BG}"/>'
            f'{checker(width)}</g>'
            f'<rect x="0.5" y="0.5" width="{width-1}" height="{height-1}" rx="10" fill="none" stroke="{LINE}"/>'
            f'<g font-family="{FONT}">{body}</g></svg>')


def save(name, svg):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(svg)
    print("saved", name)


def main():
    os.makedirs(OUT, exist_ok=True)
    repos = [r for r in api(f"/users/{USER}/repos?per_page=100&type=owner") if not r["fork"]]
    stars = sum(r["stargazers_count"] for r in repos)

    year = graphql(f'''{{ user(login: "{USER}") {{
        contributionsCollection {{ totalCommitContributions restrictedContributionsCount
          contributionCalendar {{ totalContributions }} }}
        pullRequests {{ totalCount }} issues {{ totalCount }} }} }}''')["user"]
    cc = year["contributionsCollection"]

    # ── 주행 기록 카드 ───────────────────────────────────────────
    rows = [("🏁", "올해 기여(Contributions)", cc["contributionCalendar"]["totalContributions"]),
            ("🔧", "올해 커밋(Commits)", cc["totalCommitContributions"] + cc["restrictedContributionsCount"]),
            ("🚗", "레포(Repositories)", len(repos)),
            ("⭐", "받은 스타(Stars)", stars),
            ("🛠️", "PR · 이슈", f'{year["pullRequests"]["totalCount"]} · {year["issues"]["totalCount"]}')]
    w, h = 420, 64 + 30 * len(rows) + 26
    body = f'<text x="24" y="50" font-size="17" font-weight="800" fill="{FG}" letter-spacing="1.5">LAP RECORD · {escape(USER)}</text>'
    for i, (ic, label, val) in enumerate(rows):
        y = 86 + i * 30
        body += (f'<text x="24" y="{y}" font-size="14" fill="{SUB}">{ic}  {escape(label)}</text>'
                 f'<text x="{w-24}" y="{y}" font-size="15" font-weight="700" fill="{FG}" text-anchor="end">{escape(str(val))}</text>')
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    body += f'<text x="{w-24}" y="{h-12}" font-size="10" fill="#6a6a6a" text-anchor="end">updated {stamp}</text>'
    save("stats.svg", card(w, h, body))

    # ── 언어 카드 ────────────────────────────────────────────────
    total = {}
    for r in repos:
        for lang, b in api(f"/repos/{USER}/{r['name']}/languages").items():
            total[lang] = total.get(lang, 0) + b
    top = sorted(total.items(), key=lambda x: -x[1])[:6]
    s = sum(b for _, b in top) or 1
    w, h = 360, 64 + 24 + 26 * ((len(top) + 1) // 2) + 20
    body = f'<text x="24" y="50" font-size="17" font-weight="800" fill="{FG}" letter-spacing="1.5">ENGINE MIX</text>'
    x = 24.0
    bar_w = w - 48
    body += f'<rect x="24" y="64" width="{bar_w}" height="10" rx="5" fill="{LINE}"/>'
    for i, (lang, b) in enumerate(top):
        seg = bar_w * b / s
        body += f'<rect x="{x:.1f}" y="64" width="{seg:.1f}" height="10" fill="{SHADES[i]}"/>'
        x += seg
    for i, (lang, b) in enumerate(top):
        cx, cy = 24 + (i % 2) * (bar_w / 2), 100 + (i // 2) * 26
        body += (f'<rect x="{cx}" y="{cy-10}" width="10" height="10" fill="{SHADES[i]}" stroke="#555"/>'
                 f'<text x="{cx+18}" y="{cy}" font-size="13" fill="{FG}">{escape(lang)} '
                 f'<tspan fill="{SUB}">{b/s*100:.1f}%</tspan></text>')
    save("langs.svg", card(w, h, body))

    # ── 레포 카드 ────────────────────────────────────────────────
    by_name = {r["name"]: r for r in repos}
    for name in PINS:
        r = by_name.get(name)
        if not r:
            continue
        desc = r["description"] or FALLBACK.get(name, "")
        desc = desc.split(" (")[0]
        if len(desc) > 34:
            desc = desc[:33] + "…"
        w, h = 400, 128
        body = (f'<text x="22" y="48" font-size="16" font-weight="800" fill="{FG}">🏎️ {escape(name)}</text>'
                f'<text x="22" y="76" font-size="12.5" fill="{SUB}">{escape(desc)}</text>'
                f'<text x="22" y="108" font-size="12.5" fill="{FG}">● {escape(r["language"] or "-")}'
                f'<tspan fill="{SUB}">   ⭐ {r["stargazers_count"]}   ⑂ {r["forks_count"]}</tspan></text>')
        save(f"pin-{name}.svg", card(w, h, body))


if __name__ == "__main__":
    main()

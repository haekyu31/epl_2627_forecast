"""팀별 핵심 선수(FPL 포인트 상위)와 활약이 아쉬운 선수(공격포인트 < 기대치).

- 핵심: 팀 내 FPL total_points 상위 k명 (출전·골·도움·무실점·선방 등을 합산한 공식 점수)
- 아쉬움: 450분 이상 뛴 MID/FWD 중 (골+도움) − (xG+xA) ≤ −1.0, 차이가 큰 순 최대 2명
status 'u'(이적·임대로 사용 불가)는 제외.
"""
import json

from src.load import META, RAW, load_team_map

POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}
MIN_MINUTES = 450
GAP = -1.0


def key_players(bootstrap_path=RAW / "fpl_bootstrap-static_2026-12-10.json", k: int = 3, n_under: int = 2) -> dict:
    team_map = load_team_map(META / "team_name_map.csv")
    boot = json.loads(open(bootstrap_path, encoding="utf-8").read())
    by_team: dict[str, list] = {t: [] for t in team_map.values()}
    for p in boot["elements"]:
        if p["status"] == "u":
            continue
        xgi = float(p["expected_goals"]) + float(p["expected_assists"])
        by_team[team_map[p["team"]]].append({
            "id": int(p["id"]), "name": p["web_name"], "pos": POS[p["element_type"]],
            "minutes": int(p["minutes"]), "goals": int(p["goals_scored"]), "assists": int(p["assists"]),
            "xgi": round(xgi, 2), "points": int(p["total_points"]),
            "gap": round(int(p["goals_scored"]) + int(p["assists"]) - xgi, 2),
        })
    out = {}
    for team, ps in by_team.items():
        key = sorted(ps, key=lambda p: (-p["points"], -p["minutes"]))[:k]
        under = sorted((p for p in ps if p["pos"] in ("MID", "FWD") and p["minutes"] >= MIN_MINUTES and p["gap"] <= GAP),
                       key=lambda p: p["gap"])[:n_under]
        out[team] = {"key": key, "under": under}
    return out

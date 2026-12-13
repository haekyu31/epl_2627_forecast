"""raw 데이터 읽기. data/raw는 읽기만 한다."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parents[1]
RAW = ROOT / "data" / "raw"
META = ROOT / "data" / "meta"
PROCESSED = ROOT / "data" / "processed"

POS = {1: "GKP", 2: "DEF", 3: "MID", 4: "FWD"}


def load_matches(path) -> pd.DataFrame:
    """football-data.co.uk 경기 CSV → date, home, away, hg, ag, hxg, axg."""
    raw = pd.read_csv(path, encoding="utf-8-sig")
    df = pd.DataFrame({
        "date": pd.to_datetime(raw["Date"], format="%d/%m/%Y"),
        "home": raw["HomeTeam"],
        "away": raw["AwayTeam"],
        "hg": raw["FTHG"].astype(int),
        "ag": raw["FTAG"].astype(int),
        "hxg": pd.to_numeric(raw["HxG"], errors="coerce") if "HxG" in raw else float("nan"),
        "axg": pd.to_numeric(raw["AxG"], errors="coerce") if "AxG" in raw else float("nan"),
    })
    df[["hxg", "axg"]] = df[["hxg", "axg"]].astype(float)
    return df.sort_values("date", kind="stable").reset_index(drop=True)


def load_team_map(path) -> dict[int, str]:
    """FPL 팀 id → football-data 팀 이름."""
    m = pd.read_csv(path, encoding="utf-8")
    return dict(zip(m["fpl_id"].astype(int), m["football_data_name"]))


def load_team_short(path) -> dict[str, str]:
    """football-data 팀 이름 → 3글자 약칭."""
    m = pd.read_csv(path, encoding="utf-8")
    return dict(zip(m["football_data_name"], m["fpl_short"]))


def _luminance(hex_color: str) -> float:
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(hex1: str, hex2: str) -> float:
    """WCAG 대비율 (1~21)."""
    a, b = sorted((_luminance(hex1), _luminance(hex2)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def load_team_colors(path) -> dict[str, dict]:
    """football-data 팀 이름 → 배지용 약칭·배경색·글자색."""
    m = pd.read_csv(path, encoding="utf-8")
    return {r.football_data_name: {"short": r.fpl_short, "color": r.color, "text_color": r.text_color}
            for r in m.itertuples()}


def minutes_share(players: pd.DataFrame) -> pd.Series:
    """선수 출전 비중 = 출전분 ÷ (소속팀 경기 수 × 90). 팀 경기 수 = 팀 출전분 합 ÷ 990(11명 × 90분)."""
    games = players.groupby("team")["minutes"].transform("sum") / 990
    return (players["minutes"] / (games * 90)).where(games > 0, 0.0)


def load_remaining(fixtures_path, team_map: dict) -> pd.DataFrame:
    """FPL 일정 중 끝나지 않은 경기 → event, home, away, kickoff(UTC, 미정이면 NaT)."""
    fx = json.loads(Path(fixtures_path).read_text(encoding="utf-8"))
    rows = [
        {"event": f["event"], "home": team_map[f["team_h"]], "away": team_map[f["team_a"]],
         "kickoff": f.get("kickoff_time")}
        for f in fx if not f["finished"]
    ]
    df = pd.DataFrame(rows, columns=["event", "home", "away", "kickoff"])
    df["kickoff"] = pd.to_datetime(df["kickoff"], utc=True, errors="coerce")
    return df


def load_players(bootstrap_path, team_map: dict, today: str = "2026-12-10") -> pd.DataFrame:
    """FPL 선수 중 현재 스쿼드(status != 'u')만."""
    d = json.loads(Path(bootstrap_path).read_text(encoding="utf-8"))
    p = pd.DataFrame(d["elements"])
    p = p[p["status"] != "u"].copy()
    today_ts = pd.Timestamp(today)
    birth = pd.to_datetime(p["birth_date"], errors="coerce")
    joined = pd.to_datetime(p["team_join_date"], errors="coerce")
    out = pd.DataFrame({
        "id": p["id"].astype(int),
        "name": p["web_name"],
        "team": p["team"].map(team_map),
        "pos": p["element_type"].map(POS),
        "age": ((today_ts - birth).dt.days / 365.25).astype(float),
        "status": p["status"],
        "news": p["news"].fillna("").astype(str),
        "chance": pd.to_numeric(p["chance_of_playing_next_round"], errors="coerce").astype(float),
        "minutes": pd.to_numeric(p["minutes"]).astype(float),
        "xg": pd.to_numeric(p["expected_goals"], errors="coerce").astype(float),
        "xa": pd.to_numeric(p["expected_assists"], errors="coerce").astype(float),
        "xgc": pd.to_numeric(p["expected_goals_conceded"], errors="coerce").astype(float),
        "gc": pd.to_numeric(p["goals_conceded"], errors="coerce").astype(float),
        "defcon90": pd.to_numeric(p["defensive_contribution_per_90"], errors="coerce").astype(float),
        "saves90": pd.to_numeric(p["saves_per_90"], errors="coerce").astype(float),
        "starts": pd.to_numeric(p["starts"], errors="coerce").astype(float),
        "now_cost": pd.to_numeric(p["now_cost"], errors="coerce").astype(float) / 10,
        "joined": joined,
        "new_signing": joined >= pd.Timestamp("2026-06-01"),
    })
    return out.reset_index(drop=True)


def check_fixtures(played: pd.DataFrame, remaining: pd.DataFrame, total: int = 380) -> None:
    """완료 경기(football-data)와 남은 경기(FPL)가 겹치지 않고 시즌 전체를 덮는지 확인."""
    p = set(zip(played["home"], played["away"]))
    r = set(zip(remaining["home"], remaining["away"]))
    overlap = p & r
    if overlap:
        raise ValueError(f"완료·남은 경기에 동시에 있는 경기: {sorted(overlap)[:5]}")
    if len(p) + len(r) != total:
        raise ValueError(f"경기 수 불일치: 완료 {len(p)} + 남은 {len(r)} != {total} (두 소스 수집 시점 확인)")

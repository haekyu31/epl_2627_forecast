import math

import pandas as pd
import pytest

from src.load import META, RAW, load_players, load_team_map
from src.positions import diagnose, top_needs

POSITIONS = ["GKP", "DEF", "MID", "FWD"]


@pytest.fixture(scope="module")
def players():
    return load_players(RAW / "fpl_bootstrap-static_2026-12-10.json", load_team_map(META / "team_name_map.csv"))


def _fake(team_rows):
    """team_rows: {team: [(pos, minutes, status, age), ...]} → load_players 모양의 표."""
    rows = []
    for team, plist in team_rows.items():
        for pos, minutes, status, age in plist:
            rows.append({"name": f"{team}-{pos}-{len(rows)}", "team": team, "pos": pos, "age": float(age),
                         "status": status, "minutes": float(minutes), "xg": 1.0, "xa": 1.0, "xgc": 10.0})
    return pd.DataFrame(rows)


def _even_team(team, def_status="a"):
    return [(p, 900, def_status if p == "DEF" else "a", 26) for p in POSITIONS] + \
           [(p, 900, "a", 26) for p in POSITIONS]


def test_diag_shape(players):
    d = diagnose(players)
    assert len(d) == 80
    assert d["team"].nunique() == 20 and set(d["pos"]) == set(POSITIONS)


def test_zero_minutes_no_nan():
    teams = {f"T{i}": _even_team(f"T{i}") for i in range(5)}
    teams["T0"] = [(p, 0 if p == "FWD" else 900, "a", 26) for p in POSITIONS]
    d = diagnose(_fake(teams))
    assert d[["prod90", "top_share", "unavail_share", "age_w", "need"]].notna().all().all()
    assert all(math.isfinite(v) for v in d["need"])


def test_need_direction():
    teams = {f"T{i}": _even_team(f"T{i}") for i in range(5)}
    teams["T0"] = _even_team("T0", def_status="i")  # T0만 DEF 전원 부상
    d = diagnose(_fake(teams)).set_index(["team", "pos"])
    assert d.loc[("T0", "DEF"), "need"] > d.loc[("T1", "DEF"), "need"]


def test_top_needs(players):
    n = top_needs(diagnose(players))
    assert len(n) == 20
    assert all(len(v) == 2 and set(v) <= set(POSITIONS) for v in n.values())


def test_top_needs_excludes_goalkeeper():
    diag = pd.DataFrame({"team": ["A"] * 4, "pos": ["GKP", "DEF", "MID", "FWD"], "need": [2.0, 0.5, 1.0, -0.3]})
    assert top_needs(diag) == {"A": ["MID", "DEF"]}


def test_need_weights_favor_productivity():
    from src.positions import WEIGHTS
    assert WEIGHTS == {"prod90": 0.40, "unavail_share": 0.25, "top_share": 0.20, "age_w": 0.15}
    assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9

"""FPL 선수 기록이 실제 경기 결과와 맞는지, 독립 출처(football-data.co.uk)와 대조한다.

데이터를 다시 받으면(새 라운드) 이 테스트로 두 출처가 여전히 일치하는지 확인한다.
"""
import json
from collections import Counter

import numpy as np
import pandas as pd
import pytest

from src.load import META, RAW, load_matches, load_team_map


@pytest.fixture(scope="module")
def src():
    tm = load_team_map(META / "team_name_map.csv")
    boot = json.loads((RAW / "fpl_bootstrap-static_2026-12-10.json").read_text(encoding="utf-8"))
    fx = [f for f in json.loads((RAW / "fpl_fixtures_2026-12-10.json").read_text(encoding="utf-8")) if f["finished"]]
    players = pd.DataFrame(boot["elements"])
    players["tname"] = players.team.map(tm)
    return tm, players, fx, load_matches(RAW / "epl_matches_2026-27.csv")


def test_every_match_score_matches(src):
    tm, _, fx, m = src
    fpl = {(tm[f["team_h"]], tm[f["team_a"]]): (f["team_h_score"], f["team_a_score"]) for f in fx}
    fd = {(r.home, r.away): (r.hg, r.ag) for r in m.itertuples()}
    assert fpl == fd  # 같은 140경기, 같은 스코어


def _team_goals(m):
    return pd.concat([m.groupby("home").hg.sum(), m.groupby("away").ag.sum()]).groupby(level=0).sum()


def test_player_goals_plus_own_goals_equal_team_goals(src):
    tm, players, fx, m = src
    og_for = Counter()
    for f in fx:
        for st in f["stats"]:
            if st["identifier"] == "own_goals":
                for e in st["h"]:
                    og_for[tm[f["team_a"]]] += e["value"]
                for e in st["a"]:
                    og_for[tm[f["team_h"]]] += e["value"]
    fpl = players.groupby("tname").goals_scored.sum() + pd.Series(og_for).reindex(_team_goals(m).index).fillna(0)
    assert (fpl.astype(int) == _team_goals(m)).all()


def test_player_season_totals_equal_sum_of_match_stats(src):
    _, players, fx, _ = src
    per = {k: Counter() for k in ("goals_scored", "assists")}
    for f in fx:
        for st in f["stats"]:
            if st["identifier"] in per:
                for e in st["h"] + st["a"]:
                    per[st["identifier"]][e["element"]] += e["value"]
    for k, c in per.items():
        assert (players[k] == players.id.map(c).fillna(0)).all(), k


def test_starts_and_minutes_fit_eleven_players_per_match(src):
    _, players, _, m = src
    games = pd.concat([m.home, m.away]).value_counts()
    g = players.groupby("tname").agg(starts=("starts", "sum"), minutes=("minutes", "sum"))
    assert ((g.starts / games).between(10.5, 11.5)).all()
    assert ((g.minutes / games).between(900, 1000)).all()  # 11명 × 90분 = 990


def test_team_xg_agrees_between_sources(src):
    _, players, _, m = src
    fd = pd.concat([m.groupby("home").hxg.sum(), m.groupby("away").axg.sum()]).groupby(level=0).sum()
    fpl = players.assign(x=players.expected_goals.astype(float)).groupby("tname").x.sum().reindex(fd.index)
    assert np.corrcoef(fd, fpl)[0, 1] > 0.99
    assert (fpl - fd).abs().max() < 1.0

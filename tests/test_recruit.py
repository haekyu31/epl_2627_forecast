import numpy as np
import pandas as pd
import pytest

from src.load import META, RAW, load_matches, load_remaining, load_team_map
from src.recruit import SHARE, attack_after, candidates, move_likelihood, recruits_all
from src.simulate import simulate_season
from src.strength import Strength, fit_strength

COLS = ["id", "name", "team", "pos", "minutes", "status", "xg", "xa", "defcon90", "saves90", "now_cost"]


def _players(rows):
    return pd.DataFrame(rows, columns=COLS)


def _squad(team, n=20):
    """후보 팀의 나머지 선수단(골키퍼 자리 채움): 팀 경기 수를 현실적으로 만들어 후보의 출전 비중이 100%를 넘지 않게 한다."""
    return [(900 + 100 * ord(team[0]) + i, f"{team}GK{i}", team, "GKP", 1260, "u", 0, 0, 0, 0, 4.0) for i in range(n)]


def _team_x(mid_xgi_total=2.0):
    """X팀: 11명 × 900분(=10경기), xG+xA 합 20 → 경기당 2.0. MID 1명은 90분당 0.2."""
    rows = [(1, "WeakMid", "X", "MID", 900, "a", mid_xgi_total / 2, mid_xgi_total / 2, 0, 0, 5.0)]
    rows += [(10 + i, f"P{i}", "X", "DEF", 900, "a", 1.8, 0.0, 0, 0, 5.0) for i in range(10)]
    return rows


def test_candidates_exclude_own_team_and_low_minutes():
    p = _players(_team_x() + [
        (2, "Good", "Y", "MID", 1000, "a", 5, 3, 0, 0, 8.0),
        (3, "FewMins", "Y", "MID", 300, "a", 5, 3, 0, 0, 8.0),
        (4, "Fwd", "Y", "FWD", 1000, "a", 9, 1, 0, 0, 9.0),
    ] + _squad("Y"))
    c = candidates(p, "X", "MID", k=10)
    assert c["name"].tolist() == ["Good"]


def test_candidates_only_available_status():
    p = _players(_team_x() + [
        (2, "Injured", "Y", "MID", 1000, "i", 5, 3, 0, 0, 8.0),
        (3, "Doubt", "Y", "MID", 1000, "d", 5, 3, 0, 0, 8.0),
        (4, "Fit", "Z", "MID", 1000, "a", 1, 1, 0, 0, 6.0),
    ] + _squad("Y") + _squad("Z"))
    assert candidates(p, "X", "MID", k=10)["name"].tolist() == ["Fit"]


def test_candidates_defense_sorted_by_defcon():
    p = _players(_team_x() + [
        (2, "LowD", "Y", "DEF", 1000, "a", 0, 0, 5.0, 0, 5.0),
        (3, "HighD", "Z", "DEF", 1000, "a", 0, 0, 12.0, 0, 5.0),
    ] + _squad("Y") + _squad("Z"))
    assert candidates(p, "X", "DEF", k=2)["name"].tolist() == ["HighD", "LowD"]


def test_attack_after_formula():
    s = Strength(attack={"X": 0.9, "Y": 1.1}, defense={"X": 1.0, "Y": 1.0})
    p = _players(_team_x())
    new = attack_after(s, p, "X", "MID", cand_xgi90=0.7)
    assert SHARE == 0.8
    assert new == pytest.approx(0.9 * (2.0 + 0.8 * 0.5) / 2.0)


def test_attack_after_increases_for_better_player():
    s = Strength(attack={"X": 0.9, "Y": 1.1}, defense={"X": 1.0, "Y": 1.0})
    p = _players(_team_x())
    assert attack_after(s, p, "X", "MID", cand_xgi90=0.5) > 0.9
    assert attack_after(s, p, "X", "MID", cand_xgi90=0.1) < 0.9


@pytest.fixture(scope="module")
def real():
    cur = load_matches(RAW / "epl_matches_2026-27.csv")
    rem = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", load_team_map(META / "team_name_map.csv"))
    return cur, rem, fit_strength(cur)


def test_s_after_ignored_before_from_event(real):
    cur, rem, s = real
    early = rem[rem["event"] < 21]
    boosted = s.copy_with(attack={**s.attack, "Arsenal": 2.0})
    a = simulate_season(s, cur, early, n_sims=500, strength_sd=0.15)
    b = simulate_season(s, cur, early, n_sims=500, strength_sd=0.15, s_after=boosted, from_event=21)
    pd.testing.assert_frame_equal(a, b)


def test_s_after_applies_from_event(real):
    cur, rem, s = real
    boosted = s.copy_with(attack={**s.attack, "Crystal Palace": 2.0})
    a = simulate_season(s, cur, rem, n_sims=1000, strength_sd=0.15, s_after=s)
    b = simulate_season(s, cur, rem, n_sims=1000, strength_sd=0.15, s_after=boosted)
    assert b.loc["Crystal Palace", "exp_pts"] > a.loc["Crystal Palace", "exp_pts"]


def test_recruits_drop_nonpositive(real):
    cur, rem, s = real
    # X 대신 실제 팀 Arsenal의 MID를 아주 강하게 만들어, 리그 어떤 후보도 대체 효과가 없게 한다
    p = _players([(1, "Super", "Arsenal", "MID", 990 * 14 // 11, "a", 50, 50, 0, 0, 10.0)] +
                 [(10 + i, f"P{i}", "Arsenal", "DEF", 990 * 14 // 11, "a", 1, 0, 0, 0, 5.0) for i in range(10)] +
                 [(2, "Normal", "Chelsea", "MID", 1200, "a", 3, 2, 0, 0, 7.0)])
    out = recruits_all(s, cur, rem, p, {"Arsenal": ["MID", "FWD"]}, n_sims=300, strength_sd=0.15)
    assert out["Arsenal"]["mode"] == "player"
    assert out["Arsenal"]["list"] == []


def test_approx_uses_same_base_and_january(real):
    cur, rem, s = real
    weak = min(s.defense, key=lambda t: -s.defense[t])  # 수비가 가장 약한(실점 배율 최대) 팀
    strong = min(s.defense, key=lambda t: s.defense[t])  # 이미 리그 평균보다 좋은 팀
    p = _players([(1, "D1", "Chelsea", "DEF", 1200, "a", 0, 0, 10.0, 0, 5.0)] + _squad("Chelsea"))
    out = recruits_all(s, cur, rem, p, {weak: ["DEF"], strong: ["DEF"]}, n_sims=500, strength_sd=0.15)
    assert out[weak]["mode"] == "approx" and out[weak]["changed"] is True
    assert out[weak]["list"][0]["d_pts"] > 0
    assert out[strong]["changed"] is False
    assert out[strong]["list"][0]["d_pts"] == 0


def test_s_after_same_strength_equals_plain_run(real):
    # 공통 난수: s_after=s로 나눠 뽑아도 나누지 않은 결과와 완전히 같아야 기준이 순위표와 일치한다
    cur, rem, s = real
    a = simulate_season(s, cur, rem, n_sims=500, strength_sd=0.15)
    b = simulate_season(s, cur, rem, n_sims=500, strength_sd=0.15, s_after=s)
    pd.testing.assert_frame_equal(a, b)


def test_boost_never_lowers_points_in_any_sim(real):
    # 공통 난수가 지켜지면 한 팀 공격력만 올렸을 때 그 팀 득점은 어떤 시뮬레이션에서도 줄지 않는다
    import numpy as np
    from src.simulate import sample_goals
    cur, rem, s = real
    team = "Crystal Palace"
    boosted = s.copy_with(attack={**s.attack, team: s.attack[team] * 1.3})
    late = (rem["event"] >= 21).to_numpy()
    h, a = rem["home"].tolist(), rem["away"].tolist()
    gh0, ga0 = sample_goals(s, h, a, 300, np.random.default_rng(1), 0.15, s_after=s, late=late)
    gh1, ga1 = sample_goals(s, h, a, 300, np.random.default_rng(1), 0.15, s_after=boosted, late=late)
    home, away = (rem["home"] == team).to_numpy(), (rem["away"] == team).to_numpy()
    assert (gh1[:, home] >= gh0[:, home]).all() and (ga1[:, away] >= ga0[:, away]).all()
    assert (gh1[:, ~home & ~away] == gh0[:, ~home & ~away]).all()  # 다른 경기는 그대로


def test_fixture_without_round_counts_as_after_january(real):
    # 라운드(event)가 비어 있는 경기는 연기돼 날짜가 아직 안 잡힌 경기 → 1월 이후로 본다
    cur, rem, s = real
    rem = rem.copy()
    i = rem.index[(rem["home"] == "Crystal Palace") & (rem["event"] < 21)][0]
    rem.loc[i, "event"] = float("nan")
    boosted = s.copy_with(attack={**s.attack, "Crystal Palace": 3.0})
    late = simulate_season(s, cur, rem.loc[[i]], n_sims=300, strength_sd=0.15, s_after=boosted)
    base = simulate_season(s, cur, rem.loc[[i]], n_sims=300, strength_sd=0.15, s_after=s)
    assert late.loc["Crystal Palace", "exp_pts"] > base.loc["Crystal Palace", "exp_pts"]


def test_move_likelihood_bands():
    assert [move_likelihood(x) for x in (0.85, 0.8, 0.79, 0.5, 0.49)] == ["낮음", "낮음", "보통", "보통", "높음"]


def test_recruit_records_have_share_not_price(real):
    cur, rem, s = real
    p = _players([(1, "Own", "Crystal Palace", "MID", 1260, "a", 0.5, 0.5, 0, 0, 5.0)] +
                 [(10 + i, f"P{i}", "Crystal Palace", "DEF", 1260, "a", 1, 0, 0, 0, 5.0) for i in range(10)] +
                 [(2, "Star", "Chelsea", "MID", 900, "a", 6, 4, 0, 0, 9.0)] +
                 [(20 + i, f"C{i}", "Chelsea", "DEF", 1400, "a", 0, 0, 0, 0, 5.0) for i in range(10)])
    out = recruits_all(s, cur, rem, p, {"Crystal Palace": ["MID", "DEF"]}, n_sims=300, strength_sd=0.15)
    c = out["Crystal Palace"]["list"][0]
    assert "now_cost" not in c
    games = (900 + 10 * 1400) / 990  # 팀 경기 수 = 팀 출전분 합 / (11명 × 90분)
    assert c["share"] == round(900 / (games * 90), 2)
    assert c["move"] == move_likelihood(c["share"])


def test_candidates_exclude_fixed_starters():
    # 소속팀에서 출전 비중 80% 이상인 붙박이 주전(이적 가능성 낮음)은 현실적으로 데려오기 어려워 후보에서 뺀다
    p = _players([(2, "Star", "Chelsea", "MID", 1260, "a", 9, 6, 0, 0, 9.0),
                  (3, "Rotation", "Chelsea", "MID", 700, "a", 3, 2, 0, 0, 6.0)] +
                 [(20 + i, f"C{i}", "Chelsea", "DEF", 1260, "a", 0, 0, 0, 0, 5.0) for i in range(10)])
    names = candidates(p, "Crystal Palace", "MID")["name"].tolist()
    assert "Star" not in names and names == ["Rotation"]


def test_recruits_include_second_need_position(real):
    # 2순위 포지션도 같은 방식으로 후보를 계산해 'others'에 담는다 (예: 맨유 1순위 수비, 2순위 공격)
    cur, rem, s = real
    p = _players([(1, "Own", "Crystal Palace", "MID", 1260, "a", 0.5, 0.5, 0, 0, 5.0)] +
                 [(10 + i, f"P{i}", "Crystal Palace", "DEF", 1260, "a", 1, 0, 6.0, 0, 5.0) for i in range(10)] +
                 [(2, "Mid", "Chelsea", "MID", 900, "a", 6, 4, 0, 0, 9.0),
                  (3, "Def", "Chelsea", "DEF", 900, "a", 0, 0, 12.0, 0, 5.0)] + _squad("Chelsea"))
    out = recruits_all(s, cur, rem, p, {"Crystal Palace": ["MID", "DEF"]}, n_sims=300, strength_sd=0.15)
    r = out["Crystal Palace"]
    assert r["pos"] == "MID" and list(r["others"]) == ["DEF"]
    o = r["others"]["DEF"]
    assert o["pos"] == "DEF" and o["mode"] == "approx" and o["base"] == r["base"]
    assert [c["name"] for c in o["list"]] == ["Def"]


def test_def_candidates_use_adjusted_defcon():
    import pandas as pd
    from src.recruit import candidates
    rows = [{"id": 1, "name": "BusyTeamDef", "team": "Weak", "pos": "DEF", "minutes": 900, "status": "a",
             "xg": 0, "xa": 0, "defcon90": 12.0, "defcon90_adj": 9.0},
            {"id": 2, "name": "CalmTeamDef", "team": "Strong", "pos": "DEF", "minutes": 900, "status": "a",
             "xg": 0, "xa": 0, "defcon90": 10.0, "defcon90_adj": 11.0}]
    # 각 팀 나머지 선수단 20명 × 1260분 → 후보 출전 비중이 80% 미만(이적 가능)이 되도록
    fill = [{"id": 100 + i, "name": f"f{i}", "team": t, "pos": "GKP", "minutes": 1260, "status": "u",
             "xg": 0, "xa": 0, "defcon90": 0, "defcon90_adj": 0} for i, t in enumerate(["Weak", "Strong", "Mine"] * 20)]
    c = candidates(pd.DataFrame(rows + fill), "Mine", "DEF")
    assert list(c["name"]) == ["CalmTeamDef", "BusyTeamDef"]


def test_mid_candidate_score_blends_attack_and_defense():
    p = _players(_team_x() + [
        (2, "Attacker", "Y", "MID", 900, "a", 3.0, 3.0, 2.0, 0, 8.0),   # 90분당 xG+xA 0.6, 수비 기여 2
        (3, "Worker", "Z", "MID", 900, "a", 2.5, 2.5, 12.0, 0, 8.0),    # 0.5, 수비 기여 12
    ] + _squad("Y") + _squad("Z"))
    c = candidates(p, "X", "MID", k=10).set_index("name")
    # 같은 포지션(450분+) 3명 중 백분위: Attacker 공격 100·수비 67 → 90점 / Worker 공격 67·수비 100 → 77점
    assert c.loc["Attacker", "metric"] == pytest.approx(90.0, abs=0.1)
    assert c.loc["Worker", "metric"] == pytest.approx(76.7, abs=0.1)


def test_attack_candidates_skip_bench_players():
    p = _players(_team_x() + [
        (2, "Starter", "Y", "FWD", 900, "a", 3, 1, 0, 0, 8.0),
        (3, "SuperSub", "Z", "FWD", 900, "a", 6, 2, 0, 0, 8.0),
    ] + _squad("Y") + _squad("Z"))
    p["starts"] = 0
    p.loc[p["name"] == "Starter", "starts"] = 10   # 90분당 선발 1.0
    p.loc[p["name"] == "SuperSub", "starts"] = 3   # 0.3 → 교체 위주라 제외
    assert candidates(p, "X", "FWD", k=10)["name"].tolist() == ["Starter"]


def test_def_candidates_fit_team_weakness():
    from src.recruit import candidates
    rows = [(10 + i, f"XD{i}", "X", "DEF", 900, "a", 0, 0, 15.0, 0, 5.0) for i in range(4)]   # X 수비수: 수비 기여는 리그 최고
    rows += [(2, "Tackler", "Y", "DEF", 900, "a", 0, 0, 14.0, 0, 5.0),                        # 수비 기여 높지만 뛸 때 실점 많음
             (3, "Wall", "Z", "DEF", 900, "a", 0, 0, 5.0, 0, 5.0)]                            # 수비 기여 낮지만 실점 억제
    p = _players(rows + _squad("Y") + _squad("Z"))
    p["xgc"] = 0.0
    p.loc[p["name"] == "Tackler", "xgc"] = 15.0   # 90분당 1.5 ÷ 팀 평균 1.0
    p.loc[p["name"] == "Wall", "xgc"] = 6.0       # 0.6
    p.loc[p["team"] == "X", "xgc"] = 18.0
    xga = {"X": 2.0, "Y": 1.0, "Z": 1.0}
    # X는 실점이 리그 최다(실점 억제형 필요), 수비 기여는 이미 최고 → Wall이 먼저
    c = candidates(p, "X", "DEF", k=2, team_xga=xga)
    assert c["name"].tolist() == ["Wall", "Tackler"]
    assert c["metric"].between(0, 100).all()

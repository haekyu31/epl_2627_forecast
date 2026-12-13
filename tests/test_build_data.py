import json

import pytest

from src.build_data import SimulationOutdated, build, changed_items, fingerprint

N = 200


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """시뮬레이션은 이 모듈에서 한 번만 돌리고 결과를 나눠 쓴다."""
    d = tmp_path_factory.mktemp("build")
    out, cache = d / "d.json", d / "sim_results.json"
    data = build(out, n_sims=N, cache_path=cache, resimulate=True)
    return data, out, cache


def test_build_small(built):
    data, out, _ = built
    loaded = json.loads(out.read_text(encoding="utf-8"))  # NaN이 있으면 allow_nan=False 직렬화에서 실패
    for key in ["meta", "table", "positions", "needs", "whatif", "backtest", "new_signings", "default_team"]:
        assert key in loaded, key
    assert len(loaded["table"]) == 20
    leader = next(r["team"] for r in loaded["table"] if r["cur_rank"] == 1)
    assert loaded["default_team"] == leader
    assert len(loaded["table"][0]["rank_probs"]) == 20
    assert set(loaded["positions"][leader]) == {"GKP", "DEF", "MID", "FWD"}
    assert data["meta"]["n_sims"] == N


def test_build_includes_history_and_calibration(built):
    from src.calibrate import GRID
    data = built[0]
    assert data["meta"]["strength_sd"] in GRID
    assert len(data["calibration"]) == len(GRID)
    assert len(data["history"]["seasons"]) == 5
    assert data["history"]["summary"]["leader_won"] == 2


def test_build_includes_january(built):
    data = built[0]
    assert data["january"]["summary"]["n_signed"] == 10
    assert len(data["january"]["teams"]) == 20


def test_build_includes_key_players(built):
    data = built[0]
    assert len(data["players"]) == 20
    assert set(data["players"]["Arsenal"]) == {"key", "under"}


def test_player_names_are_fpl_english(built):
    import re
    data = built[0]
    names = [p["name"] for t in data["players"].values() for k in ("key", "under") for p in t[k]]
    names += [c["name"] for r in data["recruits"].values() for c in r["list"]]
    names += [s["name"] for t in data["january"]["teams"] for s in t["signings"]]
    assert names and not any(re.search("[가-힣]", n) for n in names)
    key = data["players"]["Arsenal"]["key"]
    assert all(isinstance(p["id"], int) for p in key)

def test_build_includes_team_colors(built):
    data = built[0]
    assert len(data["teams"]) == 20
    assert set(data["teams"]["Arsenal"]) == {"short", "color", "text_color"}


def test_build_includes_boxing_day(built):
    data = built[0]
    bd = data["boxing_day"]
    assert bd["rounds"] == [16, 20]
    assert len(bd["exp_pts"]) == 20
    assert all(m["event"] in range(16, 21) for m in bd["matches"])


def test_build_includes_recruits(built):
    data = built[0]
    rec = data["recruits"]
    assert len(rec) == 20
    for team, r in rec.items():
        assert r["mode"] in ("player", "approx"), team
        if r["mode"] == "player":
            assert all(c["d_pts"] > 0 for c in r["list"]), team
        assert all(c["team"] != team for c in r["list"]), team
        assert all(c["d_pts"] >= 0 for c in r["list"]), team


def test_recruit_base_matches_table(built):
    data = built[0]
    table = {r["team"]: r for r in data["table"]}
    for team, r in data["recruits"].items():
        assert r["base"]["exp_pts"] == table[team]["exp_pts"], team
        assert r["base"]["mean_rank"] == table[team]["mean_rank"], team


def test_fingerprint_names_changed_file(tmp_path):
    a, b = tmp_path / "strength.py", tmp_path / "simulate.py"
    a.write_text("x = 1", encoding="utf-8"); b.write_text("y = 1", encoding="utf-8")
    old = fingerprint([a, b], {"n_sims": 10})
    b.write_text("y = 2", encoding="utf-8")
    assert changed_items(old, fingerprint([a, b], {"n_sims": 10})) == ["simulate.py"]
    assert changed_items(old, fingerprint([a, b], {"n_sims": 20})) == ["n_sims", "simulate.py"]


def test_build_reuses_cache_without_simulating(built, tmp_path, monkeypatch):
    import src.build_data as bd
    data, _, cache = built
    def boom(*a, **k):
        raise AssertionError("시뮬레이션을 다시 돌리면 안 됨")
    for name in ["simulate_season", "calibrate", "whatif_all", "recruits_all", "boxing_day", "backtest_2526"]:
        monkeypatch.setattr(bd, name, boom)
    again = build(tmp_path / "d2.json", n_sims=N, cache_path=cache)
    assert again["table"] == data["table"]
    assert again["recruits"] == data["recruits"]


def test_build_refuses_stale_cache(built, tmp_path):
    _, _, cache = built
    c = json.loads(cache.read_text(encoding="utf-8"))
    c["fingerprint"]["simulate.py"] = "old"
    stale = tmp_path / "stale.json"
    stale.write_text(json.dumps(c, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SimulationOutdated, match="simulate.py"):
        build(tmp_path / "d3.json", n_sims=N, cache_path=stale)


def test_build_refuses_missing_cache(tmp_path):
    with pytest.raises(SimulationOutdated, match="저장된 시뮬레이션"):
        build(tmp_path / "d4.json", n_sims=N, cache_path=tmp_path / "none.json")


def test_build_player_records_have_scores(built):
    data = built[0]
    recs = [p for t in data["players"].values() for k in ("key", "under") for p in t[k]]
    recs += [x for v in data["new_signings"].values() for x in v["list"]]
    assert recs and all("score" in r and r["grade"] in ("만족", "보통", "아쉬움", "출전 부족") for r in recs)
    assert all(r["score"] is None or 0 <= r["score"] <= 100 for r in recs)


def test_build_has_boxing_history_and_odds(built):
    data = built[0]
    assert len(data["boxing_history"]["seasons"]) == 5
    odds = data["boxing_odds"]
    assert set(odds) == {r["team"] for r in data["table"]}
    t = data["table"][0]
    o = odds[t["team"]]["buckets"]
    assert abs(sum(b["share"] * b["p_title"] for b in o) - t["p_title"]) < 1e-3


def test_build_recruits_exclude_fixed_starters(built):
    data = built[0]
    assert all(c["move"] != "낮음" for r in data["recruits"].values() for c in r["list"])


def test_new_signings_list_all(built):
    data = built[0]
    assert all(len(v["list"]) == v["count"] for v in data["new_signings"].values())
    assert any(v["count"] > 3 for v in data["new_signings"].values())
    for v in data["new_signings"].values():
        mins = [x["minutes"] for x in v["list"]]
        assert mins == sorted(mins, reverse=True)


def test_new_signings_skip_loaned_out_and_youth(built):
    data = built[0]
    names = {p["name"] for v in data["new_signings"].values() for p in v["list"]}
    assert not {"Lynch", "Van Oevelen", "Monga"} & names       # 바로 임대 간 선수
    assert not {"Mills", "Thompson", "Proctor", "Rowe"} & names  # 출전 0분 유스(21세 이하)
    assert {"Meslier", "Dubravka"} <= names                      # 출전 0분이어도 성인 영입(백업 GK)은 유지
    assert "after_boxing" in data and data["after_boxing"]["summary"]["n"] == 5


def test_new_signing_filter_rule():
    import pandas as pd
    from src.build_data import is_real_signing
    df = pd.DataFrame({"minutes": [0, 0, 0, 120], "age": [19, 30, 30, 18],
                       "news": ["", "Has joined Oxford United on loan until January", "", ""]})
    assert is_real_signing(df).tolist() == [False, False, True, True]


def test_player_records_carry_availability(built):
    data = built[0]
    recs = [p for d in data["players"].values() for k in ("key", "under") for p in d[k]] + \
           [p for v in data["new_signings"].values() for p in v["list"]]
    assert all("avail" in p for p in recs)
    labels = [p["avail"]["label"] for p in recs if p["avail"]]
    assert labels and all(l.split(" · ")[0] in {"부상", "불투명", "징계", "결장"} for l in labels)


def test_defcon_module_is_part_of_model_fingerprint():
    from src.build_data import MODEL_FILES
    assert any(f.name == "defcon.py" for f in MODEL_FILES)


def test_defensive_under_rules():
    import pandas as pd
    from src.build_data import defensive_under
    r = pd.DataFrame({"id": [1, 2, 3, 4, 5], "name": list("ABCDE"), "team": ["T"] * 5,
                      "pos": ["GKP", "GKP", "DEF", "DEF", "DEF"], "minutes": [900, 900, 900, 900, 300],
                      "xgc": [10.0, 10.0, 0, 0, 0], "gc": [13, 11, 0, 0, 0],
                      "score": [50, 50, 30, 20, None]})
    out = defensive_under(r)["T"]
    # 골키퍼: 실제 실점이 기대실점보다 2골 이상 많음 / 수비수: 만족도 40점 미만 중 가장 낮은 1명 (450분 이상)
    assert [(p["name"], p["kind"]) for p in out] == [("D", "def"), ("A", "gk")]
    assert out[1]["prevented"] == -3.0


def test_under_list_includes_defenders_and_keepers(built):
    data = built[0]
    kinds = {p.get("kind", "att") for d in data["players"].values() for p in d["under"]}
    assert {"gk", "def"} <= kinds


def test_build_includes_validation(built):
    data = built[0]
    v = data["validation"]
    assert v is None or [r["season"] for r in v] == ["2025-26", "2024-25", "2023-24"]


def test_weakest_defender_per_team():
    import pandas as pd
    from src.build_data import weakest_defenders
    r = pd.DataFrame({"id": [1, 2, 3, 4], "name": ["A", "B", "C", "D"], "team": ["T", "T", "T", "U"],
                      "pos": ["DEF", "DEF", "DEF", "DEF"], "minutes": [900, 900, 300, 900], "score": [60, 35, 10, None]})
    # 450분 이상 수비수 중 만족도가 가장 낮은 선수 (C는 출전 부족, U는 점수 없음 → 없음)
    assert weakest_defenders(r) == {"T": {"name": "B", "score": 35}}


def test_build_includes_weakest_defenders(built):
    assert isinstance(built[0]["weakest_def"], dict)


def test_likely_score_matches_most_likely_result():
    from src.build_data import likely_score
    # 홈 승 59%가 가장 유력 → 이기는 스코어 중 가장 흔한 것 (1-1이 아님)
    m = {"p_home": 0.59, "p_draw": 0.21, "p_away": 0.20, "xg_home": 2.0, "xg_away": 1.1}
    s = likely_score(m)
    assert s[0] > s[1] and s == [2, 1]
    assert likely_score({"p_home": 0.3, "p_draw": 0.4, "p_away": 0.3, "xg_home": 1.0, "xg_away": 1.0}) == [1, 1]
    assert likely_score({"p_home": 0.2, "p_draw": 0.25, "p_away": 0.55, "xg_home": 0.7, "xg_away": 2.0})[1] > 0


def test_built_boxing_scores_agree_with_odds(built):
    for m in built[0]["boxing_day"]["matches"]:
        h, a = m["score"]
        best = max(("h", m["p_home"]), ("d", m["p_draw"]), ("a", m["p_away"]), key=lambda x: x[1])[0]
        assert best == ("h" if h > a else "a" if a > h else "d"), m

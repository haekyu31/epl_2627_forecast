"""모든 분석을 모아 대시보드용 JSON 하나로 내보낸다.

시뮬레이션 결과(순위표·what-if·백테스트·보정·박싱데이·영입 후보)는 data/processed/sim_results.json에
'모델 지문'(예측 모델 코드·입력 데이터의 해시, 시뮬레이션 횟수)과 함께 저장해 두고 재사용한다.
지문이 달라지면(모델이 바뀌면) 빌드를 멈추고 알린다. 사용자 확인 후에만 --resimulate로 다시 돌린다.

실행: python -m src.build_data              (저장된 시뮬레이션 결과 사용, 몇 초)
      python -m src.build_data --resimulate (시뮬레이션 다시 실행, 약 1~2분 — 사용자 확인 후)
"""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from src.backtest import backtest_2526
from src.calibrate import calibrate
from src.fixtures import boxing_day
from src.availability import availability, suspension_games
from src.boxing_story import after_boxing_story
from src.defcon import adjust_defcon
from src.history import boxing_history, history_all
from src.january import january_effect
from src.key_players import key_players
from src.load import (META, check_fixtures, PROCESSED, RAW, ROOT, load_matches, load_players, load_remaining,
                      load_team_colors, load_team_map, load_team_short)
from src.ratings import rate_players
from src.recruit import recruits_all
from src.positions import diagnose, league_avg, top_needs
from src.simulate import boxing_odds, current_table, simulate_season
from src.strength import fit_strength
from src.validation import load_validation
from src.whatif import whatif_all

GAMEWEEK = 14
COLLECTED = "2026-12-10"
SOURCE = "데이터: football-data.co.uk, Fantasy Premier League (2026-12-10 수집, 14라운드 기준)"


SIM_CACHE = PROCESSED / "sim_results.json"
# 예측 결과를 바꾸는 코드와 데이터. 여기 있는 파일이 바뀌면 저장된 시뮬레이션 결과를 쓰지 않는다.
MODEL_FILES = [ROOT / "src" / f for f in ("strength.py", "simulate.py", "calibrate.py", "backtest.py", "history.py",
                                          "whatif.py", "recruit.py", "fixtures.py", "positions.py", "defcon.py")]
INPUT_FILES = sorted(RAW.glob("epl_matches_*.csv")) + [RAW / "fpl_fixtures_2026-12-10.json",
                                                       RAW / "fpl_bootstrap-static_2026-12-10.json"]


class SimulationOutdated(RuntimeError):
    """저장된 시뮬레이션 결과가 없거나 지금 모델과 맞지 않음."""


def fingerprint(paths, extra: dict) -> dict:
    fp = {Path(p).name: hashlib.sha256(Path(p).read_bytes()).hexdigest()[:16] for p in paths}
    return fp | {k: str(v) for k, v in extra.items()}


def changed_items(old: dict, new: dict) -> list[str]:
    return sorted(k for k in set(old) | set(new) if old.get(k) != new.get(k))


def model_fingerprint(n_sims: int) -> dict:
    teams = pd.read_csv(META / "team_name_map.csv", encoding="utf-8")[["fpl_id", "football_data_name"]]
    return fingerprint(MODEL_FILES + INPUT_FILES,
                       {"n_sims": n_sims, "team_map": hashlib.sha256(teams.to_csv().encode()).hexdigest()[:16]})


def _r(x, n=4):
    return round(float(x), n)


YOUTH_MAX_AGE = 22  # 출전 0분 + 22세 미만 = 1군 영입이 아닌 유스(아카데미) 등록으로 본다


def is_real_signing(df: pd.DataFrame) -> pd.Series:
    """여름 영입 평가에 넣을 선수: 바로 임대 간 선수와 출전 0분 유스 선수는 뺀다."""
    loaned = df["news"].fillna("").str.contains("on loan", case=False)
    youth = (df["minutes"] <= 0) & (df["age"] < YOUTH_MAX_AGE)
    return ~(loaned | youth)


def _new_signings(players: pd.DataFrame) -> dict:
    out = {}
    for team, g in players.groupby("team"):
        mins = g["minutes"].sum()
        new = g[g["new_signing"] & is_real_signing(g)]
        top = new.sort_values("minutes", ascending=False)  # 여름 영입 전원(출전 시간 순)
        out[team] = {
            "count": int(len(new)),
            "minutes_share": _r(new["minutes"].sum() / mins if mins else 0),
            "list": [{"id": int(i), "name": n, "pos": p, "minutes": int(m)}
                    for i, n, p, m in zip(top["id"], top["name"], top["pos"], top["minutes"])],
        }
    return out


GK_PREVENTED_MAX = -2.0   # 골키퍼: 실제 실점 − 기대실점이 2골 이상이면 아쉬움
DEF_SCORE_MAX = 40        # 수비수: 만족도 40점 미만('아쉬움') 중 가장 낮은 1명


def defensive_under(rated: pd.DataFrame, min_minutes: int = 450) -> dict:
    """팀별 아쉬운 골키퍼·수비수 (공격포인트로는 평가할 수 없어 포지션별 기준을 따로 둔다)."""
    r = rated[rated["minutes"] >= min_minutes]
    out: dict[str, list] = {}
    for team, g in r.groupby("team"):
        lst = []
        d = g[(g["pos"] == "DEF") & (g["score"] < DEF_SCORE_MAX)].sort_values("score").head(1)
        lst += [{"id": int(x.id), "name": x.name, "pos": "DEF", "minutes": int(x.minutes), "kind": "def"}
                for x in d.itertuples()]
        k = g[g["pos"] == "GKP"].assign(prevented=lambda t: t["xgc"] - t["gc"])
        k = k[k["prevented"] <= GK_PREVENTED_MAX].sort_values("prevented").head(1)
        lst += [{"id": int(x.id), "name": x.name, "pos": "GKP", "minutes": int(x.minutes), "kind": "gk",
                 "prevented": round(float(x.prevented), 1)} for x in k.itertuples()]
        if lst:
            out[team] = lst
    return out


def likely_score(m: dict, max_goals: int = 8) -> list[int]:
    """예상 스코어 = 가장 유력한 결과(승·무·패) 안에서 가장 흔한 정확한 스코어 (예상 골 수 기준 포아송).
    정확한 스코어 하나만 보면 승리 확률이 높아도 1-1이 1등이 되기 쉬워, 결과 확률과 같은 방향이 되도록 한다."""
    from scipy.stats import poisson
    outcome = max(("h", m["p_home"]), ("d", m["p_draw"]), ("a", m["p_away"]), key=lambda x: x[1])[0]
    ok = {"h": lambda i, j: i > j, "d": lambda i, j: i == j, "a": lambda i, j: i < j}[outcome]
    grid = [(poisson.pmf(i, m["xg_home"]) * poisson.pmf(j, m["xg_away"]), i, j)
            for i in range(max_goals) for j in range(max_goals) if ok(i, j)]
    _, i, j = max(grid)
    return [int(i), int(j)]


def weakest_defenders(rated: pd.DataFrame, min_minutes: int = 450) -> dict:
    """팀별 대체·보완 대상 수비수: 450분 이상 뛴 수비수 중 만족도가 가장 낮은 선수 (화면 설명용, 계산에는 안 씀)."""
    d = rated[(rated["pos"] == "DEF") & (rated["minutes"] >= min_minutes) & rated["score"].notna()]
    return {t: {"name": g.loc[g["score"].idxmin(), "name"], "score": int(g["score"].min())} for t, g in d.groupby("team")}


def _with_scores(records: list[dict], scores: dict) -> list[dict]:
    """선수 레코드에 만족도 점수·등급을 붙인다(없으면 점수 None, '출전 부족')."""
    return [r | scores.get(r["id"], {"score": None, "grade": "출전 부족", "avail": None}) for r in records]


def _luck(cur: pd.DataFrame) -> dict:
    h = cur.assign(team=cur["home"], gf=cur["hg"], ga=cur["ag"], xgf=cur["hxg"], xga=cur["axg"])
    a = cur.assign(team=cur["away"], gf=cur["ag"], ga=cur["hg"], xgf=cur["axg"], xga=cur["hxg"])
    t = pd.concat([h, a]).groupby("team")[["gf", "ga", "xgf", "xga"]].sum()
    return {team: {"gf": int(r.gf), "ga": int(r.ga), "xgf": _r(r.xgf, 1), "xga": _r(r.xga, 1)} for team, r in t.iterrows()}


def run_simulations(n_sims: int) -> dict:
    """오래 걸리는 시뮬레이션만 모아 JSON으로 저장할 수 있는 형태로 돌려준다."""
    team_map = load_team_map(META / "team_name_map.csv")
    short = load_team_short(META / "team_name_map.csv")
    cur = load_matches(RAW / "epl_matches_2026-27.csv")
    prev = load_matches(RAW / "epl_matches_2025-26.csv")
    remaining = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", team_map)
    check_fixtures(cur, remaining)
    players = adjust_defcon(load_players(RAW / "fpl_bootstrap-static_2026-12-10.json", team_map), cur)
    needs = top_needs(diagnose(players))

    sd, calib_rows = calibrate(n_sims=min(n_sims, 4000))
    s = fit_strength(cur, prev)
    sim = simulate_season(s, cur, remaining, n_sims=n_sims, strength_sd=sd)
    sim = sim.sort_values(["mean_rank", "exp_pts"], ascending=[True, False])
    table_now = current_table(cur)
    table = []
    for team, r in sim.iterrows():
        table.append({
            "team": team, "short": short[team],
            "cur_rank": int(r["cur_rank"]), "cur_pts": int(r["cur_pts"]),
            "played": int(table_now.loc[team, "played"]), "gd": int(table_now.loc[team, "gd"]),
            "exp_pts": _r(r["exp_pts"], 1), "median_rank": int(r["median_rank"]),
            "mean_rank": _r(r["mean_rank"], 2),
            "p_title": _r(r["p_title"]), "p_top4": _r(r["p_top4"]), "p_releg": _r(r["p_releg"]),
            "rank_probs": [_r(r[f"rank_{i}"]) for i in range(1, 21)],
            "attack": _r(s.attack[team], 3), "defense": _r(s.defense[team], 3),
        })
    return {
        "strength_sd": sd,
        "calibration": calib_rows,
        "table": table,
        "whatif": whatif_all(s, cur, remaining, needs, n_sims=n_sims, strength_sd=sd),
        "recruits": recruits_all(s, cur, remaining, players, needs, n_sims=n_sims, strength_sd=sd),
        "backtest": {k: _r(v, 3) for k, v in backtest_2526(n_sims=n_sims, strength_sd=sd).items()},
        "boxing_day": boxing_day(s, remaining, n_sims=n_sims, strength_sd=sd),
        "boxing_odds": boxing_odds(s, cur, remaining, n_sims=n_sims, strength_sd=sd),
    }


def load_simulations(n_sims: int, cache_path=SIM_CACHE, resimulate: bool = False) -> dict:
    fp = model_fingerprint(n_sims)
    cache_path = Path(cache_path)
    if resimulate:
        sims = run_simulations(n_sims)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps({"fingerprint": fp, "results": sims}, ensure_ascii=False, allow_nan=False),
                              encoding="utf-8")
        return sims
    if not cache_path.exists():
        raise SimulationOutdated(f"저장된 시뮬레이션 결과가 없습니다({cache_path.name}). "
                                 "확인 후 python -m src.build_data --resimulate 로 한 번 실행하세요.")
    cached = json.loads(cache_path.read_text(encoding="utf-8"))
    changed = changed_items(cached["fingerprint"], fp)
    if changed:
        raise SimulationOutdated("예측 모델(코드·입력 데이터·시뮬레이션 횟수)이 저장된 결과와 다릅니다: "
                                 f"{', '.join(changed)}. 확인 후 python -m src.build_data --resimulate 로 다시 실행하세요.")
    return cached["results"]


def build(out_path, n_sims: int = 10000, cache_path=SIM_CACHE, resimulate: bool = False) -> dict:
    sims = load_simulations(n_sims, cache_path, resimulate)
    team_map = load_team_map(META / "team_name_map.csv")
    cur = load_matches(RAW / "epl_matches_2026-27.csv")
    remaining = load_remaining(RAW / "fpl_fixtures_2026-12-10.json", team_map)
    players = adjust_defcon(load_players(RAW / "fpl_bootstrap-static_2026-12-10.json", team_map), cur)
    diag = diagnose(players)
    table_now = current_table(cur)
    rated = rate_players(players)
    scores = {int(i): {"score": None if pd.isna(s) else int(s), "grade": g}
              for i, s, g in zip(rated["id"], rated["score"], rated["grade"])}
    avail = {int(i): {"avail": availability(st, nw, suspension_games(nw, tm, remaining) if st == "s" else None)}
             for i, st, nw, tm in zip(players["id"], players["status"], players["news"], players["team"])}
    scores = {i: v | avail.get(i, {"avail": None}) for i, v in scores.items()}
    def_under = defensive_under(rated)

    positions = {}
    for team, g in diag.groupby("team"):
        positions[team] = {row.pos: {"prod90": _r(row.prod90), "top_share": _r(row.top_share),
                                     "unavail_share": _r(row.unavail_share), "age_w": _r(row.age_w, 1),
                                     "need": _r(row.need, 3)} for row in g.itertuples()}


    data = {
        "meta": {"collected": COLLECTED, "gameweek": GAMEWEEK, "n_sims": n_sims, "source": SOURCE,
                 "played": int(len(cur)), "remaining": int(len(remaining)), "strength_sd": sims["strength_sd"]},
        "table": sims["table"],
        "positions": positions,
        "league_avg": {p: {k: _r(v) for k, v in m.items()} for p, m in league_avg(diag).items()},
        "needs": top_needs(diag),
        "whatif": sims["whatif"],
        "recruits": sims["recruits"],
        "backtest": sims["backtest"],
        "history": history_all(),
        "weakest_def": weakest_defenders(rated),
        "validation": load_validation(),  # 지난 3시즌 검증 (python -m src.validation 으로 미리 계산)
        "january": january_effect(),
        "players": {t: {"key": _with_scores(d["key"], scores),
                        "under": _with_scores([u | {"kind": "att"} for u in d["under"]] + def_under.get(t, []), scores)}
                    for t, d in key_players().items()},
        "calibration": sims["calibration"],
        "new_signings": {t: v | {"list": _with_scores(v["list"], scores)} for t, v in _new_signings(players).items()},
        "luck": _luck(cur),
        "boxing_day": sims["boxing_day"] | {"matches": [m | {"score": likely_score(m)} for m in sims["boxing_day"]["matches"]]},
        "boxing_odds": sims["boxing_odds"],
        "boxing_history": boxing_history(),
        "after_boxing": after_boxing_story(),
        "teams": load_team_colors(META / "team_name_map.csv"),
        "default_team": str(table_now["rank"].idxmin()),
    }
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=1), encoding="utf-8")
    return data


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="대시보드 데이터 만들기")
    ap.add_argument("--resimulate", action="store_true", help="시뮬레이션을 다시 돌린다(약 1~2분, 사용자 확인 후)")
    args = ap.parse_args()
    try:
        d = build(PROCESSED / "dashboard_data.json", resimulate=args.resimulate)
    except SimulationOutdated as e:
        raise SystemExit(f"멈춤: {e}")
    print(f"saved: {PROCESSED / 'dashboard_data.json'}")
    for r in d["table"][:5]:
        print(f"{r['median_rank']:>2}위 {r['team']:<14} 현재 {r['cur_rank']:>2}위 {r['cur_pts']:>2}점 → 예상 {r['exp_pts']}점 "
              f"우승 {r['p_title']:.0%} 4위권 {r['p_top4']:.0%}")

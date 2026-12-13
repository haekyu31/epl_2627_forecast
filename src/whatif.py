"""보강 what-if: 약한 라인을 리그 평균(1.0)까지 올렸을 때 예상 순위."""
from src.simulate import simulate_season
from src.strength import Strength

LINE_OF = {"GKP": "defense", "DEF": "defense", "MID": "attack", "FWD": "attack"}


def boost(s: Strength, team: str, line: str) -> Strength:
    if line == "attack":
        att = dict(s.attack)
        att[team] = max(att[team], 1.0)
        return s.copy_with(attack=att)
    if line == "defense":
        dfn = dict(s.defense)
        dfn[team] = min(dfn[team], 1.0)
        return s.copy_with(defense=dfn)
    raise ValueError(f"line must be 'attack' or 'defense': {line}")


def whatif_all(s: Strength, played, remaining, needs: dict, n_sims: int = 10000, strength_sd: float = 0.0) -> dict:
    out = {}
    for team, pos_list in needs.items():
        line = LINE_OF[pos_list[0]]
        boosted = boost(s, team, line)
        changed = getattr(boosted, line)[team] != getattr(s, line)[team]
        r = simulate_season(boosted, played, remaining, n_sims=n_sims, strength_sd=strength_sd).loc[team]
        out[team] = {"pos": pos_list[0], "line": line, "changed": bool(changed),
                     "median_rank": int(r["median_rank"]), "mean_rank": round(float(r["mean_rank"]), 2),
                     "p_top4": float(r["p_top4"]), "p_releg": float(r["p_releg"]),
                     "exp_pts": round(float(r["exp_pts"]), 1)}
    return out

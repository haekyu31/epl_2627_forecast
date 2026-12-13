"""과거 시즌: 14라운드 시점(날짜순 앞 140경기로 근사) 순위가 최종 순위와 얼마나 달랐나."""
import pandas as pd

from src.load import RAW, load_matches
from src.simulate import current_table

SEASONS = ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26"]
CUTOFF = 140


def rank_movement(season: pd.DataFrame, cutoff: int = CUTOFF, label: str | None = None) -> dict:
    mid = current_table(season.iloc[:cutoff])["rank"]
    fin = current_table(season)["rank"].reindex(mid.index)
    ch = mid - fin  # +면 순위 상승
    leader, champion = mid.idxmin(), fin.idxmin()
    top4 = set(mid[mid <= 4].index) & set(fin[fin <= 4].index)
    bot3 = set(mid[mid >= 18].index) & set(fin[fin >= 18].index)
    return {
        "season": label,
        "mean_abs": round(float(ch.abs().mean()), 2),
        "n_5plus": int((ch.abs() >= 5).sum()),
        "top4_kept": len(top4),
        "bot3_kept": len(bot3),
        "leader": leader, "champion": champion, "leader_won": bool(leader == champion),
        "best_climber": {"team": ch.idxmax(), "change": int(ch.max())},
        "worst_faller": {"team": ch.idxmin(), "change": int(ch.min())},
    }


def history_all(seasons: list[str] = SEASONS) -> dict:
    rows = [rank_movement(load_matches(RAW / f"epl_matches_{s}.csv"), label=s) for s in seasons]
    n = len(rows)
    return {
        "seasons": rows,
        "summary": {
            "n_seasons": n,
            "mean_abs": round(sum(r["mean_abs"] for r in rows) / n, 2),
            "n_5plus": round(sum(r["n_5plus"] for r in rows) / n, 1),
            "top4_kept": round(sum(r["top4_kept"] for r in rows) / n, 1),
            "bot3_kept": round(sum(r["bot3_kept"] for r in rows) / n, 1),
            "leader_won": sum(r["leader_won"] for r in rows),
        },
    }


def window_ppg(season: pd.DataFrame, year: int) -> pd.Series:
    """박싱데이 구간(12/20~1/5) 팀별 경기당 승점."""
    w = season[(season["date"] >= f"{year}-12-20") & (season["date"] <= f"{year + 1}-01-05")]
    hp = 3 * (w["hg"] > w["ag"]) + (w["hg"] == w["ag"])
    ap = 3 * (w["ag"] > w["hg"]) + (w["hg"] == w["ag"])
    pts = pd.concat([pd.Series(hp.values, w["home"].values), pd.Series(ap.values, w["away"].values)])
    return pts.groupby(level=0).mean()


def boxing_history(seasons: list[str] = SEASONS) -> dict:
    """지난 시즌 우승팀이 박싱데이 구간에서 얼마나 승점을 땄나."""
    rows = []
    for label in seasons:
        season = load_matches(RAW / f"epl_matches_{label}.csv")
        w = window_ppg(season, int(label[:4]))
        champ = current_table(season)["rank"].idxmin()
        rows.append({"season": label, "champion": champ, "champ_ppg": round(float(w[champ]), 2),
                     "champ_window_rank": int(w.rank(ascending=False, method="min")[champ])})
    return {"seasons": rows, "summary": {"champ_ppg_min": min(r["champ_ppg"] for r in rows),
                                         "champ_top3": sum(r["champ_window_rank"] <= 3 for r in rows)}}

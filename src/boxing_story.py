"""박싱데이 직후(1/5) 1위가 그대로 우승했나, 아니면 다른 팀이 역전 우승했나 (지난 시즌 기록).
모델 입력이 아닌 과거 기록 정리라 시뮬레이션 캐시 지문(MODEL_FILES)에는 넣지 않는다."""
from src.history import SEASONS
from src.load import RAW, load_matches
from src.simulate import current_table


def after_boxing_story(seasons: list[str] = SEASONS) -> dict:
    rows = []
    for label in seasons:
        m = load_matches(RAW / f"epl_matches_{label}.csv")
        after = current_table(m[m["date"] <= f"{int(label[:4]) + 1}-01-05"])
        leader, champ = after["rank"].idxmin(), current_table(m)["rank"].idxmin()
        rows.append({"season": label, "leader": leader, "leader_pts": int(after.loc[leader, "pts"]),
                     "champion": champ, "kept": bool(leader == champ),
                     "champ_rank_after": int(after.loc[champ, "rank"]),
                     "gap_after": int(after.loc[leader, "pts"] - after.loc[champ, "pts"])})
    return {"seasons": rows, "summary": {"n": len(rows), "kept": sum(r["kept"] for r in rows)}}

"""현재 순위표와 남은 경기 몬테카를로 시뮬레이션 (포아송 득점 모델)."""
import numpy as np
import pandas as pd

from src.strength import Strength


def _rank(pts, gd, gf):
    """승점 → 득실차 → 다득점 순으로 1위부터. 마지막 축(팀)에 대해 계산."""
    score = pts * 1e8 + (gd + 1000) * 1e4 + gf
    order = np.argsort(-score, axis=-1, kind="stable")
    return np.argsort(order, axis=-1, kind="stable") + 1


def current_table(played: pd.DataFrame) -> pd.DataFrame:
    h = played.assign(team=played["home"], gf=played["hg"], ga=played["ag"])
    a = played.assign(team=played["away"], gf=played["ag"], ga=played["hg"])
    rows = pd.concat([h, a])[["team", "gf", "ga"]]
    rows["pts"] = np.select([rows["gf"] > rows["ga"], rows["gf"] == rows["ga"]], [3, 1], 0)
    t = rows.groupby("team").agg(played=("gf", "size"), pts=("pts", "sum"), gf=("gf", "sum"), ga=("ga", "sum"))
    t["gd"] = t["gf"] - t["ga"]
    t = t.sort_index()
    t["rank"] = _rank(t["pts"].to_numpy(), t["gd"].to_numpy(), t["gf"].to_numpy())
    return t


def _poisson_inv(u: np.ndarray, lam) -> np.ndarray:
    """균등난수 u를 포아송(lam) 값으로 바꾼다(역누적분포). 같은 u에서 lam이 커지면 결과는 줄지 않는다.
    아직 결정되지 않은 칸만 남겨 가며 누적확률을 더한다(빠름)."""
    u = np.ascontiguousarray(u)
    lam = np.ascontiguousarray(np.broadcast_to(lam, u.shape), dtype=float)
    k = np.zeros(u.shape, dtype=int)
    flat_k = k.reshape(-1)
    p = np.exp(-lam.reshape(-1))
    cdf = p.copy()
    idx = np.flatnonzero(u.reshape(-1) > cdf)
    uf, lf, pf, cf = u.reshape(-1)[idx], lam.reshape(-1)[idx], p[idx], cdf[idx]
    kk = np.zeros(idx.size, dtype=int)
    while idx.size:
        kk += 1
        pf = pf * lf / kk
        cf = cf + pf
        flat_k[idx] = kk
        m = (uf > cf) & (pf > 1e-15)
        idx, uf, lf, pf, cf, kk = idx[m], uf[m], lf[m], pf[m], cf[m], kk[m]
    return k


def _lambdas(s: Strength, home, away):
    lam_h = np.array([s.home_goals * s.attack[h] * s.defense[a] for h, a in zip(home, away)])
    lam_a = np.array([s.away_goals * s.attack[a] * s.defense[h] for h, a in zip(home, away)])
    return lam_h, lam_a


def sample_goals(s: Strength, home, away, n_sims: int, rng: np.random.Generator,
                 strength_sd: float = 0.0, teams: list | None = None,
                 s_after: Strength | None = None, late=None):
    """경기별 득점 샘플 (n_sims, G) 두 개.

    - strength_sd > 0이면 시뮬레이션마다 팀별 공격·수비 배율에 exp(N(0, sd)) 배수를 곱한다.
    - s_after와 late(경기별 True/False)를 주면 late 경기는 s_after 전력으로 뽑는다.
    - 공통 난수: 전력 배수와 균등난수를 전력과 상관없이 같은 순서로 먼저 뽑고 역누적분포로 바꾼다.
      그래서 같은 seed라면 전력이 바뀐 경기만 결과가 달라지고, 그 차이도 한 방향(강해지면 득점 ≥)이다.
    """
    home, away = list(home), list(away)
    teams = list(teams) if teams is not None else sorted(s.attack)
    idx = {t: i for i, t in enumerate(teams)}
    hi = np.array([idx[t] for t in home], dtype=int)
    ai = np.array([idx[t] for t in away], dtype=int)
    lam_h, lam_a = _lambdas(s, home, away)
    if s_after is not None and late is not None:
        late = np.asarray(late, dtype=bool)
        lh2, la2 = _lambdas(s_after, home, away)
        lam_h, lam_a = np.where(late, lh2, lam_h), np.where(late, la2, lam_a)
    if strength_sd > 0:
        fa = np.exp(rng.normal(0.0, strength_sd, size=(n_sims, len(teams))))  # 공격 배수
        fd = np.exp(rng.normal(0.0, strength_sd, size=(n_sims, len(teams))))  # 수비(실점) 배수
        lam_h = lam_h * fa[:, hi] * fd[:, ai]
        lam_a = lam_a * fa[:, ai] * fd[:, hi]
    u_h = rng.random((n_sims, len(hi)))
    u_a = rng.random((n_sims, len(hi)))
    return _poisson_inv(u_h, lam_h), _poisson_inv(u_a, lam_a)


def simulate_season(s: Strength, played: pd.DataFrame, remaining: pd.DataFrame,
                    n_sims: int = 10000, seed: int = 42, strength_sd: float = 0.0,
                    s_after: Strength | None = None, from_event: int = 21, window: tuple | None = None) -> pd.DataFrame:
    """strength_sd > 0이면 시뮬레이션마다 팀별 공격·수비 배율에 exp(N(0, sd)) 배수를 곱해
    '팀 전력 자체도 확실하지 않다'(폼·부상·감독 교체)를 반영한다.
    s_after가 있으면 event >= from_event 경기(1월 이적 이후)는 s_after로 뽑는다.
    공통 난수(sample_goals 참고) 덕분에 같은 seed로 s_after=s를 주면 나누지 않은 결과와 완전히 같다."""
    table = current_table(played)
    teams = list(table.index)
    idx = {t: i for i, t in enumerate(teams)}
    T, G = len(teams), len(remaining)

    hi = remaining["home"].map(idx).to_numpy()
    ai = remaining["away"].map(idx).to_numpy()

    rng = np.random.default_rng(seed)
    # 라운드가 비어 있는(연기돼 아직 날짜가 없는) 경기는 1월 이후로 본다
    late = (remaining["event"].isna() | (remaining["event"] >= from_event)).to_numpy() if s_after is not None else None
    gh, ga = sample_goals(s, remaining["home"].tolist(), remaining["away"].tolist(), n_sims, rng,
                          strength_sd, teams=teams, s_after=s_after, late=late)

    H = np.zeros((G, T)); H[np.arange(G), hi] = 1
    A = np.zeros((G, T)); A[np.arange(G), ai] = 1
    ph = 3 * (gh > ga) + (gh == ga)
    pa = 3 * (ga > gh) + (gh == ga)

    pts = table["pts"].to_numpy() + ph @ H + pa @ A
    gf = table["gf"].to_numpy() + gh @ H + ga @ A
    gc = table["ga"].to_numpy() + ga @ H + gh @ A
    ranks = _rank(pts, gf - gc, gf)  # (n_sims, T)
    if window is not None:
        w = remaining["event"].between(*window).to_numpy()
        return teams, ranks, ph[:, w] @ H[w] + pa[:, w] @ A[w]

    out = pd.DataFrame(index=pd.Index(teams, name="team"))
    out["cur_rank"] = table["rank"]
    out["cur_pts"] = table["pts"]
    out["exp_pts"] = pts.mean(axis=0)
    out["median_rank"] = np.round(np.median(ranks, axis=0)).astype(int)
    out["mean_rank"] = ranks.mean(axis=0)
    out["p_title"] = (ranks == 1).mean(axis=0)
    out["p_top4"] = (ranks <= 4).mean(axis=0)
    out["p_releg"] = (ranks >= 18).mean(axis=0)
    for r in range(1, T + 1):
        out[f"rank_{r}"] = (ranks == r).mean(axis=0)
    return out


BUCKETS = [("5점 이하", 0, 5), ("6~8점", 6, 8), ("9~11점", 9, 11), ("12점 이상", 12, 99)]


def boxing_odds(s: Strength, played: pd.DataFrame, remaining: pd.DataFrame, n_sims: int = 10000,
                seed: int = 42, strength_sd: float = 0.0, rounds: tuple = (16, 20)) -> dict:
    """박싱데이 구간 승점별 최종 결과. 순위표와 같은 seed·난수라 구간별 확률을 비중으로 평균하면 순위표 확률과 같다."""
    teams, ranks, wp = simulate_season(s, played, remaining, n_sims=n_sims, seed=seed,
                                       strength_sd=strength_sd, window=rounds)
    out = {}
    for i, t in enumerate(teams):
        buckets = []
        for label, lo, hi in BUCKETS:
            m = (wp[:, i] >= lo) & (wp[:, i] <= hi)
            r = ranks[m, i]
            n = int(m.sum())
            buckets.append({"label": label, "share": n / n_sims,
                            "p_title": float((r == 1).mean()) if n else 0.0,
                            "p_top4": float((r <= 4).mean()) if n else 0.0,
                            "p_releg": float((r >= 18).mean()) if n else 0.0})
        out[t] = {"buckets": buckets}
    return out

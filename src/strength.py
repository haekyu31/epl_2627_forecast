"""팀 전력(공격·수비 배율) 추정.

홈 기대득점 = home_goals × attack[홈] × defense[원정]
원정 기대득점 = away_goals × attack[원정] × defense[홈]
defense는 클수록 많이 실점한다(약하다).
"""
from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Strength:
    attack: dict = field(default_factory=dict)
    defense: dict = field(default_factory=dict)
    home_goals: float = 1.5
    away_goals: float = 1.2

    def copy_with(self, **kw) -> "Strength":
        return replace(self, **kw)


def _goal_signal(df: pd.DataFrame, xg_weight: float) -> pd.DataFrame:
    """득점 지표 = xg_weight × xG + (1 − xg_weight) × 실제 득점. xG가 없으면 실제 득점."""
    h = np.where(df["hxg"].isna(), df["hg"], xg_weight * df["hxg"] + (1 - xg_weight) * df["hg"])
    a = np.where(df["axg"].isna(), df["ag"], xg_weight * df["axg"] + (1 - xg_weight) * df["ag"])
    return pd.DataFrame({"home": df["home"], "away": df["away"], "h": h, "a": a})


def _ratios(df: pd.DataFrame, xg_weight: float):
    g = _goal_signal(df, xg_weight)
    scored = pd.concat([g.groupby("home")["h"].sum(), g.groupby("away")["a"].sum()], axis=1).sum(axis=1)
    conceded = pd.concat([g.groupby("home")["a"].sum(), g.groupby("away")["h"].sum()], axis=1).sum(axis=1)
    games = pd.concat([g["home"], g["away"]]).value_counts()
    avg = (g["h"].sum() + g["a"].sum()) / (2 * len(g))
    attack = scored / games / avg
    defense = conceded / games / avg
    return attack, defense, g["h"].mean(), g["a"].mean()


def fit_strength(cur: pd.DataFrame, prev: pd.DataFrame | None = None,
                 prev_weight: float = 0.25, xg_weight: float = 0.5) -> Strength:
    att, dfn, hg, ag = _ratios(cur, xg_weight)
    teams = sorted(set(cur["home"]) | set(cur["away"]))
    if prev is not None:
        p_att, p_def, _, _ = _ratios(prev, xg_weight)
        for t in teams:
            if t in p_att.index:
                att[t] = (1 - prev_weight) * att[t] + prev_weight * p_att[t]
                dfn[t] = (1 - prev_weight) * dfn[t] + prev_weight * p_def[t]
    att = att[teams] / att[teams].mean()
    dfn = dfn[teams] / dfn[teams].mean()
    return Strength(attack=att.to_dict(), defense=dfn.to_dict(),
                    home_goals=float(hg), away_goals=float(ag))

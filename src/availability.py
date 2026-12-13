"""FPL 상태·소식으로 부상·징계 배지를 만든다 (2026-12-10 기준 데이터).
- 부상(i): 아이콘 하나만 (복귀 예정일은 표시 안 함)
- 징계(s): 남은 결장 경기 수. FPL 'Suspended until 19 Dec'은 19일 경기부터 출전 가능하다는 뜻이라
  그 전 팀 경기 수를 센다 (2026-12-10 기준 6명 모두 경고 5장·퇴장 규정과 일치 확인)
- 불투명(d)·출전 확률은 표시 안 함"""
import re

import pandas as pd

MONTH = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                                     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}


def suspension_games(news: str, team: str, remaining: pd.DataFrame, year: int = 2026) -> int | None:
    m = re.search(r"until (\d{1,2}) ([A-Z][a-z]{2})", news or "")
    if not m or m[2] not in MONTH:
        return None
    mon = MONTH[m[2]]
    until = pd.Timestamp(year + (1 if mon < 7 else 0), mon, int(m[1]), tz="UTC")
    own = remaining[(remaining["home"] == team) | (remaining["away"] == team)]
    return int((own["kickoff"] < until).sum())


def availability(status: str, news: str, games) -> dict | None:
    if status == "i":
        return {"kind": "i", "label": "부상"}
    if status == "s":
        return {"kind": "s", "label": f"징계 · {int(games)}경기" if games else "징계"}
    return None

"""원본 데이터 받기: python -m src.download

data/raw/ 에 없는 파일만 받는다 (이미 있는 파일은 덮어쓰지 않음).
주의: FPL API는 '지금' 시점 데이터를 준다. 이 프로젝트 결과는 2026-12-10(14라운드) 스냅샷 기준이라,
나중에 받으면 같은 파일 이름이어도 내용(라운드 수)이 달라져 결과가 바뀐다.
"""
from pathlib import Path
from urllib.request import Request, urlopen

from src.load import RAW

FD = "https://www.football-data.co.uk/mmz4281/{}/E0.csv"
SOURCES = {f"epl_matches_{s}.csv": FD.format(c) for s, c in [
    ("2021-22", "2122"), ("2022-23", "2223"), ("2023-24", "2324"),
    ("2024-25", "2425"), ("2025-26", "2526"), ("2026-27", "2627")]}
SOURCES |= {
    "fpl_bootstrap-static_2026-12-10.json": "https://fantasy.premierleague.com/api/bootstrap-static/",
    "fpl_fixtures_2026-12-10.json": "https://fantasy.premierleague.com/api/fixtures/",
}


def _fetch(url: str) -> bytes:
    with urlopen(Request(url, headers={"User-Agent": "epl-forecast-study"}), timeout=60) as r:
        return r.read()


def download_all(dest: Path = RAW, fetch=_fetch) -> list[str]:
    dest.mkdir(parents=True, exist_ok=True)
    saved = []
    for name, url in SOURCES.items():
        path = dest / name
        if path.exists():
            continue
        path.write_bytes(fetch(url))
        saved.append(name)
    return saved


if __name__ == "__main__":
    got = download_all()
    print("받은 파일:", ", ".join(got) if got else "없음 (모두 이미 있음)")

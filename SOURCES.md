# 데이터 출처

모든 데이터는 2026-12-10에 받았다. `data/raw/`의 파일은 받은 그대로이며 수정하지 않는다. 정제한 데이터는 `data/processed/`에 저장한다.

| 파일 (`data/raw/`) | 내용 | 출처 |
|---|---|---|
| `epl_matches_2026-27.csv` | 2026-27 EPL 140경기 (2026-08-21 ~ 2026-12-06): 스코어, 슈팅, xG(`HxG`/`AxG`), 코너, 카드, 배당률 | https://www.football-data.co.uk/mmz4281/2627/E0.csv |
| `epl_matches_2025-26.csv` | 2025-26 EPL 380경기 전체. **xG 컬럼 없음** | https://www.football-data.co.uk/mmz4281/2526/E0.csv |
| `epl_matches_2021-22.csv` ~ `epl_matches_2024-25.csv` | 과거 4시즌 EPL 각 380경기 (14라운드 이후 순위 변동 분석·불확실성 보정용). xG 없음 | https://www.football-data.co.uk/mmz4281/{2122,2223,2324,2425}/E0.csv |
| `fpl_bootstrap-static_2026-12-10.json` | 팀 20개, 선수 679명 시즌 누적 기록(14라운드까지), 포지션 코드 | https://fantasy.premierleague.com/api/bootstrap-static/ |
| `fpl_fixtures_2026-12-10.json` | 380경기 전체 일정·결과 (남은 240경기 포함) | https://fantasy.premierleague.com/api/fixtures/ |

## 메타정보 (`data/meta/`)

| 파일 | 내용 |
|---|---|
| `football-data_notes.txt` | football-data.co.uk 컬럼 약어 설명 (https://www.football-data.co.uk/notes.txt) |
| `fpl_fields.md` | FPL 필드 설명 — 공식 문서가 없어 데이터를 보고 직접 정리 |
| `team_name_map.csv` | 두 소스의 팀 이름 매핑 (FPL `Man Utd` ↔ football-data `Man United` 등) + 팀 배지 색(`color` 배경, `text_color` 글자 — 대표 홈 유니폼 색, 대비 4.5:1 이상, 미리 정해 저장) |

## 대시보드 출처 표기 문구

> 데이터: football-data.co.uk, Fantasy Premier League (2026-12-10 수집, 14라운드 기준)

## 두 출처 대조 검증 (2026-12-10, `tests/test_data_integrity.py`)

FPL(프리미어리그 공식 판타지 게임 API)의 선수 기록이 실제 경기 결과와 맞는지, 독립 출처인 football-data.co.uk와 대조했다. 데이터를 다시 받으면 `python -m pytest tests/test_data_integrity.py`로 다시 확인한다.

| 확인 항목 | 결과 |
|---|---|
| 종료된 경기 140개의 대진·스코어 | 140/140 일치 |
| 팀별 득점 = 선수 골 합계 + 상대 자책골 | 20팀 모두 일치 (리그 전체 385골) |
| 선수 시즌 누적 골·도움 = 경기별 기록 합계 | 전원 일치 |
| 팀당 경기별 선발 인원·출전 시간 | 선발 10.9~11.1명, 출전 971~996분 (11명×90분 = 990분) |
| 팀별 xG 합계 (FPL vs football-data) | 상관 0.998, 팀별 차이 최대 0.8 (리그 합계 418.7 vs 415.2) |

한계: FPL에는 지금 리그에 있는 선수만 남아 있다. 시즌 중 리그를 떠난 선수의 기록은 빠진다(이번 시즌 기준 영향 없음 — 위 득점 합계가 모두 일치).

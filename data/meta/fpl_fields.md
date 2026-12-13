# FPL 데이터 필드 설명 (직접 정리)

FPL(Fantasy Premier League) API는 공식 문서가 없다. 아래는 2026-12-10 받은 데이터를 보고 확인한 내용이다.

## bootstrap-static (`fpl_bootstrap-static_2026-12-10.json`)

- `teams`: 20개 팀. `id`가 선수·일정 데이터의 팀 코드 → 이름 매핑은 `team_name_map.csv`
- `events`: 라운드(Gameweek). 받은 시점 기준 14라운드까지 `finished = true`
- `element_types`: 포지션 코드 — 1 GKP(골키퍼), 2 DEF(수비수), 3 MID(미드필더), 4 FWD(공격수)
- `elements`: 선수 679명. 시즌 누적 기록

### 분석에 쓰는 선수 필드

| 필드 | 의미 |
|---|---|
| `team` | 현재 소속 팀 id |
| `element_type` | 포지션 코드 (위 참고) |
| `web_name` | 표시용 이름 |
| `birth_date` | 생년월일 → 나이 계산 |
| `team_join_date` | 현재 팀 입단일. 2026-06-01 이후 = 이번 여름 영입 (180명) |
| `status` | a 출전 가능(481) / i 부상(66) / d 출전 불투명(20) / s 징계(6) / u 출전 불가: 임대·이적 등(106) |
| `chance_of_playing_next_round` | 다음 라운드 출전 가능성(%) — 비어 있으면 문제 없음 |
| `news` | 부상·결장 사유 텍스트 |
| `minutes`, `starts` | 시즌 출전 시간, 선발 횟수 |
| `goals_scored`, `assists` | 골, 도움 |
| `expected_goals`, `expected_assists` | xG, xA (문자열로 저장됨 → 숫자 변환 필요) |
| `expected_goals_conceded` | 출전 중 팀 기대실점 |
| `clean_sheets`, `goals_conceded`, `saves` | 수비·골키퍼 지표 |
| `tackles`, `clearances_blocks_interceptions`, `recoveries`, `defensive_contribution` | 수비 기여 |

※ `status`의 각 글자 의미는 FPL 앱 표시를 기준으로 한 해석이며 공식 정의는 아니다.

## fixtures (`fpl_fixtures_2026-12-10.json`)

380경기 전체 일정. 140경기 `finished = true`, 240경기 남음.
`event`(라운드), `kickoff_time`(UTC), `team_h`/`team_a`(팀 id), `team_h_score`/`team_a_score`, `finished`, `team_h_difficulty`/`team_a_difficulty`(FPL이 매긴 난이도 1~5)

import json

from src.build_dashboard import render


def test_render(tmp_path):
    tpl = tmp_path / "t.html"
    tpl.write_text('<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>'
                   '<script>const DATA = /*__DATA__*/null;</script>', encoding="utf-8")
    data = tmp_path / "d.json"
    data.write_text(json.dumps({"default_team": "Arsenal", "note": "</script>"}), encoding="utf-8")
    out = tmp_path / "o.html"
    render(tpl, data, out)
    html = out.read_text(encoding="utf-8")
    assert "__DATA__" not in html
    assert '"default_team"' in html
    assert "chart.js" in html
    assert html.count("</script>") == 2  # 데이터 속 </script>가 태그를 닫지 않음


def test_template_has_boxing_day_section():
    from src.load import ROOT
    html = (ROOT / "dashboard_template.html").read_text(encoding="utf-8")
    for needle in ['id="boxingDay"', 'id="recruits"', "function badge(", "function renderBoxingDay(",
                   "function renderRecruits("]:
        assert needle in html, needle


def test_recruit_card_uses_table_rank_as_before():
    from src.load import ROOT
    html = (ROOT / "dashboard_template.html").read_text(encoding="utf-8")
    assert "const before = expRank[team];" in html


def test_template_has_no_wikidata_credit():
    from src.load import ROOT
    assert "Wikidata" not in (ROOT / "dashboard_template.html").read_text(encoding="utf-8")


def test_empty_recruit_message_depends_on_position():
    from src.load import ROOT
    html = (ROOT / "dashboard_template.html").read_text(encoding="utf-8")
    assert "공격 기여(90분당 xG+xA)가 낮아 순위가 오르지 않음" in html and "그 외 후보 없음 (출전 비중 80% 미만·450분 이상 조건)" in html


def _tpl():
    from src.load import ROOT
    return (ROOT / "dashboard_template.html").read_text(encoding="utf-8")


def test_template_pages_and_routing():
    html = _tpl()
    assert 'id="history"' not in html and 'href="#history"' not in html  # 참고 페이지는 사용자 요청으로 뺌
    for pid in ["overview", "boxing-day", "january"]:
        assert f'id="{pid}"' in html and f'href="#{pid}"' in html, pid
    assert 'id="players"' not in html  # 선수 평가는 1월 이적시장 제안 탭에 합침
    for needle in ["function route(", "hashchange", "function esc(", 'name="claude:search"']:
        assert needle in html, needle


def test_template_no_price_or_unchanged_text():
    html = _tpl()
    for bad in ["FPL 가격", "now_cost", "변화 없음", "리그 평균 이상"]:
        assert bad not in html, bad


def test_template_uses_allowed_cdns():
    html = _tpl()
    assert "cdn.jsdelivr.net/gh/" not in html
    assert "cdn.jsdelivr.net/npm/pretendard@" in html


def test_header_shows_only_gameweek():
    html = _tpl()
    assert "${m.gameweek}라운드 기준`" in html
    assert "남은 ${m.remaining}경기" not in html


def test_player_wording_is_epl():
    html = _tpl()
    assert "FPL 선수" not in html
    assert "EPL 선수 중" in html


def test_january_page_is_last_and_highlighted():
    html = _tpl()
    nav = html[html.index('<nav id="nav">'):html.index("</nav>")]
    assert nav.count("<a ") == 3 and 'class="cta"' in nav
    assert nav.index('href="#boxing-day"') < nav.index('href="#january"')
    assert 'const PAGES = ["overview", "boxing-day", "january"];' in html
    assert '"players": "january"' in html  # 예전 #players 링크는 합친 탭으로


def test_signings_list_scrolls():
    html = _tpl()
    assert 'id="signings" class="scrollbox"' in html and ".scrollbox" in html


def test_boxing_page_has_history_and_odds():
    html = _tpl()
    for needle in ['id="bdOdds"', 'id="bdHist"', "function renderBoxingOdds(", "boxing_history"]:
        assert needle in html, needle


def test_brand_links_to_first_page():
    html = _tpl()
    assert '<a class="brand" href="#overview">' in html


def test_overview_footer_names_model():
    html = _tpl()
    assert "사용 모델" in html and "몬테카를로" in html and "포아송" in html


def test_boxing_odds_descending_and_notes_footer():
    html = _tpl()
    assert "o.slice().reverse()" in html  # 12점 이상 → 5점 이하 순
    page = html[html.index('<section class="page" id="boxing-day">'):]
    page = page[:page.index("</section>")]
    assert 'id="bdNotes"' in page and 'class="cap"' not in page  # 설명은 하단 꼬리글로만


def test_standings_scroll_shows_ten_rows():
    html = _tpl()
    assert 'id="standWrap"' in html and "VISIBLE_ROWS = 10" in html


def test_boxing_opponent_is_clickable():
    html = _tpl()
    assert 'class="opp"' in html and "#bdRows .opp" in html


def test_recruit_position_tabs():
    html = _tpl()
    assert 'id="recTabs"' in html and "top.others" in html and "function renderRecruits(team, pos)" in html


def test_january_notes_in_footer():
    html = _tpl()
    page = html[html.index('<section class="page" id="january">'):]
    page = page[:page.index("</section>")]
    assert 'class="cap"' not in page  # 설명은 하단 꼬리글로만
    notes = page[page.index('id="janNotes"'):]
    for needle in ['id="recCap"', 'id="whatifLine"', "FPL 포인트", "만족도 점수", "골키퍼"]:
        assert needle in notes, needle


def test_january_uses_signing_wording_and_explains_need():
    html = _tpl()
    page = html[html.index('<section class="page" id="january">'):]
    page = page[:page.index("</section>")]
    assert "보강" not in page  # 3번 탭은 '영입'으로 통일
    assert "영입 필요도" in page
    for fn in ["function renderPositions(", "function renderRecruits("]:
        body = html[html.index(fn):]
        body = body[:body.index("\n}\n")]
        assert "보강" not in body, fn


def test_no_bogang_wording_anywhere():
    assert "보강" not in _tpl()


def test_fluid_layout():
    html = _tpl()
    assert 'id="stage"' not in html and "function fitStage(" not in html  # 고정 비율 축소 대신 창에 맞춰 늘고 줄어듦
    assert "calc(100vh - var(--hd))" in html and "@media (max-width: 1000px)" in html and "clamp(" in html

def test_standings_keep_scroll_on_team_change():
    html = _tpl()
    body = html[html.index("function renderStandings("):]
    body = body[:body.index("\n}\n")]
    assert "scrollTop" in body and "scrollIntoView" not in body


def test_boxing_history_shows_after_boxing_leader_and_comebacks():
    html = _tpl()
    assert "DATA.after_boxing" in html and "역전 우승" in html and "그대로 우승" in html
    assert "박싱데이 직후 1위" in html


def test_header_always_visible():
    html = _tpl()
    top = html[html.index("  .top {"):]
    top = top[:top.index("}")]
    assert "position: sticky" in top and "top: 0" in top and "z-index" in top


def test_insight_box_links_to_january():
    html = _tpl()
    assert '<a class="insight" id="insight" href="#january"' in html
    assert '<a class="cta-line"' not in html  # 박스 전체가 링크라 안쪽 링크는 글자만


def test_overview_drops_extra_captions():
    html = _tpl()
    assert "16~20R 5경기 →" not in html
    assert "· 골키퍼 제외`" not in html
    assert "행을 누르면 그 팀을 봅니다" not in html
    assert "k.delta ?" in html  # 설명이 없으면 줄 자체를 그리지 않음


def test_footers_use_standard_format():
    html = _tpl()
    # 세 페이지 꼬리글 모두 같은 양식: 라벨(왼쪽) + 내용(오른쪽) 줄, 첫 줄은 '출처', 마지막 줄은 '참고'
    assert ".notes .nrow" in html and ".notes .nlab" in html
    for fid in ["footer", "bdNotes", "janNotes"]:
        start = html.index(f'id="{fid}"')
        block = html[start:html.index("</footer>", start)]
        labels = [s.split("</span>")[0] for s in block.split('<span class="nlab">')[1:]]
        assert labels[0] == "출처" and labels[-1] == "참고", (fid, labels)
        assert 'class="src-line"' in block, fid
    assert "function renderSources(" in html
    assert "임대" in html[html.index('id="janNotes"'):]  # 여름 영입 제외 기준도 표기


def test_overview_shows_dash_instead_of_zero_percent():
    html = _tpl()
    assert "function pctOrDash(" in html
    body = html[html.index("function renderStandings("):]
    body = body[:body.index("\n}\n")]
    for key in ["p_title", "p_top4", "p_releg"]:
        assert f"pctOrDash(r.{key})" in body and f"pct(r.{key})" not in body
    kpi = html[html.index("function renderKpis("):]
    kpi = kpi[:kpi.index("\n}\n")]
    assert "pct(r." not in kpi


def test_january_page_scrolls_instead_of_cutting():
    html = _tpl()
    css = html[html.index("<style>"):html.index("</style>")]
    assert "#january { overflow-y: auto;" in css
    # 넓은 화면은 한 화면에 고정(여름 영입 표가 칸 안에서 스크롤), 작은 화면은 미디어쿼리로 한 줄 배치 + 페이지 스크롤
    assert "@media (max-width: 1000px), (max-height: 640px)" in css


def test_player_lists_show_availability_badge():
    html = _tpl()
    assert "function availBadge(" in html
    body = html[html.index("function renderPlayers("):]
    body = body[:body.index("\n}\n")]
    assert body.count("availBadge(") >= 3  # 핵심·아쉬운·여름 영입
    assert "보정 수비 기여" in html and "팀 수비 부담" in html


def test_boxing_odds_highlights_most_likely_bucket():
    html = _tpl()
    body = html[html.index("function renderBoxingOdds("):]
    body = body[:body.index("\n}\n")]
    assert "likely" in body and 'class="likely"' in body
    assert "tr.likely" in html


def test_january_footnotes_match_other_tabs():
    html = _tpl()
    css = html[html.index("<style>"):html.index("</style>")]
    assert "#janNotes {" not in css  # 1·2번 탭처럼 꼬리글을 다 보여 줌 (작은 스크롤 상자 없음)
    rows = {f: html[html.index(f'id="{f}"'):html.index("</footer>", html.index(f'id="{f}"'))].count('class="nrow"')
            for f in ["footer", "bdNotes", "janNotes"]}
    assert rows["janNotes"] == rows["footer"] == rows["bdNotes"] == 4


def test_signings_scrollbox_does_not_stretch_page():
    html = _tpl()
    css = html[html.index("<style>"):html.index("</style>")]
    # 높이 기준을 0으로 두고 남는 칸만큼 늘어나게 → 영입이 많아도 페이지가 길어지지 않고 칸 안에서 스크롤
    assert "#january #signings.scrollbox { flex: 1 1 0; height: 0; min-height: 90px; }" in css


def test_injury_badge_is_icon_only():
    html = _tpl()
    fn = html[html.index("function availBadge("):]
    fn = fn[:fn.index("\n}\n")]
    assert 'class="inj-ic"' in fn and "avail.news" not in fn and "dbt" not in fn
    assert ".inj-ic {" in html
    assert "불투명" not in html[html.index('id="janNotes"'):]  # 꼬리글에서도 불투명·출전 확률 설명 제거


def test_goalkeeper_hides_zero_goals_assists():
    html = _tpl()
    body = html[html.index("function renderPlayers("):]
    body = body[:body.index("\n}\n")]
    assert "function gaText(" in html and "gaText(p)" in body
    fn = html[html.index("function gaText("):]
    fn = fn[:fn.index("\n}\n")]
    assert '"GKP"' in fn and "p.goals + p.assists === 0" in fn


def test_recruit_table_has_no_transfer_likelihood():
    html = _tpl()
    body = html[html.index("function renderRecruits("):]
    body = body[:body.index("\n}\n")]
    assert "이적 가능성" not in html and "moveMeter" not in html and "출전 비중</th>" not in body


def test_footer_explains_fpl_points_briefly():
    html = _tpl()
    notes = html[html.index('id="janNotes"'):]
    assert 'FPL 포인트' in notes
    assert "출전·골·도움·무실점·보너스" in notes

def test_under_list_renders_defenders_and_keepers_and_short_footer():
    html = _tpl()
    body = html[html.index("function renderPlayers("):]
    body = body[:body.index("\n}\n")]
    assert "function underLine(" in html and "underLine(p)" in body
    fn = html[html.index("function underLine("):]
    fn = fn[:fn.index("\n}\n")]
    assert '"gk"' in fn and '"def"' in fn and "더 실점" in fn
    notes = html[html.index('id="janNotes"'):html.index("</footer>", html.index('id="janNotes"'))]
    assert "골키퍼 기대보다 2골 이상 더 실점" in notes and "수비수 만족도 40점 미만" in notes
    assert len(notes) < 2200  # 꼬리글을 짧게


def test_signings_always_scroll_inside_card():
    html = _tpl()
    body = html[html.index("function renderPlayers("):]
    body = body[:body.index("\n}\n")]
    assert '$("signings").className = "scrollbox"' in body
    css = html[html.index("<style>"):html.index("</style>")]
    assert "grid-template-rows: minmax(0, 1fr) auto; }" in css[css.index("  #january {"):]


def test_recruit_card_never_clipped():
    html = _tpl()
    css = html[html.index("<style>"):html.index("</style>")]
    # 추천 카드는 내용 높이만큼 다 보이고, 남는 공간이 부족하면 아래 차트가 줄어든다
    assert "#january .card.hl { overflow: visible; flex-shrink: 0; }" in css
    assert '<div class="grow" style="min-height:90px"><canvas id="posChart"' in html


def test_overview_has_validation_card():
    html = _tpl()
    page = html[html.index('<section class="page" id="overview">'):]
    page = page[:page.index("</section>")]
    assert 'id="valCard"' in page and "이 예측, 지난 시즌엔 얼마나 맞았나" in page
    assert "function renderValidation(" in html and "renderValidation()" in html
    fn = html[html.index("function renderValidation("):]
    fn = fn[:fn.index("\n}\n")]
    assert "DATA.validation" in fn and "top4_hit" in fn and "releg_hit" in fn


def test_mid_recruit_shows_blend_score_and_footer_explains():
    html = _tpl()
    assert 'MID: "후보 점수(공격 70·수비 30)"' in html
    body = html[html.index("function renderRecruits("):]
    body = body[:body.index("\n}\n")]
    assert '["MID", "DEF"].includes(r.pos) ? `${c.metric.toFixed(0)}점`' in body
    notes = html[html.index('id="janNotes"'):]
    assert "미드필드 후보 점수" in notes and "90분당 선발 0.5 미만" in notes


def test_recruit_table_same_shape_for_every_team():
    html = _tpl()
    body = html[html.index("function renderRecruits("):]
    body = body[:body.index("\n}\n")]
    # 예상 순위 칸은 항상 표시, 후보가 3명보다 적으면 같은 표 안에 안내 줄
    assert "showEffect" not in body
    assert "<th>예상 순위 (승점)</th></tr></thead>" in body
    assert 'class="norow"' in body and "순위가 오르지 않음" in body
    assert '<p class="cap">데려올 수 있는 선수' not in body


def test_def_recruit_uses_team_fit_score():
    html = _tpl()
    assert 'DEF: "팀 맞춤 수비 점수"' in html
    body = html[html.index("function renderRecruits("):]
    body = body[:body.index("\n}\n")]
    assert '["MID", "DEF"].includes(r.pos) ? `${c.metric.toFixed(0)}점`' in body
    notes = html[html.index('id="janNotes"'):]
    assert "팀 맞춤 수비 점수" in notes and "실점 억제" in notes


def test_recruit_card_shows_replacement_line():
    html = _tpl()
    assert '<p id="swapLine" class="swap"></p>' in html
    body = html[html.index("function renderRecruits("):]
    body = body[:body.index("\n}\n")]
    assert '$("swapLine").innerHTML' in body and "대체·보완" in body and "DATA.weakest_def" in body


def test_pos_chart_keeps_all_position_labels():
    html = _tpl()
    assert 'y: {grid: {display: false}, ticks: {autoSkip: false}}' in html


def test_boxing_footer_explains_likely_score():
    html = _tpl()
    notes = html[html.index('id="bdNotes"'):]
    assert "예상 스코어 = 가장 유력한 결과(승·무·패) 안에서 가장 흔한 스코어" in notes


def test_rank_histogram_emphasized_over_validation():
    html = _tpl()
    # 히스토그램 카드는 강조 테두리, 검증 카드는 작게
    assert '<div class="card hl" id="rankCard">' in html
    assert '<div class="card slim" id="valCard">' in html
    assert ".card.slim" in html

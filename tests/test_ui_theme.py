"""ui/theme.py 테스트 (화면 다듬기, 주초현).

Streamlit 없이 머리 영역 HTML과 예보 표가 규칙(AGENTS.md)대로 만들어지는지 확인한다.
"""
import re
from pathlib import Path

import pandas as pd

from ui import theme
from ui.map import LEVEL_COLORS

# 이모지 범위(기호·그림 문자). 화면에 이모지를 쓰지 않는다
_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")


def _view() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "area_name": ["가 상권", "나 상권", "다 상권"],
            "level": ["주의", "관심", "평이"],
            "rank_in_industry": [1, 2, 3],
            "n_in_industry": [3, 3, 3],
            "base_year": [2025, 2025, 2025],
            "close_rate": [0.123, None, 0.05],
            "close_rate_3y": [0.1, 0.08, 0.04],
            "stores_avg": [12.4, 30.0, 7.6],
            "score": [0.91, 0.55, 0.12],
        }
    )


def _text(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html)


def test_masthead_shows_basis_and_target_year():
    text = _text(theme.masthead_html("서울판 (상권 단위)", 2025))
    assert theme.APP_NAME in text
    assert "2025년 말" in text and "2026년" in text
    assert "서울판 (상권 단위)" in text


def test_key_numbers_come_only_from_files():
    """핵심 숫자는 scores.csv와 meta.json 값만 쓰고, 없는 값은 빼며 지어내지 않는다."""
    scores = pd.DataFrame({"area_code": ["A", "B", "A"], "industry_name": ["한식", "한식", "커피"]})
    meta = {
        "gate_gain_per_year": {"2022": 0.05, "2023": 0.01, "2024": 0.03},
        "caution_hit_rate": {"2023": {"hit_rate": 0.39, "base_rate": 0.25},
                             "2024": {"hit_rate": 0.40, "base_rate": 0.253}},
    }
    nums = {label: (_text(value), sub) for label, value, sub in theme.key_numbers(scores, meta, 2025)}
    assert nums["예보한 지역"] == ("2곳", "외식업 2개 업종")
    assert nums["과거 맞히기"][0] == "2/3년"  # 0.02 이상인 해만 센다
    assert nums["'주의' 적중률"] == ("40%", "2024년 말 예보 · 아무 곳이나 골랐다면 25%")
    assert nums["예보 대상"] == ("2026년", "2025년 말 자료 기준")
    # 값이 없으면 그 항목은 빠진다
    labels = [label for label, _, _ in theme.key_numbers(pd.DataFrame(), {}, 2025)]
    assert labels == ["예보 대상"]


def test_app_name_is_one_constant():
    # 이름을 바꿀 때 ui/theme.py의 APP_NAME 한 줄만 고치면 된다
    assert theme.APP_NAME in theme.masthead_html("서울판", 2025)
    assert theme.APP_NAME in theme.sidebar_head_html()
    app = (Path(__file__).resolve().parents[1] / "app.py").read_text(encoding="utf-8")
    assert "page_title=theme.PAGE_TITLE" in app
    assert theme.PAGE_TITLE == "상권예보 - 과거 통계 기반 상권예보"
    assert theme.PAGE_TITLE.startswith(theme.APP_NAME)
    assert '"상권예보"' not in app


def test_favicon_is_drawn_not_default():
    img = theme.favicon()
    assert img.size == (64, 64)


def test_section_title_highlights_only_the_label():
    html = theme.section_html(2, "지도: 어디에 몰려 있을까요?")
    assert '<span class="sy-hl">지도</span>: 어디에 몰려 있을까요?' in html
    assert "sy-hl" not in theme.section_html(1, "제목만")


def test_masthead_without_year_does_not_invent_one():
    """기준 연도를 모르면 임의 숫자 대신 '확인 중'으로 둔다."""
    html = theme.masthead_html("가상 데이터", None)
    assert "확인 중" in html
    assert not re.search(r"\d{4}년", html)


def test_level_legend_uses_only_three_level_colors_in_order():
    html = theme.level_legend_html()
    positions = [html.index(lv) for lv in ["평이", "관심", "주의"]]
    assert positions == sorted(positions)
    for color in LEVEL_COLORS.values():
        assert color in html


def test_no_emoji_or_gradient_in_page_parts():
    parts = [
        theme.PAGE_CSS,
        theme.masthead_html("서울판", 2025),
        theme.level_legend_html(),
        theme.nav_html([("성적표", "scorecard")]),
        theme.section_html(1, "성적표", "설명", anchor="scorecard"),
        theme.source_text("seoul", 2025),
        theme.caution_hit_html(2024, 0.49, 0.25),
    ]
    for part in parts:
        assert not _EMOJI.search(part)
        # 그라데이션은 강조 글자(.sy-hl)와 사이드바 머리 띠 두 곳에만 쓴다
        assert part.count("gradient") == (2 if part is theme.PAGE_CSS else 0)
    assert "background-clip: text" in theme.PAGE_CSS


def test_source_line_has_source_and_basis():
    text = theme.source_text("seoul", 2025, extra="참고 정보")
    assert text == "자료: 서울시 상권분석서비스, 2025년 말 기준 · 참고 정보"


def test_caution_hit_line_shows_hit_rate_and_random_rate():
    html = theme.caution_hit_html(2024, 0.49, 0.25)
    assert "49%" in html and "25%" in html and "주의" in html


def test_forecast_table_hides_score_and_keeps_missing_as_missing():
    styler = theme.forecast_table(_view())
    table = styler.data
    assert "score" not in table.columns
    assert list(table.columns) == ["지역", "예보 단계", "업종 내 순위", "2025년 폐업률", "3년 평균 폐업률", "평균 점포 수"]
    # 값이 없는 폐업률은 0이 아니라 결측으로 남고, 화면에는 '데이터 없음'으로 나온다
    assert pd.isna(table.loc[1, "2025년 폐업률"])
    html = styler.to_html()
    assert "데이터 없음" in html
    assert "12.3%" in html
    assert "1 / 3곳" in html


def test_forecast_table_colors_level_cells():
    html = theme.forecast_table(_view()).to_html()
    for color in LEVEL_COLORS.values():
        assert color.lower() in html.lower()


def test_built_at_text_is_readable_and_never_invents_a_date():
    assert theme.built_at_text("2026-12-18T12:28:56+00:00") == "2026년 12월 18일"
    assert theme.built_at_text(None) == "기록 없음"
    assert theme.built_at_text("알 수 없음") == "알 수 없음"


def test_built_at_text_uses_korean_time():
    # UTC 오후 4시는 한국 시간으로 다음 날 새벽 1시다. 시간대가 없으면 적힌 날짜 그대로 쓴다
    assert theme.built_at_text("2026-12-18T16:00:00+00:00") == "2026년 12월 19일"
    assert theme.built_at_text("2026-12-18T23:30:00") == "2026년 12월 18일"


def test_accent_is_one_blue_apart_from_level_colors():
    # 포인트 파랑은 단계 색과 겹치지 않고, 단계 표시(범례, 표 칸)에는 쓰지 않는다
    assert theme.ACCENT not in LEVEL_COLORS.values()
    assert theme.ACCENT in theme.PAGE_CSS
    assert theme.ACCENT not in theme.level_legend_html()


def test_icon_font_is_not_overridden():
    # 사이드바 접기 버튼 아이콘이 글자("keyboard_double...")로 보이지 않게 아이콘 서체를 되돌린다
    assert "Material Symbols Rounded" in theme.PAGE_CSS


def test_streamlit_theme_matches_accent():
    from pathlib import Path
    import tomllib
    cfg = tomllib.loads((Path(__file__).resolve().parents[1] / ".streamlit" / "config.toml").read_text())
    assert cfg["theme"]["base"] == "light"
    assert cfg["theme"]["primaryColor"] == theme.ACCENT
    assert cfg["theme"]["secondaryBackgroundColor"] == theme.ACCENT_SOFT
    # 오른쪽 위 Deploy 버튼은 숨긴다
    assert cfg["client"]["toolbarMode"] == "minimal"
    assert "stAppDeployButton" in theme.PAGE_CSS


def test_gate_sentence_is_plain_and_true_to_meta():
    meta = {"gate_gain_per_year": {"2022": 0.0554, "2023": 0.0284, "2024": 0.0631}}
    text = theme.gate_sentence(meta)
    assert "2022~2024년 말 예보" in text and "3번 모두" in text
    assert "AUC" not in text and "0.02" not in text
    meta["gate_gain_per_year"]["2023"] = 0.01
    assert "3번 중 2번" in theme.gate_sentence(meta)
    assert theme.gate_sentence({}) == ""


def test_sidebar_parts():
    head = theme.sidebar_head_html(2025)
    assert theme.APP_NAME in head and "2026년 예보" in head and "<svg" in head
    assert "년 예보" not in theme.sidebar_head_html(None)  # 연도를 모르면 배지를 빼고 지어내지 않는다
    nav = theme.sidebar_nav_html([("지도", "map", "설명"), ("출처·한계", "about")])
    assert 'href="#map"' in nav and 'href="#about"' in nav and "설명" not in nav
    levels = theme.sidebar_levels_html()
    positions = [levels.index(lv) for lv in ["평이", "관심", "주의"]]
    assert positions == sorted(positions)
    for lv, color in LEVEL_COLORS.items():
        assert color in levels and theme.LEVEL_DESCRIPTIONS[lv] in levels


def test_dark_mode_parts():
    """다크 모드: 바탕·글자·입력 칸·표 규칙이 있고, 그래프와 지도는 어두운 바탕용으로 바뀐다."""
    import plotly.graph_objects as go
    from ui.map import MAP_STYLE, MAP_STYLE_DARK, render_area_map
    for needle in (theme.DARK_BG, theme.DARK_TEXT, '[data-baseweb="select"]', '[data-testid="stTable"]',
                   '[data-testid="stCaptionContainer"]'):
        assert needle in theme.DARK_CSS
    assert not _EMOJI.search(theme.DARK_CSS)
    # 밝게 남는 입력 칸 안 글자는 진하게(흰 상자에 흰 글자가 되지 않게)
    assert f"-webkit-text-fill-color: {theme.LIGHT_FIELD_TEXT} !important" in theme.DARK_CSS

    bar = go.Figure(go.Bar(x=["2024"], y=[0.5], marker_color=theme.ACCENT))
    assert theme.chart_fig(bar, dark=False).layout.paper_bgcolor is None  # 밝은 모드는 그대로
    dark_bar = theme.chart_fig(go.Figure(go.Bar(x=["2024"], y=[0.5], marker_color=theme.ACCENT)), dark=True)
    assert dark_bar.layout.font.color == theme.DARK_TEXT
    assert dark_bar.data[0].marker.color == theme.ACCENT  # 모델 파랑은 그대로
    assert theme.chart_theme(True) is None and theme.chart_theme(False) == "streamlit"

    row = {"area_code": "1", "area_name": "가", "lat": 37.5, "lon": 127.0, "level": "주의", "close_rate": 0.1,
           "stores_avg": 10, "rank_in_industry": 1, "n_in_industry": 3}
    fig, _ = render_area_map(pd.DataFrame([row]))
    assert fig.layout.map.style["id"] == MAP_STYLE["id"]
    assert theme.chart_fig(fig, dark=True).layout.map.style["id"] == MAP_STYLE_DARK["id"]
    assert MAP_STYLE_DARK["sources"] == MAP_STYLE["sources"]  # 같은 한글 지명 지도, 출처 표기 그대로


def test_app_runs_in_dark_mode():
    """실제 결과(published/)로 다크 모드를 켜도 오류 없이 뜨고, 표는 HTML 표(st.table)로 바뀐다."""
    from streamlit.testing.v1 import AppTest
    from core import config
    app = str(Path(__file__).resolve().parents[1] / "app.py")
    at = AppTest.from_file(app, default_timeout=120)
    at.run()
    assert not at.exception
    assert len(at.table) == 0  # 밝은 모드는 지금처럼 st.dataframe
    at.sidebar.toggle(key="dark_mode").set_value(True).run()
    assert not at.exception
    assert len(at.table) >= 1
    assert any(theme.DARK_BG in m.value for m in at.markdown)

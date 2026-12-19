"""ui/theme.py 테스트 (화면 다듬기, 주초현).

Streamlit 없이 머리 영역 HTML과 예보 표가 규칙(AGENTS.md)대로 만들어지는지 확인한다.
"""
import re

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


def test_masthead_shows_basis_and_target_year():
    html = theme.masthead_html("서울판 (상권 단위)", 2025)
    assert "상권예보" in html
    assert "2025년 말" in html and "2026년" in html
    assert "서울판 (상권 단위)" in html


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
        assert "gradient" not in part
        assert "box-shadow" not in part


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

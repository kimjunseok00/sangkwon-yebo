"""ui/compare.py 테스트 (후보지 비교 #9, 주초현).

Streamlit 없이 비교 칸, 폐업률 추이, 설명 문장이 규칙(AGENTS.md)대로 만들어지는지 확인하고,
마지막 테스트에서 가상 데이터로 화면 전체를 한 번 돌려 비교 섹션이 끝까지 그려지는지 본다.
"""
import math
import re
from pathlib import Path

import pandas as pd

from ui import compare
from ui.map import LEVEL_COLORS

_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")
_BANNED = ["망한다", "반드시", "성공 보장", "AI", "경보", "고위험"]


def _scores() -> pd.DataFrame:
    """커피-음료 4곳 + 다른 업종 1곳. 연남동은 3년 평균이 비어 있다."""
    return pd.DataFrame(
        {
            "area_code": ["A1", "A2", "A3", "A4", "A1"],
            "area_name": ["망원동", "연남동", "합정역", "합정역", "망원동"],
            "area_type": ["골목상권", "골목상권", "발달상권", "골목상권", "골목상권"],
            "industry_code": ["CS100010"] * 4 + ["CS100007"],
            "industry_name": ["커피-음료"] * 4 + ["치킨전문점"],
            "base_year": [2025] * 5,
            "predict_year": [2026] * 5,
            "score": [0.912, 0.345, 0.5, 0.1, 0.7],
            "percentile": [1.0, 0.5, 0.75, 0.25, 1.0],
            "rank_in_industry": [1, 3, 2, 4, 1],
            "n_in_industry": [4, 4, 4, 4, 1],
            "level": ["주의", "평이", "관심", "평이", "주의"],
            "close_rate": [0.15, 0.05, 0.08, 0.06, 0.2],
            "close_rate_3y": [0.10, None, 0.08, 0.06, 0.1],
            "stores_avg": [24.0, 31.0, 12.0, 8.0, 10.0],
        }
    )


def _history() -> pd.DataFrame:
    """2023년 말 예보(망원동만)와 2024년 말 예보(망원동, 연남동)."""
    return pd.DataFrame(
        {
            "base_year": [2023, 2024, 2024],
            "target_year": [2024, 2025, 2025],
            "area_code": ["A1", "A1", "A2"],
            "industry_code": ["CS100010"] * 3,
            "close_rate": [0.09, 0.12, 0.04],
            "next_close_rate": [0.12, 0.15, 0.05],
        }
    )


def _coffee() -> pd.DataFrame:
    s = _scores()
    return s[s["industry_name"] == "커피-음료"]


def test_missing_rate_is_shown_as_no_data_not_zero():
    assert compare.pct(None) == "데이터 없음"
    assert compare.pct(float("nan")) == "데이터 없음"
    assert compare.pct(0.0) == "0.0%"
    assert compare.pct(0.123) == "12.3%"


def test_default_industry_prefers_coffee_for_demo():
    assert compare.default_industry(["치킨전문점", "커피-음료", "한식음식점"]) == "커피-음료"
    assert compare.default_industry(["치킨전문점", "한식음식점"]) == "치킨전문점"
    assert compare.default_industry([]) is None


def test_default_picks_use_mangwon_and_yeonnam_when_present():
    assert compare.default_picks(_coffee()) == ["A1", "A2"]


def test_default_picks_fall_back_to_top_and_bottom_rank():
    """시연 상권 이름이 없으면(가상 데이터) 위험 순위 맨 위와 맨 아래를 고른다."""
    view = _coffee().assign(area_name=["가상상권0", "가상상권1", "가상상권2", "가상상권3"])
    assert compare.default_picks(view) == ["A1", "A4"]


def test_area_labels_tell_same_names_apart():
    labels = compare.area_labels(_coffee())
    assert labels["A1"] == "망원동"
    assert labels["A3"] == "합정역 (발달상권)" and labels["A4"] == "합정역 (골목상권)"


def test_trend_reads_published_values_and_keeps_gaps_as_missing():
    picked = _coffee().iloc[:2]
    trend = compare.close_rate_trend(picked, _history())
    assert list(trend["year"].unique()) == [2023, 2024, 2025]
    mangwon = trend[trend["area_code"] == "A1"].set_index("year")["close_rate"]
    # 2023·2024년은 history의 close_rate, 2025년은 scores의 close_rate
    assert mangwon.to_dict() == {2023: 0.09, 2024: 0.12, 2025: 0.15}
    yeonnam = trend[trend["area_code"] == "A2"].set_index("year")["close_rate"]
    # 2023년 값은 어디에도 없으므로 0이 아니라 결측으로 남는다
    assert math.isnan(yeonnam[2023])
    assert yeonnam[2024] == 0.04 and yeonnam[2025] == 0.05


def test_trend_uses_next_close_rate_when_base_year_row_is_missing():
    hist = _history()
    hist = hist[hist["base_year"] == 2023]  # 2024년 말 예보 행이 없는 경우
    trend = compare.close_rate_trend(_coffee().iloc[:1], hist)
    assert trend.set_index("year")["close_rate"][2024] == 0.12  # 2023년 행의 next_close_rate


def test_trend_without_history_still_has_this_year():
    trend = compare.close_rate_trend(_coffee().iloc[:2], None)
    assert trend.set_index(["area_code", "year"])["close_rate"][("A1", 2025)] == 0.15
    assert trend["close_rate"].isna().sum() == 4


def test_store_change_without_history_column_says_no_data():
    now, then, year = compare.store_change("A1", _coffee(), _history())
    assert (now, then, year) == (24.0, None, None)
    assert compare.store_text(now, then, year) == "평균 24곳 (지난 해 점포 수 데이터 없음)"


def test_store_change_reads_history_column_when_published():
    hist = _history().assign(stores_avg=[30.0, 26.0, 29.0])
    now, then, year = compare.store_change("A1", _coffee(), hist)
    assert (now, then, year) == (24.0, 30.0, 2023)
    assert compare.store_text(now, then, year) == "평균 24곳 (2023년 30곳에서 6곳 줄어듦)"


def test_explain_text_uses_rank_and_level_without_score():
    row = _coffee().iloc[0]
    text = compare.explain_text(row)
    assert "4곳 중 위험 순위 1번째" in text and "'주의'" in text
    assert "2025년 폐업률은 15.0%로, 최근 3년 평균(10.0%)보다 높은 편입니다." in text
    assert "0.912" not in text and "91" not in text
    for word in _BANNED:
        assert word not in text


def test_explain_text_says_similar_when_close_to_average():
    row = _coffee().iloc[2]  # 8.0%와 8.0%
    assert "최근 3년 평균(8.0%)과 비슷한 편입니다." in compare.explain_text(row)


def test_explain_text_with_missing_average_says_no_data():
    text = compare.explain_text(_coffee().iloc[1])
    assert "데이터 없음" in text
    assert "0.0%" not in text


def test_summary_names_the_area_ranked_highest():
    picked = _coffee().iloc[:2]
    text = compare.summary_text(picked, compare.area_labels(_coffee()))
    assert text == "고른 2곳 중 같은 업종 안 위험 순위가 가장 위쪽인 곳은 망원동입니다."


def test_card_has_level_color_and_no_score_emoji_or_gradient():
    coffee = _coffee()
    trend = compare.close_rate_trend(coffee.iloc[:2], _history())
    html = compare.card_html(coffee.iloc[1], "연남동", trend, "평균 31곳")
    assert LEVEL_COLORS["평이"] in html
    assert "2023년 데이터 없음" in html and "2025년 5.0%" in html
    assert "0.345" not in html
    for part in (html, compare.COMPARE_CSS):
        assert not _EMOJI.search(part)
        assert "gradient" not in part and "box-shadow" not in part and "border-radius" not in part


def test_trend_figure_has_one_line_per_area_and_no_extra_colors():
    coffee = _coffee()
    trend = compare.close_rate_trend(coffee.iloc[:3], _history())
    fig = compare.trend_figure(trend, compare.area_labels(coffee), "커피-음료")
    assert [t.name for t in fig.data] == ["망원동", "연남동", "합정역 (발달상권)"]
    # 단계 색과 겹치지 않게 회색 하나만 쓰고, 선 모양으로 구분한다
    assert {t.line.color for t in fig.data} == {compare.LINE_GRAY}
    assert len({t.line.dash for t in fig.data}) == 3
    # 값이 없는 해를 0으로 그리지 않는다
    yeonnam = fig.data[1]
    assert math.isnan(list(yeonnam.y)[0])


def test_app_compare_section_runs_to_the_end_on_synthetic_data(tmp_path, monkeypatch):
    """가상 결과로 화면 전체를 돌려 비교 섹션이 기본 선택(2곳)으로 끝까지 그려지는지 본다."""
    from streamlit.testing.v1 import AppTest

    from core import config
    from experiments.publish import publish
    from experiments.synthetic import make_panel
    from features.build import build_dataset

    publish(build_dataset(make_panel(n_areas=12)), tmp_path, "synthetic", "synthetic")
    monkeypatch.setattr(config, "PUBLISHED_DIR", tmp_path)
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=120).run()
    assert not at.exception
    assert at.selectbox(key="compare_industry_synthetic").value == "커피-음료"
    picks = at.multiselect(key="compare_areas_synthetic_커피-음료")
    assert len(picks.value) == 2
    page = " ".join(m.value for m in at.markdown)
    assert "후보지 비교" in page and "위험 순위가 가장 위쪽인 곳은" in page
    assert page.count('class="sy-cmp-name"') == 2
    assert any("자료: " in c.value for c in at.caption)

    # 3곳까지 고를 수 있고, 1곳만 남기면 안내 문구가 나온다
    more = [c for c in picks.options if c not in picks.value][0]
    at = picks.select(more).run()
    assert not at.exception
    assert sum(m.value.count('class="sy-cmp-name"') for m in at.markdown) == 3
    picks = at.multiselect(key="compare_areas_synthetic_커피-음료")
    for c in list(picks.value)[1:]:
        picks = picks.unselect(c)
    at = picks.run()
    assert any("2곳 이상" in i.value for i in at.info)

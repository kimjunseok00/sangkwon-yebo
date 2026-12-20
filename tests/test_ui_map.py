"""ui/map.py 테스트 (이슈 #6, 주초현).

실제 Streamlit 실행 없이 Figure가 올바르게 만들어지는지 확인한다.
"""

import pandas as pd
import plotly.graph_objects as go

from ui.map import LEVEL_COLORS, LEVEL_ORDER, MAP_STYLE, level_color, marker_size, render_area_map


def _make_df(rows: list[dict]) -> pd.DataFrame:
    """테스트용 최소 DataFrame을 만든다."""
    return pd.DataFrame(rows)


_BASE_ROW = {
    "area_code": "1",
    "area_name": "테스트상권",
    "lat": 37.5665,
    "lon": 126.9780,
    "level": "관심",
    "close_rate": 0.12,
    "stores_avg": 30,
    "rank_in_industry": 5,
    "n_in_industry": 20,
}


def test_render_returns_figure_and_int():
    """올바른 입력이면 Figure와 정수를 돌려준다."""
    df = _make_df([_BASE_ROW])
    result = render_area_map(df)
    fig, n_dropped = result
    assert isinstance(fig, go.Figure)
    assert isinstance(n_dropped, int)


def test_missing_coordinates_are_dropped_not_zeroed():
    """좌표가 없는 행은 0으로 채우지 않고 지도 점에서 제외한다."""
    rows = [
        {**_BASE_ROW, "area_code": "1", "lat": 37.5, "lon": 127.0},
        {**_BASE_ROW, "area_code": "2", "lat": None, "lon": 127.0},
        {**_BASE_ROW, "area_code": "3", "lat": 37.5, "lon": None},
    ]
    df = _make_df(rows)
    fig, n_dropped = render_area_map(df)
    assert n_dropped == 2
    # 지도에 찍힌 점은 1개여야 한다(흰 테두리용 밑 점은 이름이 없어 빼고 센다)
    total_points = sum(len(t.lat) for t in fig.data if t.name and t.lat is not None)
    assert total_points == 1


def test_level_color_mapping():
    """예보 단계별 색이 AGENTS.md 규칙과 일치한다."""
    assert level_color("평이") == "#2F9E44"  # 초록
    assert level_color("관심") == "#F2B705"  # 노랑
    assert level_color("주의") == "#E03131"  # 빨강
    # 알 수 없는 단계는 회색으로 처리한다
    assert level_color("미지정") == "#9AA0A6"


def test_all_levels_in_order():
    """LEVEL_ORDER가 평이→관심→주의 순서이고 LEVEL_COLORS에 모두 있다."""
    assert LEVEL_ORDER == ["평이", "관심", "주의"]
    for lv in LEVEL_ORDER:
        assert lv in LEVEL_COLORS


def test_score_not_in_hover():
    """점수 숫자(score, percentile)가 hover 텍스트에 포함되지 않는다."""
    row = {**_BASE_ROW, "score": 0.99, "percentile": 0.98}
    df = _make_df([row])
    fig, _ = render_area_map(df)
    hover_texts = []
    for trace in fig.data:
        if hasattr(trace, "customdata") and trace.customdata is not None:
            for item in trace.customdata:
                hover_texts.append(str(item))
    combined = " ".join(hover_texts)
    assert "0.99" not in combined
    assert "0.98" not in combined


def test_industry_name_appears_in_title():
    """industry_name을 넘기면 지도 제목에 포함된다."""
    df = _make_df([_BASE_ROW])
    fig, _ = render_area_map(df, industry_name="한식")
    assert "한식" in fig.layout.title.text


def test_basemap_is_keyless_gray_osm_with_attribution():
    """배경 지도는 한글 지명이 나오는 OpenStreetMap 타일을 흑백으로 깐 것이고, 출처 표기를 지우지 않는다."""
    source = MAP_STYLE["sources"]["osm"]
    assert source["type"] == "raster"
    assert source["tiles"] == ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"]
    assert "OpenStreetMap contributors" in source["attribution"]
    assert "key" not in source["tiles"][0].lower()  # API 키가 필요 없는 주소
    layer = MAP_STYLE["layers"][0]
    assert layer["source"] == "osm"
    assert layer["paint"]["raster-saturation"] == -1  # 노란·주황 도로가 단계 색과 헷갈리지 않게 흑백
    fig, _ = render_area_map(_make_df([_BASE_ROW]))
    assert fig.layout.map.style["id"] == MAP_STYLE["id"]


def test_marker_size_shrinks_when_many_points():
    """전국판처럼 점이 수천 개면 작게, 서울판(1,300곳 안팎)은 그대로."""
    assert marker_size(1300) == 11
    assert marker_size(2500) < marker_size(1300)
    assert marker_size(4200) <= 5


def test_white_outline_sits_under_dots_and_caution_on_top():
    rows = [dict(_BASE_ROW, area_code=str(i), level=lv) for i, lv in enumerate(["주의", "평이", "관심"])]
    fig, _ = render_area_map(_make_df(rows))
    assert fig.data[0].marker.color == "#FFFFFF" and fig.data[0].hoverinfo == "skip"
    assert [t.name for t in fig.data[1:]] == ["평이", "관심", "주의"]  # 주의를 마지막(맨 위)에 그린다

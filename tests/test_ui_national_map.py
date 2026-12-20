"""ui/national_map.py 테스트 (이슈 #6 전국판, 주초현).

전국 좌표 파일이 없으므로 테스트 안에서 만든 작은 가상 표로만 확인한다.
"""

from types import SimpleNamespace

import pytest

import pandas as pd
import plotly.graph_objects as go

from ui.map import LEVEL_COLORS, render_area_map
from ui.national_map import (
    DEFAULT_ZOOM,
    HAS_FORECAST_COLOR,
    HAS_FORECAST_LABEL,
    NO_FORECAST_COLOR,
    NO_FORECAST_LABEL,
    REGIONS,
    Region,
    render_national_overview,
    selectable_regions,
)

_AREAS = pd.DataFrame(
    {"area_code": ["1"], "area_name": ["테스트상권"], "lat": [37.5], "lon": [127.0], "n_points": [1]}
)


def _ds(areas):
    """selectable_regions가 보는 것(areas)만 가진 가짜 데이터셋."""
    return SimpleNamespace(areas=areas)


def _trace(fig: go.Figure, name: str):
    return next(t for t in fig.data if t.name == name)


def _dots(fig: go.Figure) -> list:
    """이름 있는 점 묶음만(흰 테두리용 밑 점은 이름이 없다)."""
    return [t for t in fig.data if t.name]


def test_regions_are_17_unique_and_inside_korea():
    """17개 시도가 한 번씩 있고, 밑그림 위치가 한반도 범위 안에 있다."""
    assert len(REGIONS) == 17
    assert len({r.name for r in REGIONS}) == 17
    for r in REGIONS:
        assert 33 <= r.lat <= 39 and 124 <= r.lon <= 132, r.name


def test_seoul_uses_seoul_and_others_use_national():
    """서울은 서울판, 나머지 16개 시도는 전국판으로 예보한다(12/20 팀장 결정)."""
    by_name = {r.name: r for r in REGIONS}
    assert by_name["서울특별시"].dataset == "seoul"
    others = [r for r in REGIONS if r.name != "서울특별시"]
    assert len(others) == 16 and all(r.dataset == "national" for r in others)
    assert all(r.source for r in REGIONS)


def test_regions_selectable_only_for_loaded_datasets():
    """결과 파일(좌표 포함)이 있는 데이터셋의 지역만 고를 수 있다. 전국판이 없으면 서울만 남는다."""
    assert [r.name for r in selectable_regions({"seoul": _ds(_AREAS)})] == ["서울특별시"]
    ready = selectable_regions({"seoul": _ds(_AREAS), "national": _ds(_AREAS)})
    assert len(ready) == 17 and ready[0].name == "서울특별시"


def test_nothing_selectable_without_coordinates():
    """좌표 파일이 없거나 서울 데이터셋이 없으면 고를 지역이 없다(빈 지도를 띄우지 않는다)."""
    assert selectable_regions({"seoul": _ds(None)}) == []
    assert selectable_regions({"synthetic": _ds(_AREAS)}) == []
    assert selectable_regions({}) == []


def test_region_added_later_becomes_selectable():
    """나중에 지역의 dataset만 적으면 그 지역도 고를 수 있다."""
    regions = (
        Region("서울특별시", 37.5665, 126.9780, 10, dataset="seoul"),
        Region("부산광역시", 35.1796, 129.0756, 10, dataset="busan"),
        Region("제주특별자치도", 33.4890, 126.4983, 9.5),
    )
    ready = selectable_regions({"seoul": _ds(_AREAS), "busan": _ds(_AREAS)}, regions)
    assert [r.name for r in ready] == ["서울특별시", "부산광역시"]


def test_overview_splits_regions_by_forecast():
    """전국 지도에서 서울은 '예보 있음', 나머지 16곳은 '예보 없음'으로 찍힌다."""
    ready = selectable_regions({"seoul": _ds(_AREAS)})
    fig = render_national_overview(ready)
    has = _trace(fig, HAS_FORECAST_LABEL)
    none = _trace(fig, NO_FORECAST_LABEL)
    assert len(has.lat) == 1
    assert len(none.lat) == 16
    assert all("서울특별시" in c for c in has.customdata)
    assert not any("서울특별시" in c for c in none.customdata)


def test_overview_without_ready_regions_marks_all_as_no_forecast():
    """고를 지역이 없으면 '예보 있음' 점이 없고 17곳 모두 '예보 없음'이다."""
    fig = render_national_overview([])
    assert [t.name for t in _dots(fig)] == [NO_FORECAST_LABEL]
    assert len(_dots(fig)[0].lat) == 17


def test_overview_colors_do_not_look_like_forecast_levels():
    """전국 지도의 두 색은 예보 단계 색(평이·관심·주의)과 다르다. 위치 표시를 예보로 오해하지 않게."""
    level_colors = {c.upper() for c in LEVEL_COLORS.values()}
    assert HAS_FORECAST_COLOR.upper() not in level_colors
    assert NO_FORECAST_COLOR.upper() not in level_colors
    fig = render_national_overview(selectable_regions({"seoul": _ds(_AREAS)}))
    assert _trace(fig, HAS_FORECAST_LABEL).marker.color == HAS_FORECAST_COLOR
    assert _trace(fig, NO_FORECAST_LABEL).marker.color == NO_FORECAST_COLOR


def test_overview_shows_no_numbers():
    """전국 지도의 hover에는 지역 이름과 예보 유무만 있고 숫자(점수·순위)는 없다."""
    fig = render_national_overview(selectable_regions({"seoul": _ds(_AREAS)}))
    texts = " ".join(str(c) for t in _dots(fig) for c in t.customdata)
    assert not any(ch.isdigit() for ch in texts)


def test_area_map_accepts_region_view():
    """상권 지도에 지역 이름·중심·확대 수준을 넘기면 제목과 화면 위치에 반영된다."""
    row = {
        "area_code": "1", "area_name": "테스트상권", "lat": 35.18, "lon": 129.07, "level": "주의",
        "close_rate": 0.2, "stores_avg": 12, "rank_in_industry": 1, "n_in_industry": 10,
    }
    fig, n_dropped = render_area_map(
        pd.DataFrame([row]), industry_name="한식", region_name="부산광역시", center=(35.1796, 129.0756), zoom=10
    )
    assert n_dropped == 0
    assert fig.layout.title.text.startswith("부산광역시 상권 예보 지도")
    assert fig.layout.map.center.lat == 35.1796
    assert fig.layout.map.zoom == 10


def test_area_map_default_is_still_seoul():
    """지역 인자를 넘기지 않으면 지금까지와 같은 서울 지도다(기존 호출이 그대로 동작)."""
    row = {
        "area_code": "1", "area_name": "테스트상권", "lat": 37.5, "lon": 127.0, "level": "평이",
        "close_rate": 0.1, "stores_avg": 5, "rank_in_industry": 3, "n_in_industry": 10,
    }
    fig, _ = render_area_map(pd.DataFrame([row]))
    assert fig.layout.title.text == "서울 상권 예보 지도"
    assert fig.layout.map.center.lat == 37.5665


def test_overview_opens_zoomed_on_seoul_but_keeps_all_regions():
    # 처음 화면은 서울 수도권 확대. 그래도 전국 지도라 17개 시도 점은 모두 남아 있다
    fig = render_national_overview(selectable_regions({"seoul": _ds(_AREAS)}))
    assert fig.layout.map.zoom == DEFAULT_ZOOM
    assert 37.4 < fig.layout.map.center.lat < 37.7
    assert 126.8 < fig.layout.map.center.lon < 127.1
    assert 9 <= fig.layout.map.zoom <= 10
    assert sum(len(t.lat) for t in _dots(fig)) == len(REGIONS)


def test_finer_dataset_used_only_when_gate_passed():
    """읍면동 전국판은 판정 통과(gate_passed True)일 때만 시군구 전국판 대신 쓴다."""
    from types import SimpleNamespace

    def ds(passed):
        return SimpleNamespace(areas=_AREAS, meta={"gate_passed": passed})

    base = {"seoul": _ds(_AREAS), "national": ds(True)}
    assert {r.dataset for r in selectable_regions({**base, "national_dong": ds(False)})} == {"seoul", "national"}
    assert {r.dataset for r in selectable_regions({**base, "national_dong": ds(True)})} == {"seoul", "national_dong"}


def test_plus_preferred_over_dong_when_both_pass():
    """휴게·제과까지 합친 판이 통과하면 그것을, 불통과면 읍면동판을 쓴다."""
    from types import SimpleNamespace

    def ds(passed):
        return SimpleNamespace(areas=_AREAS, meta={"gate_passed": passed})

    base = {"seoul": _ds(_AREAS), "national": ds(True), "national_dong": ds(True)}
    assert {r.dataset for r in selectable_regions({**base, "national_plus": ds(True)})} == {"seoul", "national_plus"}
    assert {r.dataset for r in selectable_regions({**base, "national_plus": ds(False)})} == {"seoul", "national_dong"}


def test_overview_dots_are_blue_with_white_outline():
    """예보 있는 지역은 포인트 파랑, 없는 지역은 옅은 회청색, 둘 다 흰 테두리(밑에 깐 흰 점)."""
    from ui.national_map import OUTLINE_COLOR
    from ui.theme import ACCENT
    fig = render_national_overview(selectable_regions({"seoul": _ds(_AREAS)}))
    assert _trace(fig, HAS_FORECAST_LABEL).marker.color == ACCENT
    halos = [t for t in fig.data if not t.name]
    assert halos and all(t.marker.color == OUTLINE_COLOR and t.hoverinfo == "skip" for t in halos)


def _chart_titles(at) -> list[str]:
    import json
    return [json.loads(c.proto.spec)["layout"].get("title", {}).get("text", "") for c in at.get("plotly_chart")]


@pytest.mark.parametrize("show", [True, False])
def test_overview_map_switch(show, monkeypatch):
    """SHOW_OVERVIEW_MAP을 끄면 '전국 예보 지역' 안내 지도와 옅은 점 설명만 빠지고 상세 지도는 남는다."""
    from streamlit.testing.v1 import AppTest
    from core import config
    from ui import theme
    # 저장소에 올라 있는 실제 결과(published/)로 띄운다. 좌표 파일이 있어야 상세 지도가 나온다
    monkeypatch.setattr(config, "PUBLISHED_DIR", config.resolve_published_dir(None))
    monkeypatch.setattr(theme, "SHOW_OVERVIEW_MAP", show)
    at = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=120).run()
    assert not at.exception
    titles = _chart_titles(at)
    assert ("전국 예보 지역" in titles) is show
    assert any("상권 예보 지도" in t for t in titles)  # 상세 지도는 늘 있다
    assert any("옅은 점" in c.value for c in at.caption) is show

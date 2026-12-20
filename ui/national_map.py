"""전국 지도: 예보가 있는 지역만 고를 수 있고, 나머지 지역은 위치만 보여 준다. (이슈 #6 전국판, 주초현)

왜 이렇게 만드나
  서울은 서울판(상권 단위), 서울 밖 16개 시도는 전국판(시군구 단위, 12/20 팀장 결정)으로 예보한다.
  지도는 전국 단위로 두고, 결과 파일과 좌표가 있는 지역만 골라 들어가게 한다. 나머지는 위치만 찍어 둔 밑그림이다.
  서울 밖 지역을 고르면 전국판의 모든 시군구 점을 그리고, 그 지역을 가운데에 놓는다.

나중에 지역을 붙이는 방법
  REGIONS에서 그 지역의 dataset에 published/<이름>/ 폴더 이름을, source에 자료 출처를 적는다.
  그 폴더에 scores.csv와 areas.csv(core.schemas.AREA_COLUMNS)가 있으면 지역 목록에 자동으로 나타나고,
  상권 지도는 ui/map.py의 render_area_map을 그대로 쓴다.

밑그림 위치(lat, lon)는 시도청 근처의 대략 좌표다. 화면에 지역 위치를 보여 주는 데만 쓰고,
예보나 다른 계산에는 쓰지 않는다.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

import plotly.graph_objects as go

from ui.map import MAP_STYLE

# 전국 지도의 두 가지 표시. 예보 단계 색(초록·노랑·빨강, ui.map.LEVEL_COLORS)과 헷갈리지 않게 파란 계열만 쓴다.
# 회색 바탕 지도 위에서 묻히지 않도록 점 둘레에 흰 테두리를 깐다(OUTLINE_COLOR)
HAS_FORECAST_COLOR = "#1D4ED8"  # 포인트 파랑(ui.theme.ACCENT, 성적표 모델 막대와 같은 색): 예보가 있는 지역
NO_FORECAST_COLOR = "#A9B7CF"  # 옅은 회청색: 위치만 표시한 지역
OUTLINE_COLOR = "#FFFFFF"
HAS_FORECAST_LABEL = "예보 있음"
NO_FORECAST_LABEL = "예보 없음"

NO_FORECAST_NOTICE = "옅은 점: 예보 결과 없는 지역, 위치만 표시. 서울은 상권 단위, 서울 밖은 시군구 단위."

# 서울 밖 지역에 실제로 쓰는 데이터셋 → 지도 아래에 적을 단위
_UNIT_BY_DATASET = {"national": "시군구", "national_dong": "읍면동", "national_plus": "읍면동"}


def no_forecast_notice(ready: list["Region"]) -> str:
    """전국 지도 아래 안내 한 줄. 서울 밖 지역이 실제로 어떤 단위(시군구/읍면동) 데이터로 그려지는지 적는다.

    selectable_regions가 판정을 통과한 더 촘촘한 데이터셋(FINER)으로 바꿔 넣으므로, 그 결과를 보고 단위를 정한다.
    서울 밖 예보가 없으면 서울 단위만 적는다.
    """
    units = {_UNIT_BY_DATASET[r.dataset] for r in ready if r.dataset in _UNIT_BY_DATASET}
    head = "옅은 점: 예보 결과 없는 지역, 위치만 표시. 서울은 상권 단위"
    if not units:
        return head + "."
    return head + ", 서울 밖은 " + "·".join(sorted(units)) + " 단위."

# 처음 열 때는 예보가 있는 서울 쪽을 확대해 보여 준다(파주부터 성남까지, 인천부터 하남까지).
# 지도는 그대로 전국 지도라서 축소하면 다른 시도 위치도 보인다.
DEFAULT_CENTER = {"lat": 37.58, "lon": 126.95}
DEFAULT_ZOOM = 9.3


@dataclass(frozen=True)
class Region:
    """지도에 올리는 지역(시도) 하나."""

    name: str  # 화면에 보이는 이름
    lat: float  # 밑그림용 대략 위치(시도청 근처). 예보 계산에는 쓰지 않는다
    lon: float
    zoom: float  # 상권 지도로 들어갈 때 확대 수준
    dataset: str | None = None  # 예보가 있는 published/<이름>. None이면 위치만 표시
    source: str | None = None  # 지도 아래 출처 문구(예보가 있는 지역만)


# 17개 시도. 서울은 서울판(published/seoul), 나머지는 전국판(published/national)
_NAT = {"dataset": "national", "source": "행정안전부 인허가 데이터"}
REGIONS: tuple[Region, ...] = (
    Region("서울특별시", 37.5665, 126.9780, 10, dataset="seoul", source="서울시 상권분석서비스"),
    Region("부산광역시", 35.1796, 129.0756, 10, **_NAT),
    Region("대구광역시", 35.8714, 128.6014, 10, **_NAT),
    Region("인천광역시", 37.4563, 126.7052, 10, **_NAT),
    Region("광주광역시", 35.1595, 126.8526, 10.5, **_NAT),
    Region("대전광역시", 36.3504, 127.3845, 10.5, **_NAT),
    Region("울산광역시", 35.5384, 129.3114, 10, **_NAT),
    Region("세종특별자치시", 36.4800, 127.2890, 10.5, **_NAT),
    Region("경기도", 37.2752, 127.0095, 8.5, **_NAT),
    Region("강원특별자치도", 37.8854, 127.7298, 8, **_NAT),
    Region("충청북도", 36.6357, 127.4917, 8.5, **_NAT),
    Region("충청남도", 36.6588, 126.6728, 8.5, **_NAT),
    Region("전북특별자치도", 35.8202, 127.1089, 8.5, **_NAT),
    Region("전라남도", 34.8161, 126.4629, 8, **_NAT),
    Region("경상북도", 36.5760, 128.5056, 8, **_NAT),
    Region("경상남도", 35.2383, 128.6924, 8.5, **_NAT),
    Region("제주특별자치도", 33.4890, 126.4983, 9.5, **_NAT),
)


# 더 잘게 나눈 데이터셋. 결과 파일이 있고 meta.json의 판정(gate_passed)이 통과일 때만 원래 것 대신 쓴다.
# 통과하지 못하면 원래 단위(시군구)를 그대로 둔다(docs/EXPERIMENTS.md '전국판 읍면동 단위 판정').
# 앞에 있는 것부터 먼저 쓴다(national_plus: 읍면동 + 휴게음식점·제과점, national_dong: 읍면동).
FINER: dict[str, tuple[str, ...]] = {"national": ("national_plus", "national_dong")}


def finer_dataset(name: str | None, datasets: Mapping[str, Any]) -> str | None:
    """name 대신 쓸 데이터셋 이름. FINER 후보 중 결과 파일이 있고 판정 통과인 첫 번째. 없으면 name 그대로."""
    for finer in FINER.get(name or "", ()):
        ds = datasets.get(finer)
        if ds is not None and getattr(ds, "meta", {}).get("gate_passed") is True:
            return finer
    return name


def selectable_regions(
    datasets: Mapping[str, Any],
    regions: tuple[Region, ...] = REGIONS,
) -> list[Region]:
    """지금 고를 수 있는 지역 목록.

    조건: 지역에 dataset이 적혀 있고, 그 데이터셋이 읽혀 있으며, 좌표(areas)가 있다.
    datasets는 core.published.load_all의 결과(이름 → Dataset)다.
    좌표 파일이 없는 지역은 고를 수 없게 한다(빈 지도를 띄우지 않는다).
    """
    out = []
    for r in regions:
        if r.dataset is None:
            continue
        name = finer_dataset(r.dataset, datasets)
        ds = datasets.get(name)
        if ds is not None and getattr(ds, "areas", None) is not None:
            out.append(r if name == r.dataset else replace(r, dataset=name))
    return out


def render_national_overview(
    ready: list[Region],
    regions: tuple[Region, ...] = REGIONS,
) -> go.Figure:
    """전국 지도에 지역 위치를 찍는다. 예보가 있는 지역은 진하게, 없는 지역은 옅게.

    점수나 예보 단계는 여기서 보여 주지 않는다. 이 지도는 어느 지역에 예보가 있는지만 알려 준다.
    ready: selectable_regions의 결과.
    """
    ready_names = {r.name for r in ready}
    groups = [
        (HAS_FORECAST_LABEL, HAS_FORECAST_COLOR, 13, [r for r in regions if r.name in ready_names]),
        (NO_FORECAST_LABEL, NO_FORECAST_COLOR, 10, [r for r in regions if r.name not in ready_names]),
    ]
    fig = go.Figure()
    for label, color, size, members in groups:
        if not members:
            continue
        # 흰 테두리: 지도 점(Scattermap)은 테두리 선을 지원하지 않아, 조금 큰 흰 점을 같은 자리에 먼저 깐다.
        # 이름이 없고 범례·마우스 안내에 나오지 않는다
        fig.add_trace(
            go.Scattermap(
                lat=[r.lat for r in members],
                lon=[r.lon for r in members],
                mode="markers",
                marker={"size": size + 5, "color": OUTLINE_COLOR},
                hoverinfo="skip",
                showlegend=False,
            )
        )
        fig.add_trace(
            go.Scattermap(
                lat=[r.lat for r in members],
                lon=[r.lon for r in members],
                mode="markers",
                marker={"size": size, "color": color},
                name=label,
                customdata=[f"{r.name}<br>{label}" for r in members],
                hovertemplate="%{customdata}<extra></extra>",
            )
        )
    fig.update_layout(
        map={"center": DEFAULT_CENTER, "zoom": DEFAULT_ZOOM, "style": MAP_STYLE},  # 서울 지도와 같은 배경
        title={"text": "전국 예보 지역", "x": 0, "xanchor": "left", "font": {"size": 16, "color": "#202124"}},
        height=480,
        margin={"r": 0, "t": 48, "l": 0, "b": 0},
        legend={"orientation": "h", "x": 1, "xanchor": "right", "y": 1.0, "yanchor": "bottom",
                "title": {"text": ""}, "font": {"size": 13}},
        font_family="Pretendard, sans-serif",
    )
    return fig

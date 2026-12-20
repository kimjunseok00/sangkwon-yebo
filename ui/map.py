"""서울 상권 점 지도. (이슈 #6, 주초현)

render_area_map(df)을 호출하면 Plotly scatter_map Figure와 제외된 행 수를 돌려준다.
입력 df는 scores와 areas를 area_code로 합쳐 업종으로 필터링한 표여야 한다.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

# 예보 단계 → 색. 신호등처럼 평이 초록, 관심 노랑, 주의 빨강(12/20 주초현 결정).
# 흑백 배경 지도 위에서도 또렷하게 보이도록 채도가 높은 색을 쓰고, 노랑은 연한 회색 위에서 묻히지 않게 금빛 쪽으로 둔다.
# 화면 전체(지도 점, 범례, 머리 영역 단계 띠, 타임머신, 예보 표, 후보지 카드)가 이 값을 함께 쓴다
LEVEL_COLORS: dict[str, str] = {
    "평이": "#2F9E44",
    "관심": "#F2B705",
    "주의": "#E03131",
}
# 알 수 없는 단계에 쓰는 회색(어느 단계로도 보이지 않게)
UNKNOWN_LEVEL_COLOR = "#9AA0A6"
# 범례가 평이 → 관심 → 주의 순서로 나오게 고정
LEVEL_ORDER = ["평이", "관심", "주의"]

# 배경 지도: 한글 지명이 나오는 OpenStreetMap 기본 타일을 흑백으로 바꿔 밝게 깐다. 단계 색 3개만 눈에 띄게 한다.
# 왜 이 지도인가
#   - 전에 쓰던 carto-positron은 지명을 영어로 적는다(GOYANG, Gyohyeon-ri).
#   - OpenStreetMap 기본 타일은 한국 지명을 한글로 적고, API 키가 필요 없다.
#   - 원래 색(초록 공원, 노란·빨간 도로)은 평이·관심·주의 색과 헷갈리므로 채도를 빼고(raster-saturation -1) 밝기를 올린다.
# Plotly는 map_style에 MapLibre 스타일 객체(dict)를 그대로 받는다. 출처 표기(© OpenStreetMap contributors)는
# attribution으로 지도 오른쪽 아래에 뜬다. OpenStreetMap 타일 이용 정책상 출처 표기는 지우지 않는다.
MAP_STYLE: dict = {
    "version": 8,
    "id": "sangkwon-osm-gray",
    "sources": {
        "osm": {
            "type": "raster",
            "tiles": ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
            "tileSize": 256,
            "maxzoom": 19,
            "attribution": '<a href="https://www.openstreetmap.org/copyright" target="_blank">'
                           "&copy; OpenStreetMap contributors</a>",
        }
    },
    "layers": [
        {
            "id": "osm-gray",
            "type": "raster",
            "source": "osm",
            "paint": {
                "raster-saturation": -1,
                # 바탕을 밝고 옅게 해 단계 색 점이 앞으로 나오게 한다(지명 글자는 진한 회색으로 남는다)
                "raster-brightness-min": 0.3,
                "raster-contrast": -0.2,
            },
        }
    ],
    "glyphs": "https://fonts.openmaptiles.org/{fontstack}/{range}.pbf",
}

# 다크 모드용 배경 지도: 같은 한글 지명 지도를 어둡게 눌러 쓴다(키 없이 한글 지명이 나오는 어두운 지도가 따로 없어서).
# 지명 글자는 진한 색이라 너무 어둡게 하면 안 읽히므로 중간 회색까지만 낮춘다
MAP_STYLE_DARK: dict = {
    **MAP_STYLE,
    "id": "sangkwon-osm-gray-dark",
    "layers": [
        {
            "id": "osm-gray",
            "type": "raster",
            "source": "osm",
            "paint": {
                "raster-saturation": -1,
                "raster-brightness-min": 0.08,
                "raster-brightness-max": 0.62,
                "raster-contrast": 0.05,
            },
        }
    ],
}

# 서울 시청 근처
_CENTER_LAT = 37.5665
_CENTER_LON = 126.9780
_ZOOM = 10


def marker_size(n_points: int) -> int:
    """점 개수에 맞춘 점 크기(픽셀). Plotly 지도 점은 확대·축소해도 크기가 그대로라,
    점이 많을수록(전국판 수천 곳) 작게 그려 겹쳐 뭉치지 않게 한다. 서울판(1,300곳 안팎)은 그대로 크게."""
    if n_points <= 1500:
        return 11
    if n_points <= 3000:
        return 7
    return 5


def level_color(level: str) -> str:
    """예보 단계 문자열을 색 코드로 바꾼다. 알 수 없는 단계는 회색으로 처리한다."""
    return LEVEL_COLORS.get(level, UNKNOWN_LEVEL_COLOR)


def render_area_map(
    df: pd.DataFrame,
    industry_name: str | None = None,
    *,
    region_name: str = "서울",
    center: tuple[float, float] | None = None,
    zoom: float | None = None,
) -> tuple[go.Figure, int]:
    """상권 중심 좌표를 예보 단계 색으로 점 지도에 그린다.

    region_name, center(위도, 경도), zoom은 서울 밖 지역을 나중에 붙일 때 쓴다(ui/national_map.py).
    넘기지 않으면 지금까지와 같은 서울 지도가 나온다.

    입력 df는 scores와 areas를 area_code로 합친 표여야 한다.
    필수 열: area_code, area_name, lat, lon, level,
             close_rate, stores_avg, rank_in_industry, n_in_industry.

    score·percentile 같은 점수 숫자는 hover에 표시하지 않는다(AGENTS.md).
    좌표가 없는 행은 0으로 채우지 않고 제외한다(결측 ≠ 0).

    반환: (Plotly Figure, 좌표 결측으로 제외된 행 수).
    """
    # 좌표가 없는 행 제외 — 결측을 0으로 채우지 않는다
    valid = df["lat"].notna() & df["lon"].notna()
    n_dropped = int((~valid).sum())
    plot_df = df[valid].copy()

    # 단계 열을 카테고리로 고정해 색 순서를 보장한다
    plot_df["level"] = pd.Categorical(plot_df["level"], categories=LEVEL_ORDER, ordered=True)
    plot_df = plot_df.sort_values("level")

    # hover 텍스트를 미리 만든다 — 점수 숫자(score, percentile)는 넣지 않는다
    plot_df = plot_df.assign(
        _hover=(
            plot_df["area_name"]
            + "<br>예보 단계: " + plot_df["level"].astype(str)
            + "<br>업종 내 순위: " + plot_df["rank_in_industry"].astype(str)
            + " / " + plot_df["n_in_industry"].astype(str)
            + "<br>올해 폐업률: " + (plot_df["close_rate"] * 100).round(1).astype(str) + "%"
            + "<br>평균 점포 수: " + plot_df["stores_avg"].round(0).astype(int).astype(str)
        )
    )

    title = f"{region_name} 상권 예보 지도"
    if industry_name:
        title += f"  |  {industry_name}"

    lat0, lon0 = (_CENTER_LAT, _CENTER_LON) if center is None else center
    fig = px.scatter_map(
        plot_df,
        lat="lat",
        lon="lon",
        color="level",
        color_discrete_map=LEVEL_COLORS,
        category_orders={"level": LEVEL_ORDER},
        hover_name="area_name",
        custom_data=["_hover"],
        zoom=_ZOOM if zoom is None else zoom,
        center={"lat": lat0, "lon": lon0},
        title=title,
        height=550,
    )
    # hover 내용을 _hover 열로 교체한다. 점은 개수에 맞춰 크기를 정하고 살짝 비치게 해 겹친 상권도 보이게 한다.
    # 단계 순서(평이 → 관심 → 주의)대로 그리므로 '주의' 점이 맨 위에 온다
    size = marker_size(len(plot_df))
    fig.update_traces(
        hovertemplate="%{customdata[0]}<extra></extra>",
        marker={"size": size, "opacity": 0.85},
    )
    # 흰 테두리: 지도 점은 테두리 선을 지원하지 않아, 조금 큰 흰 점을 모든 점 밑에 먼저 깐다(이름·범례·안내 없음)
    if len(plot_df):
        fig.add_trace(go.Scattermap(
            lat=plot_df["lat"], lon=plot_df["lon"], mode="markers",
            marker={"size": size + 2, "color": "#FFFFFF", "opacity": 0.9},
            hoverinfo="skip", showlegend=False,
        ))
        fig.data = (fig.data[-1],) + fig.data[:-1]
    fig.update_layout(
        map_style=MAP_STYLE,
        margin={"r": 0, "t": 48, "l": 0, "b": 0},
        title={"x": 0, "xanchor": "left", "font": {"size": 16, "color": "#202124"}},
        # 범례는 지도 위에 평이 → 관심 → 주의 순서로 가로로 둔다
        legend={"orientation": "h", "x": 1, "xanchor": "right", "y": 1.0, "yanchor": "bottom",
                "title": {"text": "예보 단계  "}, "font": {"size": 13}},
        font_family="Pretendard, sans-serif",
        hoverlabel={"bgcolor": "#FFFFFF", "font_family": "Pretendard, sans-serif"},
    )
    return fig, n_dropped

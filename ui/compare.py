"""후보지 비교: 같은 업종 상권 2곳부터 3곳까지 나란히 보기. (이슈 #9, 주초현)

왜 따로 두나
  app.py는 화면 순서만 적고, 비교에 쓸 표·그래프·설명 문장은 여기서 만든다.
  화면(Streamlit) 없이 테스트할 수 있게 모든 함수는 표, Figure, 문자열만 돌려준다.

읽는 값
  published/ 결과(core/published.py의 Dataset)만 읽는다. 모델이나 실험을 다시 돌리지 않는다(AGENTS.md 12).
  - 예보 단계·순위·올해 폐업률·3년 평균 폐업률·평균 점포 수: scores.csv
  - 지난 해들의 폐업률: history.csv의 close_rate(그해 말에 알던 값)와 next_close_rate(다음 해 실제 값)
  - 지난 해들의 점포 수: 지금 history.csv에 없다. 열이 생기면 그대로 쓰고, 없으면 '데이터 없음'으로 둔다.

지키는 규칙
  - 점수(score) 숫자는 보여 주지 않는다. 단계와 "같은 업종 N곳 중 k번째"로만 보여 준다.
  - 결측은 0으로 채우지 않는다. 화면에는 '데이터 없음'으로 나온다.
  - 설명 문장은 숫자에서 만든 고정 문장이다(LLM을 부르지 않는다). 단정 표현을 쓰지 않는다.
"""
from __future__ import annotations

import math
from html import escape

import pandas as pd
import plotly.graph_objects as go

from ui.theme import level_chip

MAX_PICKS = 3
MIN_PICKS = 2
TREND_YEARS = 3  # 폐업률 추이를 몇 해 보여 줄지(ISSUES.md #9: 3년)
NO_DATA = "데이터 없음"

# 시연 기본값(ISSUES.md #9 완료 조건: "망원동 카페 vs 연남동 카페")
DEMO_INDUSTRY_HINTS = ("커피", "카페")
DEMO_AREA_HINTS = ("망원", "연남")

# 선 2개부터 3개까지를 색 대신 선 모양과 점 모양으로 구분한다. 강조색은 예보 단계 3색만 쓴다(AGENTS.md 화면 스타일 규칙)
# 회색 하나만 쓰는 이유: 밝은 화면과 어두운 화면 모두에서 읽혀야 한다(ui/theme.py와 같은 방식)
LINE_GRAY = "#80868B"
LINE_STYLES: list[tuple[str, str]] = [("solid", "circle"), ("dash", "square"), ("dot", "diamond")]
RULE = "rgba(128, 128, 128, 0.35)"  # 가는 선. ui/theme.py의 구분선과 같은 값

# 올해 폐업률이 3년 평균과 이 차이(비율 포인트) 안이면 '비슷한 편'이라고 쓴다
SIMILAR_BAND = 0.005


def _is_missing(value: object) -> bool:
    return value is None or (isinstance(value, float) and math.isnan(value)) or value is pd.NA


def pct(value: object) -> str:
    """비율(0.123)을 '12.3%'로. 값이 없으면 '데이터 없음'(0%로 쓰지 않는다)."""
    if _is_missing(value):
        return NO_DATA
    return f"{float(value):.1%}"


def default_industry(industries: list[str]) -> str | None:
    """업종 목록에서 시연용 기본 업종(커피·카페)을 고른다. 없으면 첫 업종."""
    for name in industries:
        if any(h in name for h in DEMO_INDUSTRY_HINTS):
            return name
    return industries[0] if industries else None


def default_picks(view: pd.DataFrame) -> list[str]:
    """업종 하나로 거른 scores에서 처음 보여 줄 상권 코드 2곳을 고른다.

    1) 이름에 '망원', '연남'이 들어간 상권이 있으면 그 순서대로 하나씩
    2) 모자라면 위험 순위 1번째(가장 위쪽)와 마지막(가장 아래쪽)으로 채운다. 단계 차이가 보이게 하려는 것
    """
    ordered = view.sort_values("rank_in_industry")
    picks: list[str] = []
    for hint in DEMO_AREA_HINTS:
        hit = ordered[ordered["area_name"].fillna("").str.contains(hint, regex=False)]
        hit = hit[~hit["area_code"].isin(picks)]
        if len(hit):
            picks.append(str(hit["area_code"].iloc[0]))
    for code in [ordered["area_code"].iloc[0], ordered["area_code"].iloc[-1]] if len(ordered) else []:
        if len(picks) >= MIN_PICKS:
            break
        if str(code) not in picks:
            picks.append(str(code))
    return picks


def area_labels(view: pd.DataFrame) -> dict[str, str]:
    """상권 코드 → 고르기 상자에 보일 이름. 같은 이름이 둘 이상이면 상권 종류를 붙여 구분한다."""
    names = view.set_index("area_code")["area_name"].fillna(NO_DATA)
    dup = names.duplicated(keep=False)
    types = view.set_index("area_code")["area_type"].fillna("")
    return {
        str(code): (f"{name} ({types[code]})" if dup[code] and types[code] else str(name))
        for code, name in names.items()
    }


def close_rate_trend(scores_rows: pd.DataFrame, history: pd.DataFrame | None,
                     years: int = TREND_YEARS) -> pd.DataFrame:
    """고른 상권들의 연도별 폐업률(최근 years해). 한 행 = 상권 × 연도.

    scores_rows: scores.csv에서 같은 업종의 고른 상권만 남긴 행.
    history: history.csv 전체(없으면 None). 같은 상권·업종 행에서 지난 해 값을 가져온다.
      - base_year 해의 close_rate(그해 말에 알던 폐업률)를 먼저 쓰고
      - 없으면 target_year 해의 next_close_rate(다음 해 실제 폐업률)를 쓴다. 둘 다 publish가 만든 값이다.
    값을 찾지 못한 해는 0이 아니라 결측(NaN)으로 남긴다. 그래프에서는 그 점이 비고, 표에는 '데이터 없음'.
    반환 열: area_code, area_name, year, close_rate
    """
    base_year = int(scores_rows["base_year"].iloc[0])
    wanted = list(range(base_year - years + 1, base_year + 1))
    known: dict[tuple[str, int], float] = {}
    for r in scores_rows.itertuples():
        if not _is_missing(r.close_rate):
            known[(str(r.area_code), base_year)] = float(r.close_rate)
    if history is not None and len(history):
        industry_codes = set(scores_rows["industry_code"].astype(str))
        area_codes = set(scores_rows["area_code"].astype(str))
        h = history[history["industry_code"].astype(str).isin(industry_codes)
                    & history["area_code"].astype(str).isin(area_codes)]
        for r in h.itertuples():
            key = (str(r.area_code), int(r.base_year))
            if key not in known and not _is_missing(r.close_rate):
                known[key] = float(r.close_rate)
        for r in h.itertuples():
            key = (str(r.area_code), int(r.target_year))
            if key not in known and not _is_missing(r.next_close_rate):
                known[key] = float(r.next_close_rate)
    rows = [
        {"area_code": str(r.area_code), "area_name": r.area_name, "year": y,
         "close_rate": known.get((str(r.area_code), y), float("nan"))}
        for r in scores_rows.itertuples() for y in wanted
    ]
    return pd.DataFrame(rows, columns=["area_code", "area_name", "year", "close_rate"])


def store_change(area_code: str, scores_rows: pd.DataFrame, history: pd.DataFrame | None,
                 years: int = TREND_YEARS) -> tuple[float | None, float | None, int | None]:
    """평균 점포 수의 (올해 값, years-1해 전 값, 그 해). 지난 값이 없으면 (올해 값, None, None).

    지금 history.csv에는 점포 수 열이 없어 지난 값은 '데이터 없음'으로 나온다.
    publish가 history.csv에 stores_avg를 넣어 주면 이 함수가 그대로 읽는다(화면에서 계산하지 않는다).
    """
    row = scores_rows[scores_rows["area_code"].astype(str) == str(area_code)].iloc[0]
    now = None if _is_missing(row["stores_avg"]) else float(row["stores_avg"])
    if history is None or "stores_avg" not in history.columns:
        return now, None, None
    then_year = int(row["base_year"]) - years + 1
    h = history[(history["area_code"].astype(str) == str(area_code))
                & (history["industry_code"].astype(str) == str(row["industry_code"]))
                & (history["base_year"] == then_year)]
    if h.empty or _is_missing(h["stores_avg"].iloc[0]):
        return now, None, None
    return now, float(h["stores_avg"].iloc[0]), then_year


def store_text(now: float | None, then: float | None, then_year: int | None) -> str:
    """점포 수 칸에 쓸 글: '평균 24곳 (2023년 30곳에서 6곳 줄어듦)' 같은 식."""
    if now is None:
        return NO_DATA
    text = f"평균 {now:,.0f}곳"
    if then is None or then_year is None:
        return text + f" (지난 해 점포 수 {NO_DATA})"
    diff = round(now) - round(then)
    if diff == 0:
        return text + f" ({then_year}년과 같음)"
    word = "늘어남" if diff > 0 else "줄어듦"
    return text + f" ({then_year}년 {then:,.0f}곳에서 {abs(diff):,}곳 {word})"


def explain_text(row: pd.Series) -> str:
    """상권 하나의 설명 문장. scores.csv의 숫자만 넣어 만든 고정 문장이다(LLM 아님).

    순위 → 단계 → 올해 폐업률과 3년 평균 비교 순서. '망한다' 같은 단정 표현은 쓰지 않는다.
    """
    parts = [
        f"같은 업종 {int(row['n_in_industry']):,}곳 중 위험 순위 {int(row['rank_in_industry']):,}번째로, "
        f"'{row['level']}' 단계입니다."
    ]
    now, avg, year = row["close_rate"], row["close_rate_3y"], int(row["base_year"])
    if _is_missing(now) or _is_missing(avg):
        parts.append(f"{year}년 폐업률은 {pct(now)}, 최근 3년 평균은 {pct(avg)}이라 둘을 비교하지 않았습니다.")
    else:
        gap = float(now) - float(avg)
        if abs(gap) <= SIMILAR_BAND:
            trend = f"최근 3년 평균({pct(avg)})과 비슷한 편입니다"
        elif gap > 0:
            trend = f"최근 3년 평균({pct(avg)})보다 높은 편입니다"
        else:
            trend = f"최근 3년 평균({pct(avg)})보다 낮은 편입니다"
        parts.append(f"과거 통계상 {year}년 폐업률은 {pct(now)}로, {trend}.")
    return " ".join(parts)


def summary_text(picked: pd.DataFrame, labels: dict[str, str]) -> str:
    """비교한 곳들 가운데 위험 순위가 가장 위쪽인 곳을 한 줄로 알려 준다."""
    top = picked.sort_values("rank_in_industry").iloc[0]
    return (
        f"고른 {len(picked)}곳 중 같은 업종 안 위험 순위가 가장 위쪽인 곳은 "
        f"{labels.get(str(top['area_code']), top['area_name'])}입니다."
    )


def card_html(row: pd.Series, label: str, trend: pd.DataFrame, store_line: str) -> str:
    """상권 하나의 비교 칸(HTML). 이름 → 단계 띠 → 순위 → 폐업률 추이 → 점포 수 → 설명."""
    mine = trend[trend["area_code"] == str(row["area_code"])].sort_values("year")
    trend_line = " · ".join(f"{int(y)}년 {pct(v)}" for y, v in zip(mine["year"], mine["close_rate"]))
    items = [
        ("업종 내 순위", f"{int(row['n_in_industry']):,}곳 중 {int(row['rank_in_industry']):,}번째"),
        ("폐업률 추이", trend_line or NO_DATA),
        ("3년 평균 폐업률", pct(row["close_rate_3y"])),
        ("점포 수", store_line),
    ]
    rows_html = "".join(
        f'<div class="sy-cmp-item"><b>{escape(k)}</b><span>{escape(v)}</span></div>' for k, v in items
    )
    return (
        '<div class="sy-cmp">'
        f'<div class="sy-cmp-name">{escape(label)}</div>'
        f'<div class="sy-cmp-level">{level_chip(str(row["level"]))}</div>'
        f"{rows_html}"
        f'<p class="sy-cmp-text">{escape(explain_text(row))}</p>'
        "</div>"
    )


# 비교 칸 스타일. ui/theme.py의 글꼴·색을 그대로 쓰고, 칸은 가는 선으로만 나눈다(둥근 카드·그림자 없음)
COMPARE_CSS = f"""
<style>
.sy-cmp {{ border-top: 3px solid currentColor; padding-top: 10px; }}
.sy-cmp-name {{ font-size: 20px; font-weight: 700; color: inherit; margin-bottom: 6px; }}
.sy-cmp-level {{ margin-bottom: 8px; }}
.sy-cmp .sy-chip {{ display: inline-block; padding: 1px 10px; font-weight: 700; }}
.sy-cmp-item {{ border-top: 1px solid {RULE}; padding: 6px 0; font-size: 14px; }}
.sy-cmp-item b {{ display: block; font-size: 12px; font-weight: 500; color: inherit; opacity: 0.68; }}
.sy-cmp-item span {{ color: inherit; }}
.sy-cmp-text {{ border-top: 1px solid {RULE}; padding-top: 8px; font-size: 14px; color: inherit; line-height: 1.55; }}
</style>
"""


def trend_figure(trend: pd.DataFrame, labels: dict[str, str], industry_name: str) -> go.Figure:
    """고른 상권들의 연도별 폐업률 선 그래프. 값이 없는 해는 선이 끊긴다(0으로 그리지 않는다)."""
    fig = go.Figure()
    for i, (code, g) in enumerate(trend.groupby("area_code", sort=False)):
        dash, symbol = LINE_STYLES[i % len(LINE_STYLES)]
        g = g.sort_values("year")
        fig.add_trace(go.Scatter(
            x=g["year"], y=g["close_rate"], mode="lines+markers", name=labels.get(code, code),
            line={"color": LINE_GRAY, "dash": dash, "width": 2.5},
            marker={"size": 9, "color": LINE_GRAY, "symbol": symbol},
            connectgaps=False, hovertemplate="%{x}년 폐업률 %{y:.1%}<extra>%{fullData.name}</extra>",
        ))
    fig.update_layout(
        title={"text": f"폐업률 추이 | {industry_name}", "x": 0, "xanchor": "left"},
        height=340, margin={"l": 10, "r": 10, "t": 50, "b": 10},
        legend={"orientation": "h", "yanchor": "bottom", "y": -0.3, "x": 0},
        font={"family": "Pretendard, -apple-system, sans-serif"},
    )
    fig.update_xaxes(tickmode="array", tickvals=sorted(trend["year"].unique()),
                     ticktext=[f"{int(y)}년" for y in sorted(trend["year"].unique())])
    fig.update_yaxes(tickformat=".0%", rangemode="tozero", gridcolor=RULE, showgrid=True)
    return fig

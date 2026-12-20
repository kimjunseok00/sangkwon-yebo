"""성적표와 타임머신 화면을 그린다."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.published import Dataset
from core import config
from core.schemas import RESULT_COLUMNS
from ui.map import level_color
from ui.theme import ACCENT, SOURCES, built_at_text, chart_fig, chart_theme, gate_sentence, highlight_label

_METHOD_LABELS = {
    "model": "모델",
    "baseline_last_year": "작년 폐업률 기준선",
    "baseline_3y_avg": "최근 3년 평균 기준선",
}
# 모델 막대만 화면 포인트 색(파랑)으로 칠하고 기준선은 회색으로 둬서 "모델이 기준선보다 나은가"가 한눈에 보이게 한다.
# 파랑은 ui/theme.py의 ACCENT 하나만 쓴다(예보 단계 색과 겹치지 않는 색)
_METHOD_COLORS = {
    "model": ACCENT,
    "baseline_last_year": "#9AA0A6",
    "baseline_3y_avg": "#D0D0D0",
}
# AUC 쉬운 풀이. experiments/backtest.py의 evaluate가 시험 연도 칸 전체에서 roc_auc_score(정답 risk_next =
# 다음 해 같은 업종 폐업률 상위 25%, 점수 = 모델 점수)로 계산하는 값과 같은 뜻이다
AUC_NOTE = (
    "! AUC: 다음 해 실제로 폐업이 몰린 곳(같은 업종 폐업률 상위 25%)과 아닌 곳을 하나씩 뽑았을 때, "
    "몰린 곳을 더 위험하다고 맞힐 확률. 0.5면 동전 던지기, 1에 가까울수록 정확."
)
_HISTORY_COLUMNS = {
    "base_year", "area_code", "area_name", "area_type", "industry_code",
    "industry_name", "rank_in_industry", "n_in_industry", "level",
    "close_rate", "actual_caution",
}


def _metric_chart(results: pd.DataFrame, metric: str, title: str, percent: bool,
                  full_title: str | None = None) -> go.Figure:
    """성적표의 한 지표를 연도별 그룹 막대그래프로 만든다."""
    fig = go.Figure()
    present_methods = results["method"].drop_duplicates().tolist()
    methods = [method for method in _METHOD_LABELS if method in present_methods]
    methods.extend(method for method in present_methods if method not in _METHOD_LABELS)
    for method in methods:
        rows = results[results["method"] == method].sort_values("test_year")
        values = pd.to_numeric(rows[metric], errors="coerce")
        text = [
            f"{value:.1%}" if percent else f"{value:.3f}"
            for value in values
        ]
        fig.add_trace(go.Bar(
            name=_METHOD_LABELS.get(method, str(method)),
            x=rows["test_year"].astype(int).astype(str),
            y=values,
            text=text,
            textposition="outside",
            marker_color=_METHOD_COLORS.get(method, "#707070"),
            hovertemplate=(
                "예측 기준 연도 %{x}<br>" + title + ": %{y:.1%}<extra>%{fullData.name}</extra>"
                if percent else
                "예측 기준 연도 %{x}<br>" + title + ": %{y:.3f}<extra>%{fullData.name}</extra>"
            ),
        ))
    # 제목은 맨 위, 범례는 그 아래 한 줄에 둔다. 둘을 같은 높이에 두면 긴 제목("상위 10% 경고 정밀도")이
    # 범례 첫 항목과 겹친다. 위쪽 여백(t)을 넓혀 제목과 범례가 각자 자리를 갖게 한다
    fig.update_layout(
        # 그래프 제목에는 풀어 쓴 이름(full_title)을, 세로축과 마우스 안내에는 짧은 이름(title)을 쓴다
        title={"text": full_title or title, "x": 0, "xanchor": "left", "y": 0.98, "yanchor": "top",
               "font": {"size": 16}},
        barmode="group",
        bargap=0.2,
        margin={"l": 8, "r": 8, "t": 88, "b": 8},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0, "xanchor": "left"},
        xaxis_title="예측 기준 연도",
        yaxis_title=title,
        yaxis={"range": [0, 1], "tickformat": ".0%" if percent else ".2f"},
        template="plotly_white",
    )
    return fig


def _render_history(ds: Dataset) -> None:
    """타임머신에서 과거 예보를 고르고 정답을 직접 공개한다."""
    st.markdown("### " + highlight_label("타임머신: 그해 예보는 맞았을까요?"), unsafe_allow_html=True)
    history = ds.history
    if history is None or history.empty:
        st.info("타임머신 기록 없음")
        return

    missing = _HISTORY_COLUMNS - set(history.columns)
    if missing:
        raise ValueError(f"타임머신 기록에 필요한 열이 없습니다: {sorted(missing)}")

    # 세 칸(연도, 업종, 지역)을 한 줄에 나란히 둔다. 고르는 순서대로 왼쪽부터 놓는다
    year_col, industry_col, area_col = st.columns([1, 2, 2])
    years = sorted(pd.to_numeric(history["base_year"], errors="raise").astype(int).unique())
    year = year_col.selectbox("예측 기준 연도", years, index=len(years) - 1, key=f"{ds.name}-history-year")
    by_year = history[pd.to_numeric(history["base_year"], errors="raise") == year]
    industries = (
        by_year[["industry_code", "industry_name"]]
        .drop_duplicates()
        .sort_values("industry_name")
    )
    industry_codes = industries["industry_code"].tolist()
    industry_names = dict(zip(industries["industry_code"], industries["industry_name"]))
    industry_code = industry_col.selectbox(
        "업종",
        industry_codes,
        format_func=lambda code: industry_names[code],
        key=f"{ds.name}-{year}-history-industry",
    )
    by_industry = by_year[by_year["industry_code"] == industry_code]
    areas = (
        by_industry[["area_code", "area_name", "area_type"]]
        .drop_duplicates("area_code")
        .sort_values("area_name")
    )
    area_options = [
        (row.area_code, row.area_name, row.area_type)
        for row in areas.itertuples(index=False)
    ]
    area_code, area_name, _ = area_col.selectbox(
        "지역",
        area_options,
        format_func=lambda area: f"{area[1]} ({area[2]})",
        key=f"{ds.name}-{year}-{industry_code}-history-area",
    )
    selected = by_industry[by_industry["area_code"] == area_code]
    if selected.empty:
        st.info("선택한 조건의 예보 기록 없음")
        return
    row = selected.iloc[0]

    level = str(row["level"])
    color = level_color(level)  # 지도·범례·예보 표와 같은 단계 색(ui/map.py)
    st.markdown(
        f'<div style="border-left: 8px solid {color}; padding: 8px 12px; '
        f'font-size: 1.25rem; font-weight: 600;">{level}</div>',
        unsafe_allow_html=True,
    )
    st.write(
        f"{year}년 말 예보 · {area_name} · {industry_names[industry_code]} · "
        f"같은 업종 {int(row['n_in_industry'])}곳 중 {int(row['rank_in_industry'])}번째"
    )
    close_rate = row["close_rate"]
    if pd.isna(close_rate):
        st.caption("예보 시점의 폐업률: 자료 없음")
    else:
        st.caption(f"예보 시점의 폐업률: {float(close_rate):.1%}")

    hit_rates = ds.meta.get("caution_hit_rate", {})
    summary = hit_rates.get(str(year), hit_rates.get(year, {}))
    if summary and summary.get("hit_rate") is not None and summary.get("base_rate") is not None:
        st.caption(
            f"그해 '주의' 예보 중 실제 적중 {summary['hit_rate']:.1%} "
            f"(아무 곳이나 골랐다면 {summary['base_rate']:.1%})"
        )
    else:
        st.caption("그해 '주의' 예보 적중률 집계 없음")

    if st.button(
        "정답 공개",
        key=f"{ds.name}-{year}-{industry_code}-{area_code}-reveal",
    ):
        actual = row["actual_caution"]
        target_year = year + 1
        if pd.isna(actual):
            st.info(f"{target_year}년 실제 결과 기록 없음")
        elif int(actual) == 1:
            st.write(f"{target_year}년 실제: 같은 업종 폐업률 상위 25%였음")
        else:
            st.write(f"{target_year}년 실제: 같은 업종 폐업률 상위 25%가 아니었음")


def render_scorecard(ds: Dataset) -> None:
    """연도별 성적 그래프와 타임머신을 표시한다.

    Args:
        ds: core.published.load_all()이 읽은 데이터셋.
    """
    st.markdown("### " + highlight_label("성적표: 과거 예보는 얼마나 맞았는지 알려드릴게요"), unsafe_allow_html=True)
    results = ds.scorecard
    if results.empty:
        st.info("성적표 기록 없음")
    else:
        missing = set(RESULT_COLUMNS) - set(results.columns)
        if missing:
            raise ValueError(f"성적표에 필요한 열이 없습니다: {sorted(missing)}")
        results = results.copy()
        results["test_year"] = pd.to_numeric(results["test_year"], errors="raise")

        # 기술 문장(meta.json gate_detail) 대신 같은 판정을 쉬운 말로 쓴다
        st.write(gate_sentence(ds.meta))
        dark = bool(st.session_state.get("dark_mode", False))  # 옆 칸 "다크 모드" 스위치(app.py)
        auc_col, precision_col = st.columns(2)
        with auc_col:
            st.plotly_chart(
                chart_fig(_metric_chart(results, "auc", "AUC", percent=False,
                                        full_title="AUC (Area Under the Curve)"), dark),
                width="stretch", theme=chart_theme(dark),
            )
        with precision_col:
            st.plotly_chart(
                chart_fig(_metric_chart(results, "precision_at_top", "상위 10% 경고 정밀도", percent=True), dark),
                width="stretch", theme=chart_theme(dark),
            )
        st.caption("모델이 기준선보다 낮은 해도 빼지 않은 전체 시험 결과")
        st.caption(AUC_NOTE)

    _render_history(ds)
    # 출처 이름은 화면 다른 곳과 같은 표(ui/theme.py SOURCES)에서 읽는다. 없는 이름이면 내부 이름 대신 '출처 정보 없음'
    source = SOURCES.get(ds.name, "출처 정보 없음")
    # 결과 만든 시각(ISO)은 사이드바와 같은 "2026년 12월 18일" 꼴(한국 시간)로 보여 준다
    st.caption(f"자료: {source} · 결과 생성: {built_at_text(ds.meta.get('built_at'))}")
    st.caption(config.CAUTION_TEXT)

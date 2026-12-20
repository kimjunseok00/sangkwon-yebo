"""Streamlit 진입점. (주초현)

데이터 흐름: published/<seoul|national>/ (experiments.make_all 또는 publish가 만든 파일) → 화면.
화면은 실험이나 모델 학습을 직접 돌리지 않는다. API(api/)와 같은 파일을 같은 모듈(core/published.py)로
읽으므로 화면과 API의 숫자가 항상 같다. 결과 파일이 없으면 가상 데이터로 만들어 보여 주고 경고한다.

지도(이슈 #6), 후보지 비교(#9), 설명(#8)은 이 위에 붙인다. 출처·한계 안내(#19)는 맨 아래. 성적표 그래프는 ui/scorecard.py(#4, 이민준).

서울판과 전국판을 고를 수 있다(12/20 팀장 결정). 처음 열면 서울판이다.
전국판은 전국 인허가 데이터로 학습·채점한 모델이다(전국 과거 맞히기 3/3 통과). 서울 교차 확인(#20 C3)은
불통과였고 서울 학습 모델의 전국 적용도 불통과(1/3)였으므로, 전국판을 고르면 그 사실을 맨 위에 밝힌다
(theme.DATASET_NOTES, 경위는 docs/EXPERIMENTS.md). published/national/ 이 없으면 서울판만 보인다.
"""

import tempfile
from pathlib import Path

import streamlit as st

from core import config
from core.published import Dataset, load_all, synthetic_fallback
from core.llm import LLMError
from engine.ask import extract, search
from ui import about, compare, theme
from ui.map import render_area_map
from ui.national_map import FINER, finer_dataset, no_forecast_notice, render_national_overview, selectable_regions
from ui.scorecard import render_scorecard

LABELS = {"seoul": "서울판 (상권 단위)", "national": "전국판 (시군구 단위)", "national_dong": "전국판 (읍면동 단위)",
          "national_plus": "전국판 (읍면동 단위)", "synthetic": "가상 데이터"}
# 화면에서 숨기는 데이터셋. 12/14에는 전국판을 숨겼으나 12/20 팀장 결정으로 보여 준다(docs/EXPERIMENTS.md).
HIDDEN: set[str] = set()

# 탭 아이콘을 정하지 않으면 Streamlit 기본 아이콘(왕관)이 뜬다. 이모지 대신 단계 색 막대 아이콘을 쓴다(ui/theme.py)
st.set_page_config(page_title=theme.PAGE_TITLE, page_icon=theme.favicon(), layout="wide")
st.markdown(theme.PAGE_CSS, unsafe_allow_html=True)


@st.cache_resource
def load_datasets(published_dir: str) -> dict[str, Dataset]:
    """결과 파일을 한 번만 읽는다. 없으면 임시 폴더에 가상 결과를 만든다."""
    found = load_all(Path(published_dir))
    if found:
        return found
    return synthetic_fallback(Path(tempfile.mkdtemp(prefix="sangkwon_synthetic_")))


datasets = load_datasets(str(config.PUBLISHED_DIR))
# 서울판이 가장 앞, 숨길 데이터셋은 뺀다. 전국판 결과만 있는 폴더면 보여 줄 것이 없으므로 이유를 알리고 멈춘다.
# 전국판은 FINER 후보 중 판정을 통과한 첫 데이터셋 하나만 보여 준다(ui/national_map.py).
# 같은 지역을 여러 단위로 보여 주면 헷갈리므로 나머지(시군구판, 밀려난 후보, 불통과 후보)는 내린다.
hidden = set(HIDDEN)
for base, candidates in FINER.items():
    shown = finer_dataset(base, datasets)
    hidden |= {n for n in (base, *candidates) if n != shown}
names = sorted((n for n in datasets if n not in hidden),
               key=lambda n: list(LABELS).index(n) if n in LABELS else 9)
if not names:
    st.error("화면에 보여 줄 서울판 결과가 없습니다. `python -m experiments.make_all --only seoul`로 만드세요.")
    st.stop()

# 데이터 선택은 옆 칸으로 옮겨 본문은 읽는 데 집중하게 한다. 옆 칸에는 서비스 이름 띠와 데이터 고르기만 둔다
# (결과 만든 날은 성적표 아래와 출처·한계 섹션에 있다)
# 바로가기 목록. 첫 화면 카드와 옆 칸 목록이 같이 쓴다: (이름, 앵커 id, 카드에 쓰는 한 줄 설명)
NAV_ITEMS = [
    ("성적표", "scorecard", "과거 예보가 얼마나 맞았는지"),
    ("지도", "map", "'주의' 상권이 몰린 곳을 한눈에"),
    ("예보 표", "forecast", "업종별 위험 순위 상위 15곳"),
    ("질문하기", "ask", "동네와 업종을 넣으면 Gemini가 쉽게 풀어 줘요"),
    ("후보지 비교", "compare", "같은 업종, 동네 2~3곳 나란히"),
    ("출처·한계", "about", "데이터 출처와 이 예보로 모르는 것"),
]

# 옆 칸: 머리 띠(로고·이름·예보 연도 배지) → 데이터 고르기 → 바로가기 목록 → 예보 단계 안내
head_slot = st.sidebar.empty()  # 머리 띠의 예보 연도는 데이터를 고른 뒤에 알 수 있어 자리만 먼저 잡는다
with st.sidebar:
    if len(names) > 1:
        # 누르면 목록이 펼쳐지는 고르기 칸(드롭다운)
        choice = st.selectbox("데이터", names, format_func=lambda n: LABELS.get(n, n), key="dataset_choice")
    else:
        choice = names[0]
    # 다크 모드 스위치. 처음에는 꺼져 있어 지금 화면 그대로다
    dark = st.toggle("다크 모드", value=False, key="dark_mode")
    st.markdown(theme.sidebar_nav_html(NAV_ITEMS), unsafe_allow_html=True)
    st.markdown(theme.sidebar_levels_html(), unsafe_allow_html=True)
if dark:
    st.markdown(theme.DARK_CSS, unsafe_allow_html=True)
ds = datasets[choice]
base_year = int(ds.scores["base_year"].iloc[0]) if len(ds.scores) else None
head_slot.markdown(theme.sidebar_head_html(base_year), unsafe_allow_html=True)

# 가상 데이터 경고는 화면 맨 위에 둔다(AGENTS.md 화면 문구 규칙)
if ds.meta.get("source") == "synthetic":
    st.warning("실제 데이터가 없어 **가상 데이터**로 표시 중. 숫자에 의미 없음. "
               "`python -m experiments.make_all`로 실제 결과를 만들 것.")
# 데이터셋마다 알아야 할 한계를 맨 위에 밝힌다(전국판: 서울 통계와 폐업을 세는 방식이 다름)
if choice in theme.DATASET_NOTES:
    st.info(theme.DATASET_NOTES[choice])

# --- 머리 영역: 무엇을 하는 화면인지 → 핵심 숫자(결과 파일 값) → 예보 단계 읽는 법 → 바로가기 카드 ---
numbers = theme.key_numbers(ds.scores, ds.meta, base_year)
st.markdown(theme.masthead_html(LABELS.get(choice, choice), base_year, numbers), unsafe_allow_html=True)
st.markdown(theme.level_legend_html(), unsafe_allow_html=True)
st.markdown(
    theme.nav_html(NAV_ITEMS),
    unsafe_allow_html=True,
)

# 섹션마다 흰 카드(st.container의 key에 붙는 CSS 클래스 st-key-sycard-...로 꾸민다, ui/theme.py PAGE_CSS)

# --- 1. 성적표: 숨기지 않는다(AGENTS.md). 제목과 그래프는 ui/scorecard.py(#4, 이민준)가 그린다 ---
with st.container(key="sycard-scorecard"):
    st.markdown(theme.section_html(1, "", anchor="scorecard"), unsafe_allow_html=True)
    render_scorecard(ds)

# --- 2. 지도: 전국 지도에서 예보가 있는 지역(지금은 서울)을 골라 상권을 예보 단계 색으로 표시한다 ---
with st.container(key="sycard-map"):
    # 위의 데이터 선택과 상관없이 지역마다 정해진 데이터셋(ui/national_map.py의 REGIONS)을 쓴다
    st.markdown(theme.section_html(2, "지도: 어디에 '주의'가 몰려있는지 보아요",
                                   "지역과 업종을 고르면 상권 점 색이 예보 단계대로 바뀜",
                                   anchor="map"), unsafe_allow_html=True)
    map_regions = selectable_regions(datasets)
    # 안내 지도는 켜고 끌 수 있다(ui/theme.py SHOW_OVERVIEW_MAP)
    if theme.SHOW_OVERVIEW_MAP:
        st.plotly_chart(theme.chart_fig(render_national_overview(map_regions), dark), width="stretch",
                        theme=theme.chart_theme(dark))
        st.caption(no_forecast_notice(map_regions))
    if not map_regions:
        st.info("지도 데이터 준비 전. 좌표 파일(areas.csv) 필요")
    else:
        # 옆 칸에서 고른 데이터의 첫 지역을 기본으로 둔다(전국판을 고르면 지도도 서울 밖 지역부터 보여 준다).
        # key에 데이터 이름을 넣어, 데이터를 바꾸면 기본 지역도 다시 잡히게 한다.
        default_region = next((i for i, r in enumerate(map_regions) if r.dataset == choice), 0)
        # 지역과 업종 두 칸을 한 줄에 나란히 둔다
        map_region_col, map_industry_col = st.columns(2)
        map_region = map_region_col.selectbox("지도 지역", map_regions, index=default_region,
                                              format_func=lambda r: r.name, key=f"map_region_{choice}")
        map_ds = datasets[map_region.dataset]
        map_industry = map_industry_col.selectbox(
            "지도 업종",
            sorted(map_ds.scores["industry_name"].dropna().unique()),
            key=f"map_industry_{map_region.dataset}",
        )
        map_scores = map_ds.scores[map_ds.scores["industry_name"] == map_industry]
        map_df = map_scores.merge(map_ds.areas[["area_code", "lat", "lon"]], on="area_code", how="left")
        fig, n_dropped = render_area_map(
            map_df,
            industry_name=map_industry,
            region_name=map_region.name,
            center=(map_region.lat, map_region.lon),
            zoom=map_region.zoom,
        )
        if n_dropped > 0:
            st.caption(f"좌표 없는 상권 {n_dropped}곳은 지도에서 제외")
        st.plotly_chart(theme.chart_fig(fig, dark), width="stretch", theme=theme.chart_theme(dark))
        map_base_year = int(map_ds.scores["base_year"].iloc[0]) if len(map_ds.scores) else None
        st.caption(theme.source_text(map_region.dataset, map_base_year, extra=config.CAUTION_TEXT))

# --- 3. 다음 해 예보: 미리 계산된 값만 보여 준다. 점수(score) 숫자는 보여 주지 않는다 ---
with st.container(key="sycard-forecast"):
    scores = ds.scores
    target_text = f"{base_year + 1}년" if base_year is not None else "다음 해"
    st.markdown(theme.section_html(3, f"{target_text} 예보: 같은 업종 안에서 폐업이 몰릴 만한 곳은 어디일까요?",
                                   "업종을 고르면 그 업종 안 위험 순위 상위 15곳",
                                   anchor="forecast"), unsafe_allow_html=True)
    # 칸 하나뿐이라 화면 전체 폭으로 늘이지 않고 왼쪽 1/3에 둔다
    industry = st.columns([1, 2])[0].selectbox("업종", sorted(scores["industry_name"].dropna().unique()))

    # '주의' 예보 옆에는 지난 적중률과 무작위 기준을 함께 둔다(AGENTS.md 화면 문구 규칙)
    hit = ds.meta.get("caution_hit_rate", {})
    if hit:
        last_year = max(hit, key=int)
        last = hit[last_year]
        if last.get("hit_rate") is not None and last.get("base_rate") is not None:
            st.markdown(theme.caution_hit_html(int(last_year), last["hit_rate"], last["base_rate"]),
                        unsafe_allow_html=True)

    view = scores[scores["industry_name"] == industry].sort_values("rank_in_industry").head(15)
    # 다크 모드에서는 표를 st.table(HTML 표)로 그린다. st.dataframe은 캔버스에 그려 글자색을 바꿀 수 없어
    # 어두운 바탕에서 흰 표로 떠 버린다
    if dark:
        st.table(theme.forecast_table(view).hide(axis="index"))
    else:
        st.dataframe(theme.forecast_table(view), hide_index=True, width="stretch")
    st.caption(theme.source_text(choice, base_year, extra=config.CAUTION_TEXT))

# 검색 결과는 선택한 데이터셋의 예보 표에서 가져온다.
with st.container(key="sycard-ask"):

    st.markdown(theme.section_html(4, "궁금한 동네, 바로 답변해드릴게요", "지역과 업종을 넣어 물으면 위 예보 표에서 찾아서 보여드려요",
                                   anchor="ask"), unsafe_allow_html=True)
    with st.form(f"ask-{choice}"):
        question = st.text_input("지역과 업종을 포함한 질문", placeholder="마포구에서 치킨집 덜 위험한 곳 알려줘",
                                 max_chars=300)
        st.caption("질문 입력 후 Enter 또는 조회 버튼 · 최대 300자")
        submitted = st.form_submit_button("조회")
    answer_key = f"ask-result-{choice}"
    if submitted:
        try:
            st.session_state[answer_key] = extract(question, sorted(scores["industry_name"].dropna().unique()))
        except LLMError:
            st.session_state.pop(answer_key, None)
            st.warning("질문을 해석하지 못함. Gemini 연결과 키 설정 확인 필요")

    if answer_key in st.session_state:
        conditions = st.session_state[answer_key]
        if conditions is None:
            st.info("업종과 지역을 알려 주세요.")
        else:
            matches = search(scores, conditions)
            if matches.empty:
                st.info("선택한 데이터에 해당 지역·업종 예보 없음")
            else:
                ask_cols = {"area_name": "지역", "industry_name": "업종", "level": "예보 단계",
                            "rank_in_industry": "위험 순위", "n_in_industry": "같은 업종 지역 수"}
                ask_view = matches[list(ask_cols)]
                if dark:  # 다크 모드에서는 HTML 표(위 예보 표와 같은 이유)
                    st.table(ask_view.rename(columns=ask_cols).style.hide(axis="index"))
                else:
                    st.dataframe(ask_view, hide_index=True, column_config=ask_cols)
                st.caption(config.CAUTION_TEXT)

# --- 5. 후보지 비교(#9): 같은 업종 상권 2곳부터 3곳까지 나란히. 위 예보 표와 같은 데이터(ds)를 쓴다 ---
with st.container(key="sycard-compare"):
    st.markdown(theme.section_html(5, "후보지 비교: 같은 업종, 동네마다 얼마나 다를까요?",
                                   "업종 하나와 상권 2~3곳을 고르면 예보 단계, 순위, 폐업률 추이, 점포 수를 나란히 비교",
                                   anchor="compare"), unsafe_allow_html=True)
    cmp_industries = sorted(scores["industry_name"].dropna().unique())
    # 업종과 상권 고르기를 한 줄에 둔다(상권 칸은 여러 곳이 들어가므로 넓게)
    cmp_industry_col, cmp_areas_col = st.columns([1, 2])
    cmp_industry = cmp_industry_col.selectbox("비교 업종", cmp_industries,
                                              index=cmp_industries.index(compare.default_industry(cmp_industries)),
                                              key=f"compare_industry_{choice}")
    cmp_view = scores[scores["industry_name"] == cmp_industry]
    cmp_labels = compare.area_labels(cmp_view)
    cmp_codes = cmp_areas_col.multiselect(
        "비교할 상권 (2곳부터 3곳까지)", list(cmp_labels), default=compare.default_picks(cmp_view),
        format_func=lambda c: cmp_labels[c], max_selections=compare.MAX_PICKS,
        key=f"compare_areas_{choice}_{cmp_industry}",
    )
    if len(cmp_codes) < compare.MIN_PICKS:
        st.info("비교할 상권을 2곳 이상 고르세요.")
    else:
        # 고른 순서대로 칸을 놓는다
        picked = cmp_view.set_index("area_code").loc[cmp_codes].reset_index()
        trend = compare.close_rate_trend(picked, ds.history)
        st.markdown(compare.COMPARE_CSS, unsafe_allow_html=True)
        st.markdown(compare.summary_text(picked, cmp_labels))
        for col, (_, row) in zip(st.columns(len(picked)), picked.iterrows()):
            store_line = compare.store_text(*compare.store_change(row["area_code"], picked, ds.history))
            col.markdown(compare.card_html(row, cmp_labels[row["area_code"]], trend, store_line), unsafe_allow_html=True)
        st.plotly_chart(theme.chart_fig(compare.trend_figure(trend, cmp_labels, cmp_industry), dark), width="stretch",
                        theme=theme.chart_theme(dark))
        st.caption(theme.source_text(choice, base_year, extra=config.CAUTION_TEXT))

# --- 6. 출처·한계 안내(#19): 발표 질의응답용. 문구 원본은 docs/ABOUT.md(팀장), 옮긴 문구는 ui/about.py ---
with st.container(key="sycard-about"):
    # 결과 만든 날, 기준 연도, '주의' 적중률은 위 예보 표와 같은 데이터(ds)의 meta.json에서 읽는다
    st.markdown(theme.section_html(6, "출처와 한계",
                                   "데이터 출처, 예보 단계의 뜻, 지난 성적, 이 예보로 알 수 없는 것을 한곳에 정리했어요",
                                   anchor="about"), unsafe_allow_html=True)
    st.markdown(about.ABOUT_CSS, unsafe_allow_html=True)
    st.markdown(about.about_html(ds.meta), unsafe_allow_html=True)

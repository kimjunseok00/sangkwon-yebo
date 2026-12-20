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
from ui.national_map import FINER, NO_FORECAST_NOTICE, finer_dataset, render_national_overview, selectable_regions
from ui.scorecard import render_scorecard

LABELS = {"seoul": "서울판 (상권 단위)", "national": "전국판 (시군구 단위)", "national_dong": "전국판 (읍면동 단위)",
          "national_plus": "전국판 (읍면동 단위)", "synthetic": "가상 데이터"}
# 화면에서 숨기는 데이터셋. 12/14에는 전국판을 숨겼으나 12/20 팀장 결정으로 보여 준다(docs/EXPERIMENTS.md).
HIDDEN: set[str] = set()

# 이모지 아이콘은 쓰지 않는다(AGENTS.md 화면 스타일 규칙)
st.set_page_config(page_title="상권예보", layout="wide")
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

# 데이터 선택은 옆 칸으로 옮겨 본문은 읽는 데 집중하게 한다. 고를 것이 하나뿐이면 이름만 적는다
with st.sidebar:
    if len(names) > 1:
        choice = st.radio("데이터", names, format_func=lambda n: LABELS.get(n, n))
        st.caption("데이터를 바꾸면 성적표와 예보 표가 바뀝니다. 지도는 지역마다 정해진 데이터를 씁니다.")
    else:
        choice = names[0]
        st.caption(LABELS.get(choice, choice))
    st.caption(f"결과 만든 날: {theme.built_at_text(datasets[choice].meta.get('built_at'))}")
ds = datasets[choice]
base_year = int(ds.scores["base_year"].iloc[0]) if len(ds.scores) else None

# 가상 데이터 경고는 화면 맨 위에 둔다(AGENTS.md 화면 문구 규칙)
if ds.meta.get("source") == "synthetic":
    st.warning("실제 데이터가 없어 **가상 데이터**로 표시 중입니다. 숫자에 의미가 없습니다. "
               "`python -m experiments.make_all`로 실제 결과를 만드세요.")
# 데이터셋마다 알아야 할 한계를 맨 위에 밝힌다(전국판: 서울 통계와 폐업을 세는 방식이 다름)
if choice in theme.DATASET_NOTES:
    st.info(theme.DATASET_NOTES[choice])

# --- 머리 영역: 무엇을 하는 화면인지 → 기준 정보 → 예보 단계 읽는 법 → 바로가기 ---
st.markdown(theme.masthead_html(LABELS.get(choice, choice), base_year), unsafe_allow_html=True)
st.markdown(theme.level_legend_html(), unsafe_allow_html=True)
st.markdown(
    theme.nav_html([("성적표", "scorecard"), ("지도", "map"), ("예보 표", "forecast"), ("묻기", "ask"),
                    ("후보지 비교", "compare"), ("출처·한계", "about")]),
    unsafe_allow_html=True,
)

# --- 1. 성적표: 숨기지 않는다(AGENTS.md). 제목과 그래프는 ui/scorecard.py(#4, 이민준)가 그린다 ---
st.markdown(theme.section_html(1, "", anchor="scorecard"), unsafe_allow_html=True)
render_scorecard(ds)

# --- 2. 지도: 전국 지도에서 예보가 있는 지역(지금은 서울)을 골라 상권을 예보 단계 색으로 표시한다 ---
# 위의 데이터 선택과 상관없이 지역마다 정해진 데이터셋(ui/national_map.py의 REGIONS)을 쓴다
st.markdown(theme.section_html(2, "지도: 어디에 '주의'가 몰려 있나",
                               "지역을 고르고 업종을 바꾸면 상권 점의 색이 예보 단계대로 바뀝니다.",
                               anchor="map"), unsafe_allow_html=True)
map_regions = selectable_regions(datasets)
st.plotly_chart(render_national_overview(map_regions), width="stretch")
st.caption(NO_FORECAST_NOTICE)
if not map_regions:
    st.info("지도 데이터가 아직 준비되지 않았습니다. 좌표 파일(areas.csv)이 필요합니다.")
else:
    # 옆 칸에서 고른 데이터의 첫 지역을 기본으로 둔다(전국판을 고르면 지도도 서울 밖 지역부터 보여 준다).
    # key에 데이터 이름을 넣어, 데이터를 바꾸면 기본 지역도 다시 잡히게 한다.
    default_region = next((i for i, r in enumerate(map_regions) if r.dataset == choice), 0)
    map_region = st.selectbox("지도 지역", map_regions, index=default_region, format_func=lambda r: r.name,
                              key=f"map_region_{choice}")
    map_ds = datasets[map_region.dataset]
    map_industry = st.selectbox(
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
        st.caption(f"좌표가 없는 상권 {n_dropped}곳은 지도에서 제외했습니다.")
    st.plotly_chart(fig, width="stretch")
    map_base_year = int(map_ds.scores["base_year"].iloc[0]) if len(map_ds.scores) else None
    st.caption(theme.source_text(map_region.dataset, map_base_year, extra=config.CAUTION_TEXT))

# --- 3. 다음 해 예보: 미리 계산된 값만 보여 준다. 점수(score) 숫자는 보여 주지 않는다 ---
scores = ds.scores
target_text = f"{base_year + 1}년" if base_year is not None else "다음 해"
st.markdown(theme.section_html(3, f"{target_text} 예보: 같은 업종 안에서 폐업이 몰릴 가능성이 높은 곳",
                               "업종을 고르면 그 업종 안에서 순위가 높은 15곳을 보여 줍니다.",
                               anchor="forecast"), unsafe_allow_html=True)
industry = st.selectbox("업종", sorted(scores["industry_name"].dropna().unique()))

# '주의' 예보 옆에는 지난 적중률과 무작위 기준을 함께 둔다(AGENTS.md 화면 문구 규칙)
hit = ds.meta.get("caution_hit_rate", {})
if hit:
    last_year = max(hit, key=int)
    last = hit[last_year]
    if last.get("hit_rate") is not None and last.get("base_rate") is not None:
        st.markdown(theme.caution_hit_html(int(last_year), last["hit_rate"], last["base_rate"]),
                    unsafe_allow_html=True)

view = scores[scores["industry_name"] == industry].sort_values("rank_in_industry").head(15)
st.dataframe(theme.forecast_table(view), hide_index=True, width="stretch")
st.caption(theme.source_text(choice, base_year, extra=config.CAUTION_TEXT))

# 검색 결과는 선택한 데이터셋의 예보 표에서 가져온다.

st.markdown(theme.section_html(4, "자연어로 묻기", "지역과 업종을 넣어 물으면 위 예보 표에서 찾아 보여 줍니다.",
                               anchor="ask"), unsafe_allow_html=True)
with st.form(f"ask-{choice}"):
    question = st.text_input("지역과 업종을 포함한 질문", placeholder="마포구에서 치킨집 덜 위험한 곳 알려줘",
                             max_chars=300)
    submitted = st.form_submit_button("조회")
answer_key = f"ask-result-{choice}"
if submitted:
    try:
        st.session_state[answer_key] = extract(question, sorted(scores["industry_name"].dropna().unique()))
    except LLMError:
        st.session_state.pop(answer_key, None)
        st.warning("질문을 해석할 수 없습니다. Gemini 연결과 키 설정을 확인해 주세요.")

if answer_key in st.session_state:
    conditions = st.session_state[answer_key]
    if conditions is None:
        st.info("업종과 지역을 알려 주세요.")
    else:
        matches = search(scores, conditions)
        if matches.empty:
            st.info("선택한 데이터에 해당 지역·업종의 예보가 없습니다.")
        else:
            st.dataframe(
                matches[["area_name", "industry_name", "level", "rank_in_industry", "n_in_industry"]],
                hide_index=True,
                column_config={"area_name": "지역", "industry_name": "업종", "level": "예보 단계",
                               "rank_in_industry": "위험 순위", "n_in_industry": "같은 업종 지역 수"},
            )
            st.caption(config.CAUTION_TEXT)

# --- 5. 후보지 비교(#9): 같은 업종 상권 2곳부터 3곳까지 나란히. 위 예보 표와 같은 데이터(ds)를 쓴다 ---
st.markdown(theme.section_html(5, "후보지 비교: 같은 업종, 다른 동네",
                               "업종 하나와 상권 2곳 또는 3곳을 고르면 예보 단계, 순위, 폐업률 추이, 점포 수를 나란히 보여 줍니다.",
                               anchor="compare"), unsafe_allow_html=True)
cmp_industries = sorted(scores["industry_name"].dropna().unique())
cmp_industry = st.selectbox("비교 업종", cmp_industries, index=cmp_industries.index(compare.default_industry(cmp_industries)),
                            key=f"compare_industry_{choice}")
cmp_view = scores[scores["industry_name"] == cmp_industry]
cmp_labels = compare.area_labels(cmp_view)
cmp_codes = st.multiselect(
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
    st.plotly_chart(compare.trend_figure(trend, cmp_labels, cmp_industry), width="stretch")
    st.caption(theme.source_text(choice, base_year, extra=config.CAUTION_TEXT))

# --- 6. 출처·한계 안내(#19): 발표 질의응답용. 문구 원본은 docs/ABOUT.md(팀장), 옮긴 문구는 ui/about.py ---
# 결과 만든 날, 기준 연도, '주의' 적중률은 위 예보 표와 같은 데이터(ds)의 meta.json에서 읽는다
st.markdown(theme.section_html(6, "출처와 한계: 데이터는 어디서 왔고, 얼마나 맞나요",
                               "데이터 출처, 예보 단계의 뜻, 지난 성적, 이 예보로 알 수 없는 것을 한 곳에 모았습니다.",
                               anchor="about"), unsafe_allow_html=True)
st.markdown(about.ABOUT_CSS, unsafe_allow_html=True)
st.markdown(about.about_html(ds.meta), unsafe_allow_html=True)

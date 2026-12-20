"""데이터 출처·한계 안내 화면 (이슈 #19, 화면 틀 주초현 / 문구 팀장).

왜 따로 두나
  발표 질의응답에서 "데이터 어디서 났어요?", "얼마나 맞아요?"에 이 화면 하나로 답한다.
  문구 원본은 docs/ABOUT.md(팀장)이고 여기는 그 문구를 화면에 옮긴 것이다.
  문구를 고칠 때는 docs/ABOUT.md를 먼저 고친 뒤 여기로 옮긴다.
  tests/test_ui_about.py가 아래 문장이 docs/ABOUT.md에 그대로 있는지 확인하므로,
  한쪽만 고치면 테스트가 실패해 알려 준다.

다시 만들면 바뀌는 값(결과 만든 날, 예보 기준 연도, '주의' 적중률)은 문구에 박지 않고
meta.json(experiments/publish.py가 만든 값)에서 읽어 넣는다. 값이 없으면 임의 값 대신 '확인 중'/'기록 없음'.

모든 함수는 문자열만 돌려주므로 Streamlit 없이 테스트할 수 있다.
"""
from __future__ import annotations

from html import escape

from ui.map import LEVEL_ORDER
from ui.theme import built_at_text, level_chip

# --- docs/ABOUT.md에서 옮긴 문구 (<b>는 ABOUT.md의 **굵게**) ---

# 1. 이 예보는 무엇인가요
WHAT_LINES: list[str] = [
    "지역과 외식업종별로 <b>다음 해 폐업이 같은 업종의 다른 지역보다 많을 가능성</b>을 과거 통계로 예보합니다.",
    "과거 통계 기반 참고 정보이며, 개별 점포의 성패를 보장하지 않습니다.",
]

# 2. 데이터 출처
SOURCE_HEADER: list[str] = ["구분", "자료", "단위", "기간", "이용 조건"]
SOURCE_ROWS: list[list[str]] = [
    [
        "서울판",
        "서울열린데이터광장, 서울시 상권분석서비스(점포-상권, 추정매출-상권, 영역-상권)",
        "상권 × 외식업 10개 업종",
        "2021~2025년",
        "이용허락범위 제한 없음",
    ],
    [
        "전국판",
        "공공데이터포털, 행정안전부 지방행정 인허가 데이터(식품_일반음식점)",
        "시군구 × 외식업 10개 업종",
        "2019~2025년",
        "이용허락범위 제한 없음",
    ],
]
SOURCE_NOTE: str = (
    "두 출처는 폐업을 세는 방식이 달라, 서울에서 같은 업종의 폐업률 순위가 서로 "
    "맞지 않습니다(4장). 그래서 서울판과 전국판은 따로 학습하고 따로 채점했습니다."
)

# 3. 예보 단계
LEVEL_INTRO: str = "같은 업종 안에서 지역끼리 비교한 순위로 나눕니다. 점수 자체는 확률이 아니어서 보여 드리지 않습니다."
LEVEL_MEANINGS: dict[str, str] = {
    "평이": "같은 업종 지역 중 하위 50%",
    "관심": "50~75%",
    "주의": "상위 25% (다음 해 폐업률이 같은 업종 상위 25%일 가능성이 높은 편)",
}
RANDOM_NOTE: str = "(무작위로 골랐다면 약 25%)"

# 4. 얼마나 맞았나요 (성적표 요약)
TRACK_INTRO: list[str] = [
    "과거 연도로 돌아가 그 해까지의 자료만으로 예보한 뒤, 실제 다음 해 결과와 맞춰 보았습니다.",
    "비교 대상은 서울시 창업위험도처럼 <b>최근 3년 평균 폐업률로 줄 세우는 방식</b>과 "
    "<b>작년 폐업률로 줄 세우는 방식</b>입니다.",
]
TRACK_POINTS: list[str] = [
    "서울판: 시험한 3개 연도(2022·2023·2024년 말 예보) 모두 두 비교 방식보다 순위를 더 잘 맞혔습니다. "
    "위험 상위 10%로 고른 칸 중 실제로 다음 해 위험 칸이었던 비율은 38~49%로, 무작위(약 25%)의 1.5~2.0배였습니다.",
    "전국판: 시험한 3개 연도 모두 두 비교 방식보다 순위를 더 잘 맞혔습니다. 위험 상위 10%로 고른 칸 중 실제로 다음 해 위험 칸이었던 비율은 53~58%로, 무작위(약 25%)의 2.1~2.3배였습니다.",
    "서울 부분을 서울시 통계와 맞춰 보았더니 업종별 폐업률 순위가 맞지 않았습니다(순위 상관 -0.09, 미리 정한 기준 0.5 이상). 서울판으로 학습한 모델을 전국에 그대로 적용하면 3개 연도 중 1개만 비교 방식을 넘었습니다. 그래서 전국판은 전국 자료로만 학습합니다.",
    "성적이 낮은 해도 성적표에 그대로 둡니다.",
]

# 5. 한계
LIMITS: list[str] = [
    "<b>개별 점포를 예측하지 않습니다.</b> 지역 × 업종 칸의 평균적인 경향입니다.",
    "서울판은 서울시가 추정해 공개한 상권 단위 통계입니다. 서울시가 2021년 이후 자료만 제공해 학습 기간이 짧습니다.",
    "전국판은 시군구 단위라 상권보다 넓습니다. 같은 시군구 안의 동네 차이는 보이지 않습니다. 전국판 순위는 인허가 기록의 폐업을 기준으로 하며, 서울시 통계의 폐업과는 다르게 셉니다.",
    "순위를 맞히는 정도(AUC 0.62~0.67, 서울판)는 높지 않습니다. "
    "\"정확하다\"가 아니라 \"기존 공공 지표 방식보다 조금 더 잘 맞힌다\"는 뜻입니다.",
    "업종마다 맞히는 정도가 다릅니다. 제과점과 호프·간이주점은 상대적으로 잘 맞히지 못하고, "
    "한식음식점과 치킨전문점은 상대적으로 잘 맞힙니다.",
]

# 소제목. ABOUT.md의 장 번호를 그대로 둔다(출처의 "(4장)"이 가리키는 곳)
HEADINGS: list[str] = [
    "1. 이 예보는 무엇인가요",
    "2. 데이터 출처",
    "3. 예보 단계",
    "4. 얼마나 맞았나요 (성적표 요약)",
    "5. 한계",
]

# 휴대폰에서도 읽히게 넓은 화면은 두 칸, 좁은 화면은 한 칸. 글자색은 밝은·어두운 화면을 따라간다.
# 강조색은 단계 색(띠)만 쓰고, 표는 가는 회색 선만 둔다(AGENTS.md 화면 스타일 규칙)
ABOUT_CSS = """
<style>
.sy-about { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 40px; margin-top: 10px; }
@media (max-width: 860px) { .sy-about { grid-template-columns: 1fr; } }
.sy-about-block { min-width: 0; }
.sy-about-h { font-size: 17px; font-weight: 700; color: inherit; margin: 14px 0 6px; }
.sy-about p, .sy-about li { font-size: 15px; color: inherit; line-height: 1.6; margin: 0 0 6px; }
.sy-about ul { padding-left: 18px; margin: 0 0 6px; }
.sy-about-meta { font-size: 14px; opacity: 0.75; }
.sy-about-scroll { overflow-x: auto; margin: 4px 0 8px; }
.sy-about table { border-collapse: collapse; width: 100%; font-size: 14px; }
.sy-about th { text-align: left; font-weight: 700; color: inherit; opacity: 0.75;
  border-bottom: 1px solid rgba(128, 128, 128, 0.5); padding: 4px 10px 4px 0; white-space: nowrap; }
.sy-about td { vertical-align: top; color: inherit; border-bottom: 1px solid rgba(128, 128, 128, 0.25);
  padding: 6px 10px 6px 0; }
.sy-about .sy-chip { display: inline-block; padding: 1px 8px; font-weight: 700; white-space: nowrap; }
</style>
"""


def built_line(meta: dict) -> str:
    """'결과를 만든 날 … 예보 기준 연도 …' 한 줄. 값은 meta.json에서 읽고, 없으면 '확인 중'으로 둔다."""
    built = built_at_text(meta.get("built_at"))
    base_year = meta.get("base_year")
    if base_year is None:
        basis = "확인 중"
    else:
        basis = f"{int(base_year)}년 말 (→ {int(base_year) + 1}년 예보)"
    return f"결과를 만든 날: {built}, 예보 기준 연도: {basis}"


def hit_rate_text(meta: dict) -> str:
    """meta.json의 연도별 '주의' 적중률을 '2022년 말 예보 41%, …'처럼 쓴다.

    시험 연도마다 값이 다르므로 한 숫자로 줄이지 않고 모두 보여 준다(성적표를 숨기지 않는다).
    '주의' 칸이 없어 값이 없는 해는 빼고, 남는 해가 없으면 '기록 없음'.
    """
    parts = []
    for year, rec in sorted((meta.get("caution_hit_rate") or {}).items(), key=lambda kv: int(kv[0])):
        rate = rec.get("hit_rate") if isinstance(rec, dict) else None
        if rate is not None:
            parts.append(f"{int(year)}년 말 예보 {rate:.0%}")
    return ", ".join(parts) if parts else "기록 없음"


def _block(heading: str, body: str) -> str:
    return f'<div class="sy-about-block"><div class="sy-about-h">{escape(heading)}</div>{body}</div>'


def _bullets(items: list[str]) -> str:
    # 항목 문구는 위 상수(코드에 적힌 고정 문구)라서 <b>를 살리려고 escape하지 않는다
    return "<ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>"


def _table(header: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{escape(h)}</th>" for h in header)
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f'<div class="sy-about-scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def about_html(meta: dict) -> str:
    """출처·한계 안내 화면 본문 HTML. meta: 화면에 보이는 데이터셋의 meta.json."""
    what = "".join(f"<p>{line}</p>" for line in WHAT_LINES)

    sources = (
        _table(SOURCE_HEADER, [[escape(c) for c in row] for row in SOURCE_ROWS])
        + _bullets([escape(SOURCE_NOTE)])
        + f'<p class="sy-about-meta">{escape(built_line(meta))}</p>'
    )

    level_rows = [[level_chip(lv), escape(LEVEL_MEANINGS[lv])] for lv in LEVEL_ORDER]
    levels = (
        f"<p>{escape(LEVEL_INTRO)}</p>"
        + _table(["단계", "뜻"], level_rows)
        + _bullets([escape(f"'주의' 예보의 지난 적중률: {hit_rate_text(meta)} {RANDOM_NOTE}")])
    )

    track = "".join(f"<p>{line}</p>" for line in TRACK_INTRO) + _bullets([escape(p) for p in TRACK_POINTS])
    limits = _bullets(LIMITS)

    left = _block(HEADINGS[0], what) + _block(HEADINGS[1], sources) + _block(HEADINGS[2], levels)
    right = _block(HEADINGS[3], track) + _block(HEADINGS[4], limits)
    return f'<div class="sy-about"><div>{left}</div><div>{right}</div></div>'

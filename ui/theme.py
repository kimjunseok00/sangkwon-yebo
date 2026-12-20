"""화면 머리 영역과 공통 스타일. (이슈 #6 화면 다듬기, 주초현)

왜 따로 두나
  app.py는 화면 순서만 적고, 보기 좋게 만드는 HTML·CSS는 여기 모은다.
  모든 함수는 문자열만 돌려주므로 Streamlit 없이 테스트할 수 있다.

AGENTS.md '화면 스타일 규칙'을 그대로 따른다.
  - 서체 하나(Pretendard, 없으면 기본 산세리프)
  - 강조는 예보 단계 색 3개만, 나머지는 흑백·회색
  - 그라데이션, 그림자, 둥근 카드 나열, 이모지를 쓰지 않는다
  - 점수(score) 숫자는 보여 주지 않는다
"""
from __future__ import annotations

from datetime import datetime
from html import escape

import pandas as pd
from pandas.io.formats.style import Styler

from ui.map import LEVEL_COLORS, LEVEL_ORDER

INK = "#202124"  # 관심(노랑) 칸 위 글자. 나머지 글자색은 밝은 화면과 어두운 화면을 따라간다
# 화면 포인트 색. 단계 색(회색, 노랑, 주황)과 헷갈리지 않는 파랑 한 가지만 제목, 번호, 바로가기에 쓴다.
# 예보 단계나 위험을 나타내는 데는 쓰지 않는다. .streamlit/config.toml의 primaryColor와 같은 값
ACCENT = "#1D4ED8"
ACCENT_SOFT = "#F3F6FC"  # 머리 영역 바탕. 사이드바 바탕(secondaryBackgroundColor)과 같은 값

# 단계 색 위에 올릴 글자색. 노랑 위 흰 글자는 잘 안 읽혀서 관심만 검정
LEVEL_TEXT_COLORS: dict[str, str] = {"평이": "#FFFFFF", "관심": INK, "주의": "#FFFFFF"}

# 예보 단계 한 줄 정의. experiments/publish.py의 경계(같은 업종 안 하위 50% 평이, 50%부터 75%까지 관심, 상위 25% 주의)를 쉬운 말로 옮겼다
LEVEL_DESCRIPTIONS: dict[str, str] = {
    "평이": "같은 업종 안에서 폐업 위험이 낮은 쪽 절반",
    "관심": "같은 업종 안에서 위험 순위 상위 25%부터 50%까지",
    "주의": "같은 업종 안에서 폐업이 몰릴 가능성이 높은 상위 25%",
}

# 데이터셋 이름 → 표·지도 아래 출처 문구
SOURCES: dict[str, str] = {
    "seoul": "서울시 상권분석서비스",
    "national": "행정안전부 인허가 데이터",
    "national_dong": "행정안전부 인허가 데이터",
    "national_plus": "행정안전부 인허가 데이터(일반·휴게음식점, 제과점영업)",
    "synthetic": "가상 데이터(실제 자료 아님)",
}

# 데이터셋을 고르면 맨 위에 띄우는 한계 안내. 숨기지 않는다는 원칙(성적표와 같은 이유)으로 둔다.
# 전국판: 전국 자료 안의 과거 맞히기는 통과했지만, 서울 통계와는 폐업을 세는 방식이 달라
# 서울 교차 확인(#20 C3)이 불통과였다. 문구 원본은 docs/ABOUT.md 4장.
DATASET_NOTES: dict[str, str] = {
    "national": (
        "전국판은 행정안전부 인허가 데이터로 학습하고 채점한 시군구 단위 예보입니다. "
        "같은 서울 지역을 서울시 통계와 맞춰 보면 업종별 폐업률 순위가 맞지 않습니다(두 출처가 폐업을 다르게 셈). "
        "서울판과 숫자를 직접 비교하지 마세요."
    ),
    "national_dong": (
        "전국판(읍면동 단위)은 행정안전부 인허가 데이터로 학습하고 채점한 예보입니다. 주소의 법정동으로 나눴습니다. "
        "같은 서울 지역을 서울시 통계와 맞춰 보면 업종별 폐업률 순위가 맞지 않습니다(두 출처가 폐업을 다르게 셈). "
        "서울판과 숫자를 직접 비교하지 마세요."
    ),
    "national_plus": (
        "전국판(읍면동 단위)은 행정안전부 인허가 데이터(일반음식점·휴게음식점·제과점영업)로 학습하고 채점한 예보입니다. 주소의 법정동으로 나눴습니다. "
        "같은 서울 지역을 서울시 통계와 맞춰 보면 업종별 폐업률 순위가 맞지 않습니다(두 출처가 폐업을 다르게 셈). "
        "서울판과 숫자를 직접 비교하지 마세요."
    ),
}

# 서체는 Pretendard 하나. 웹 서체를 못 받아도 기본 산세리프로 뜬다
_FONT_URL = "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css"

PAGE_CSS = f"""
<style>
@import url('{_FONT_URL}');
html, body, [class*="st-"], .stMarkdown, .stDataFrame, button, input, select, textarea {{
  font-family: 'Pretendard', -apple-system, 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif;
}}
/* Streamlit 아이콘(사이드바 접기 버튼 등)은 아이콘 서체를 그대로 쓴다. 안 그러면 "keyboard_double..." 같은 글자로 보인다 */
[data-testid="stIconMaterial"], .material-symbols-rounded {{
  font-family: 'Material Symbols Rounded' !important;
}}
.block-container {{ padding-top: 2.2rem; max-width: 1180px; }}
#MainMenu, footer {{ visibility: hidden; }}
h2, h3 {{ letter-spacing: -0.01em; }}

/* 머리 영역: 신문 1면처럼 이름표 → 제목 → 한 줄 질문 → 굵은 선 */
.sy-mast {{ background: {ACCENT_SOFT}; border-top: 4px solid {ACCENT}; padding: 18px 22px 16px; margin-bottom: 22px; }}
.sy-eyebrow {{ font-size: 13px; font-weight: 700; color: {ACCENT}; letter-spacing: 0.08em; }}
.sy-title {{ font-size: 44px; font-weight: 800; color: inherit; line-height: 1.15; margin: 4px 0 6px; }}
.sy-lede {{ font-size: 18px; color: inherit; margin: 0; }}

/* 기준 정보 줄: 데이터 · 기준 · 예보 대상 */
.sy-facts {{ display: flex; flex-wrap: wrap; gap: 0; margin: 16px 0 0; font-size: 14px; }}
.sy-fact {{ padding: 0 16px; border-left: 1px solid rgba(128, 128, 128, 0.35); }}
.sy-fact:first-child {{ padding-left: 0; border-left: none; }}
.sy-fact b {{ display: block; font-size: 12px; font-weight: 500; color: inherit; opacity: 0.68; }}
.sy-fact span {{ font-size: 16px; font-weight: 700; color: inherit; }}

/* 예보 단계 띠: 기상특보처럼 단계 이름 + 색 띠 */
.sy-levels {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 0; margin-bottom: 10px; }}
.sy-level {{ border-top: 6px solid; padding: 8px 14px 0 0; }}
.sy-level + .sy-level {{ padding-left: 14px; }}
.sy-level-name {{ font-size: 16px; font-weight: 700; color: inherit; }}
.sy-level-desc {{ font-size: 13px; color: inherit; opacity: 0.68; line-height: 1.45; }}

/* 바로가기 */
.sy-nav {{ font-size: 14px; color: #5F6368; margin: 10px 0 4px; }}
.sy-nav a {{ color: {ACCENT}; font-weight: 600; text-decoration: none; border-bottom: 1px solid transparent; margin-right: 18px; }}
.sy-nav a:hover {{ border-bottom-color: {ACCENT}; }}

/* 섹션 구분 */
.sy-section {{ border-top: 1px solid rgba(128, 128, 128, 0.35); margin: 36px 0 6px; padding-top: 18px; }}
.sy-section-no {{ display: inline-block; font-size: 13px; font-weight: 700; color: {ACCENT}; letter-spacing: 0.08em; border-bottom: 2px solid {ACCENT}; padding-bottom: 2px; }}
.sy-section-title {{ font-size: 24px; font-weight: 700; color: inherit; margin: 6px 0 4px; }}
.sy-section-sub {{ font-size: 15px; color: inherit; opacity: 0.68; margin: 0; }}


/* '주의' 적중률 한 줄 */
.sy-hit {{ font-size: 15px; color: inherit; margin: 6px 0 10px; }}
.sy-hit .sy-chip {{ display: inline-block; padding: 1px 8px; margin-right: 6px; font-weight: 700; }}
</style>
"""


def built_at_text(built_at: str | None) -> str:
    """meta.json의 built_at(ISO 시각)을 '2026년 12월 18일'처럼 읽기 쉽게 바꾼다. 읽지 못하면 그대로 둔다."""
    if not built_at:
        return "기록 없음"
    try:
        t = datetime.fromisoformat(built_at)
    except ValueError:
        return built_at
    return f"{t.year}년 {t.month}월 {t.day}일"


def level_chip(level: str) -> str:
    """예보 단계 이름을 단계 색 바탕의 작은 띠로 만든다(HTML)."""
    bg = LEVEL_COLORS.get(level, LEVEL_COLORS["평이"])
    fg = LEVEL_TEXT_COLORS.get(level, "#FFFFFF")
    return f'<span class="sy-chip" style="background:{bg};color:{fg}">{escape(level)}</span>'


def masthead_html(dataset_label: str, base_year: int | None) -> str:
    """머리 영역 HTML: 이름표, 제목, 한 줄 질문, 기준 정보 줄.

    dataset_label: 화면 위에 보일 데이터 이름(예: '서울판 (상권 단위)').
    base_year: 예보에 쓴 마지막 연도. 없으면 기준 칸을 '확인 중'으로 둔다(0이나 임의 값으로 채우지 않는다).
    """
    if base_year is None:
        basis, target = "확인 중", "확인 중"
    else:
        basis, target = f"{base_year}년 말", f"{base_year + 1}년"
    facts = [("데이터", dataset_label), ("자료 기준", basis), ("예보 대상", target)]
    facts_html = "".join(
        f'<div class="sy-fact"><b>{escape(k)}</b><span>{escape(v)}</span></div>' for k, v in facts
    )
    return (
        '<div class="sy-mast">'
        '<div class="sy-eyebrow">과거 통계 기반 상권 예보</div>'
        '<div class="sy-title">상권예보</div>'
        '<p class="sy-lede">이 동네에 이 가게를 차리면, 내년에 버틸 수 있을까요? '
        "같은 업종 안에서 폐업이 몰릴 곳을 미리 알려 드리고, 그 예보가 얼마나 맞았는지도 함께 공개합니다.</p>"
        f'<div class="sy-facts">{facts_html}</div>'
        "</div>"
    )


def level_legend_html() -> str:
    """평이·관심·주의 세 단계를 색 띠와 한 줄 정의로 보여 준다(HTML)."""
    cells = "".join(
        f'<div class="sy-level" style="border-top-color:{LEVEL_COLORS[lv]}">'
        f'<div class="sy-level-name">{escape(lv)}</div>'
        f'<div class="sy-level-desc">{escape(LEVEL_DESCRIPTIONS[lv])}</div></div>'
        for lv in LEVEL_ORDER
    )
    return f'<div class="sy-levels">{cells}</div>'


def nav_html(items: list[tuple[str, str]]) -> str:
    """같은 화면 안 바로가기 줄. items: (보일 이름, 앵커 id) 목록."""
    links = "".join(f'<a href="#{escape(anchor)}">{escape(name)}</a>' for name, anchor in items)
    return f'<div class="sy-nav">바로가기 {links}</div>'


def section_html(number: int, title: str, subtitle: str = "", anchor: str = "") -> str:
    """번호가 붙은 섹션 머리(가는 선 + 번호 + 제목 + 한 줄 설명)."""
    anchor_attr = f' id="{escape(anchor)}"' if anchor else ""
    sub = f'<p class="sy-section-sub">{escape(subtitle)}</p>' if subtitle else ""
    return (
        f'<div class="sy-section"{anchor_attr}>'
        f'<div class="sy-section-no">{number:02d}</div>'
        f'<div class="sy-section-title">{escape(title)}</div>{sub}</div>'
    )


def source_text(dataset_name: str, base_year: int | None, extra: str = "") -> str:
    """표·그래프 아래에 다는 출처와 기준일 한 줄(일반 글자). st.caption으로 작게 보여 준다."""
    source = SOURCES.get(dataset_name, dataset_name)
    basis = f", {base_year}년 말 기준" if base_year is not None else ""
    tail = f" · {extra}" if extra else ""
    return f"자료: {source}{basis}{tail}"


def caution_hit_html(year: int, hit_rate: float, base_rate: float) -> str:
    """'주의' 예보 옆에 지난 적중률과 무작위 기준을 함께 쓴다(AGENTS.md 화면 문구 규칙)."""
    return (
        f'<div class="sy-hit">{level_chip("주의")}'
        f"지난 시험({year}년 예보)에서 '주의'로 예보한 곳 중 <b>{hit_rate:.0%}</b>가 실제로 다음 해 "
        f"같은 업종 상위 25%였습니다. 아무 곳이나 골랐다면 {base_rate:.0%}입니다.</div>"
    )


def forecast_table(view: pd.DataFrame) -> Styler:
    """예보 표를 화면용으로 바꾼다: 한국어 열 이름, 예보 단계 색 띠, 퍼센트 표시.

    입력: scores.csv에서 업종 하나로 거른 행(area_name, level, rank_in_industry, n_in_industry,
          base_year, close_rate, close_rate_3y, stores_avg).
    점수(score) 열은 넣지 않는다. 값이 없는 칸은 0이 아니라 '데이터 없음'으로 보여 준다.
    """
    year = int(view["base_year"].iloc[0]) if len(view) else None
    rate_col = f"{year}년 폐업률" if year is not None else "올해 폐업률"
    table = pd.DataFrame(
        {
            "지역": view["area_name"].to_numpy(),
            "예보 단계": view["level"].to_numpy(),
            "업종 내 순위": (
                view["rank_in_industry"].astype("Int64").astype(str)
                + " / "
                + view["n_in_industry"].astype("Int64").astype(str)
                + "곳"
            ).to_numpy(),
            rate_col: view["close_rate"].to_numpy(dtype=float),
            "3년 평균 폐업률": view["close_rate_3y"].to_numpy(dtype=float),
            "평균 점포 수": view["stores_avg"].to_numpy(dtype=float),
        }
    )

    def _band(level: object) -> str:
        if level not in LEVEL_COLORS:
            return ""
        return f"background-color: {LEVEL_COLORS[level]}; color: {LEVEL_TEXT_COLORS[level]}; font-weight: 700"

    return (
        table.style.map(_band, subset=["예보 단계"])
        .format({rate_col: "{:.1%}", "3년 평균 폐업률": "{:.1%}", "평균 점포 수": "{:,.0f}"},
                na_rep="데이터 없음")
    )

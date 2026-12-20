"""화면 머리 영역과 공통 스타일. (이슈 #6 화면 다듬기, 주초현)

왜 따로 두나
  app.py는 화면 순서만 적고, 보기 좋게 만드는 HTML·CSS는 여기 모은다.
  모든 함수는 문자열만 돌려주므로 Streamlit 없이 테스트할 수 있다.

AGENTS.md '화면 스타일 규칙'을 따르되, 12/20 주초현 결정으로 한 가지를 바꿨다.
  - 서체 하나(Pretendard, 없으면 기본 산세리프)
  - 강조는 예보 단계 색 3개(평이 초록, 관심 노랑, 주의 빨강)와 포인트 파랑 하나, 나머지는 흑백·회색
  - 그라데이션, 이모지를 쓰지 않는다. 아이콘은 단순한 선 아이콘(SVG)만 쓴다
  - 점수(score) 숫자는 보여 주지 않는다
  - [바뀐 점] 옅은 회청색 바탕 위에 흰 둥근 카드(옅은 그림자)로 섹션을 나눈다. 발표 화면을 정돈돼 보이게 하려는
    것으로, AGENTS.md의 "둥근 카드·그림자 금지"와 다르므로 팀장 확인이 필요하다
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from html import escape

import pandas as pd
from pandas.io.formats.style import Styler

from ui.map import LEVEL_COLORS, LEVEL_ORDER, MAP_STYLE, MAP_STYLE_DARK

# 서비스 이름. 이름을 바꿀 때는 여기 한 줄만 고치면 브라우저 탭 제목과 머리 영역 제목이 함께 바뀐다
APP_NAME = "상권예보"
APP_EYEBROW = "과거 통계 기반 상권 예보"
# 브라우저 탭 제목: "서비스 이름 - 한 줄 소개". 이름은 APP_NAME을 따라간다
PAGE_TITLE = f"{APP_NAME} - 과거 통계 기반 상권예보"

INK = "#202124"  # 관심(노랑) 칸 위 글자. 나머지 글자색은 밝은 화면과 어두운 화면을 따라간다
# 화면 포인트 색. 단계 색(초록, 노랑, 빨강)과 헷갈리지 않는 파랑 한 가지만 제목, 번호, 바로가기에 쓴다.
# 예보 단계나 위험을 나타내는 데는 쓰지 않는다. .streamlit/config.toml의 primaryColor와 같은 값
ACCENT = "#1D4ED8"
ACCENT_SOFT = "#F3F6FC"  # 입력 칸 바탕(secondaryBackgroundColor)과 같은 값
PAGE_BG = "#F2F5FA"  # 화면 전체 바탕: 옅은 회청색. 흰 카드가 떠 보이게 한다
NAVY = "#1E3A8A"  # 사이드바 머리 띠
SIDE_GRADIENT = f"linear-gradient(135deg, {NAVY} 0%, #2B4FC7 100%)"  # 사이드바 머리 띠: 남색에서 조금 밝은 파랑으로
# --- 화면 효과 켜고 끄기 (발표 중 문제가 생기면 여기서 False로 바꾸고 새로고침) ---
GRADIENT_TEXT = True  # 강조 글자 그라데이션: 첫 화면 질문의 "내년에 버틸 수 있을까요?", 섹션 제목의 콜론 앞 이름
FADE_UP = True  # 떠오르는 효과: 첫 화면은 열릴 때, 섹션 카드·단계 카드·바로가기 카드는 스크롤해 들어올 때
# 지도 섹션 맨 위 "전국 예보 지역" 안내 지도(시도마다 점 하나)와 그 아래 "옅은 점" 설명. False면 빼고
# 지역·업종을 고르는 상세 지도만 남는다. 남길지는 팀에서 정한다(12/20)
SHOW_OVERVIEW_MAP = True
SCROLL_SNAP = True  # 섹션 맞춤 스크롤: 스크롤을 멈추면 가까운 섹션 카드 맨 위에 맞춰 멈춘다(가까울 때만, proximity)

# 강조 글자 그라데이션: 포인트 파랑(ACCENT) → 하늘색. 보라는 섞지 않는다
HL_GRADIENT = f"linear-gradient(120deg, {ACCENT} 0%, #0EA5E9 100%)"
CARD_SHADOW = "0 1px 2px rgba(16, 24, 40, 0.05), 0 4px 14px rgba(16, 24, 40, 0.06)"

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
_NATIONAL_TAIL = (
    "같은 서울 지역을 서울시 통계와 맞춰 보면 업종별 폐업률 순위가 맞지 않음(두 출처가 폐업을 다르게 셈). "
    "서울판과 숫자를 직접 비교하지 말 것."
)
DATASET_NOTES: dict[str, str] = {
    "national": "전국판: 행정안전부 인허가 데이터로 학습·채점한 시군구 단위 예보. " + _NATIONAL_TAIL,
    "national_dong": (
        "전국판(읍면동 단위): 행정안전부 인허가 데이터로 학습·채점한 예보, 주소의 법정동 기준. " + _NATIONAL_TAIL
    ),
    "national_plus": (
        "전국판(읍면동 단위): 행정안전부 인허가 데이터(일반음식점·휴게음식점·제과점영업)로 학습·채점한 예보, "
        "주소의 법정동 기준. " + _NATIONAL_TAIL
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

/* 머리 영역: 신문 1면처럼 이름표 → 큰 제목 → 질문 한 줄 → 핵심 숫자 줄 */
.sy-mast {{ background: #FFFFFF; border-radius: 20px; box-shadow: {CARD_SHADOW}; padding: 38px 40px 32px;
  margin-bottom: 18px; text-align: center; }}
.sy-mast-icon {{ display: inline-block; margin-bottom: 10px; }}
.sy-eyebrow {{ font-size: 13px; font-weight: 700; color: {ACCENT}; letter-spacing: 0.08em; }}
.sy-eyebrow span {{ color: inherit; opacity: 0.6; font-weight: 600; letter-spacing: 0; }}
.sy-title {{ font-size: 60px; font-weight: 800; color: {INK}; line-height: 1.05; letter-spacing: 0.14em; margin: 8px 0 14px; }}
.sy-question {{ font-size: 24px; font-weight: 700; color: {INK}; line-height: 1.35; margin: 0 0 6px; letter-spacing: -0.01em; }}
.sy-lede {{ font-size: 16px; color: {INK}; opacity: 0.75; margin: 0; }}

/* 핵심 숫자 줄: 큰 숫자 + 짧은 설명. 결과 파일에 있는 값만 쓴다(key_numbers) */
.sy-stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 28px 0 0;
  text-align: left; }}
.sy-stat {{ background: {PAGE_BG}; border-radius: 14px; padding: 16px 18px 14px; }}
.sy-stat-label {{ font-size: 13px; font-weight: 600; color: {INK}; opacity: 0.65; }}
.sy-stat-value {{ font-size: 36px; font-weight: 800; color: {INK}; line-height: 1.15; letter-spacing: -0.02em; margin: 4px 0 2px; }}
.sy-stat-value small {{ font-size: 18px; font-weight: 700; margin-left: 2px; }}
.sy-stat-sub {{ font-size: 13px; color: {INK}; opacity: 0.65; line-height: 1.4; }}

/* 화면 바탕과 카드: 옅은 회청색 바탕 위에 흰 둥근 카드. 섹션은 st.container(key="sycard-...")로 감싼다 */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{ background: {PAGE_BG}; }}
[class*="st-key-sycard"] {{ background: #FFFFFF; border-radius: 20px; box-shadow: {CARD_SHADOW};
  padding: 26px 30px 24px; margin-bottom: 18px; }}
@media (max-width: 640px) {{
  [class*="st-key-sycard"] {{ padding: 18px 16px; }}
  .sy-mast {{ padding: 26px 18px 22px; }}
  .sy-title {{ font-size: 44px; }}
  .sy-question {{ font-size: 20px; }}
}}

/* 사이드바: 흰 바탕, 맨 위 남색 띠에 서비스 이름 */
[data-testid="stSidebar"] {{ background: #FFFFFF; border-right: 1px solid rgba(16, 24, 40, 0.08); }}
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{ padding-top: 0; }}
.sy-side-head {{ background: {SIDE_GRADIENT}; color: #FFFFFF; margin: 0 -1.5rem 18px; padding: 22px 1.5rem 20px; }}
.sy-side-brand {{ display: flex; align-items: center; gap: 12px; }}
.sy-side-logo {{ background: #FFFFFF; border-radius: 12px; width: 44px; height: 44px; display: flex;
  align-items: center; justify-content: center; flex: none; }}
.sy-side-name {{ font-size: 21px; font-weight: 800; color: #FFFFFF; letter-spacing: 0.04em; line-height: 1.2; }}
.sy-side-sub {{ font-size: 13px; color: #FFFFFF; opacity: 0.8; margin-top: 1px; }}
.sy-side-badge {{ display: inline-block; margin-top: 14px; padding: 3px 10px; border-radius: 999px; font-size: 12px;
  font-weight: 700; color: #FFFFFF; background: rgba(255, 255, 255, 0.16); border: 1px solid rgba(255, 255, 255, 0.35); }}
.sy-side-badge::before {{ content: ""; display: inline-block; width: 7px; height: 7px; border-radius: 50%;
  background: #4ADE80; margin-right: 6px; vertical-align: 1px; }}

/* 사이드바 바로가기 목록: 아이콘 + 이름, 마우스를 올리면 옅은 파랑 */
.sy-side-label {{ font-size: 12px; font-weight: 700; letter-spacing: 0.06em; color: {INK}; opacity: 0.55; margin: 18px 0 6px; }}
a.sy-side-link {{ display: flex; align-items: center; gap: 10px; padding: 8px 10px; border-radius: 10px;
  color: {INK} !important; text-decoration: none !important; font-size: 15px; font-weight: 600; }}
a.sy-side-link:hover {{ background: #EEF3FF; color: {ACCENT} !important; }}
a.sy-side-link svg {{ color: {ACCENT}; width: 20px; height: 20px; flex: none; }}

/* 사이드바 예보 단계 안내 카드 */
.sy-side-levels {{ background: {PAGE_BG}; border-radius: 14px; padding: 12px 14px; margin-top: 6px; }}
.sy-side-level {{ display: flex; gap: 10px; align-items: flex-start; padding: 5px 0; }}
.sy-side-dot {{ width: 10px; height: 10px; border-radius: 50%; flex: none; margin-top: 5px; }}
.sy-side-level b {{ font-size: 14px; color: {INK}; }}
.sy-side-level span {{ display: block; font-size: 12px; color: {INK}; opacity: 0.62; line-height: 1.4; }}
/* 데이터 고르기(드롭다운): 이름표는 작은 회색 글자로 */
[data-testid="stSidebar"] [data-testid="stSelectbox"] > label p {{ font-size: 12px; font-weight: 700; letter-spacing: 0.06em;
  color: {INK}; opacity: 0.55; }}

/* 오른쪽 위 "Deploy" 버튼: .streamlit/config.toml의 toolbarMode = "minimal"로 숨기고, 버전에 따라 남으면 여기서 한 번 더 숨긴다 */
[data-testid="stAppDeployButton"] {{ display: none; }}

/* 질문 칸 아래 Streamlit 영어 안내("Press Enter to submit form", 글자 수)는 숨기고 한국어 안내를 따로 단다 */
[data-testid="InputInstructions"] {{ display: none; }}

/* 예보 단계 세 칸: 흰 카드 위쪽에 단계 색 띠 + 단계 이름 + 한 줄 뜻 */
.sy-levels {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 18px; }}
.sy-level {{ background: #FFFFFF; border-radius: 16px; box-shadow: {CARD_SHADOW}; border-top: 6px solid; padding: 14px 18px 14px; }}
.sy-level-name {{ font-size: 17px; font-weight: 800; color: {INK}; }}
.sy-level-desc {{ font-size: 13px; color: {INK}; opacity: 0.68; line-height: 1.45; margin-top: 2px; }}

/* 바로가기 카드: 아이콘 + 제목 + 회색 한 줄. 누르면 그 섹션으로 내려간다 */
.sy-nav-label {{ font-size: 13px; font-weight: 700; color: {INK}; opacity: 0.6; margin: 4px 0 10px; text-align: center; }}
.sy-entries {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; margin-bottom: 26px; }}
a.sy-entry {{ display: block; background: #FFFFFF; border-radius: 16px; box-shadow: {CARD_SHADOW};
  padding: 18px 20px 16px; text-decoration: none !important; border: 1px solid transparent; }}
a.sy-entry:hover {{ border-color: {ACCENT}; }}
.sy-entry-icon {{ color: {ACCENT}; line-height: 0; margin-bottom: 10px; }}
.sy-entry-title {{ font-size: 16px; font-weight: 800; color: {INK}; }}
.sy-entry-desc {{ font-size: 13px; color: {INK}; opacity: 0.6; margin-top: 2px; }}

/* 섹션 머리(카드 안 맨 위) */
.sy-section {{ margin: 0 0 8px; padding-top: 0; scroll-margin-top: 70px; }}
.sy-section-no {{ display: inline-block; font-size: 13px; font-weight: 700; color: {ACCENT}; letter-spacing: 0.08em; border-bottom: 2px solid {ACCENT}; padding-bottom: 2px; }}
.sy-section-title {{ font-size: 26px; font-weight: 800; color: {INK}; letter-spacing: -0.01em; margin: 8px 0 4px; }}
.sy-section-sub {{ font-size: 15px; color: inherit; opacity: 0.68; margin: 0; }}


/* '주의' 적중률 한 줄 */
.sy-hit {{ font-size: 15px; color: inherit; margin: 6px 0 10px; }}
.sy-hit .sy-chip {{ display: inline-block; padding: 1px 8px; margin-right: 6px; font-weight: 700; }}
</style>
"""


# 효과별 CSS. 위 스위치가 True인 것만 PAGE_CSS 뒤에 붙는다
_GRADIENT_CSS = f"""
<style>
/* 강조 글자: 포인트 파랑에서 하늘색으로 이어지는 글자 색(글자 모양으로 잘라 씀) */
.sy-hl {{ background: {HL_GRADIENT}; -webkit-background-clip: text; background-clip: text; color: transparent;
  -webkit-text-fill-color: transparent; }}
</style>
"""

# 머리 영역은 열릴 때, 카드는 화면에 들어올 때 살짝 떠오른다(CSS만 씀, 자바스크립트 없음).
# animation-timeline을 모르는 브라우저와 '동작 줄이기' 설정에서는 효과 없이 그대로 보인다(크롬·엣지에서 동작)
_FADE_CSS = """
<style>
@keyframes sy-up { from { opacity: 0; transform: translateY(22px); } to { opacity: 1; transform: none; } }
@media (prefers-reduced-motion: no-preference) {
  .sy-mast { animation: sy-up 0.6s ease-out both; }
  @supports (animation-timeline: view()) {
    [class*="st-key-sycard"], .sy-level, a.sy-entry {
      animation: sy-up linear both; animation-timeline: view(); animation-range: entry 0% entry 30%;
    }
  }
}
</style>
"""

# 섹션 맞춤 스크롤. mandatory(반드시 맞춤)는 화면보다 긴 섹션(지도, 성적표) 중간을 건너뛰게 만들어 쓰지 않고,
# 섹션 맨 위 가까이에서 멈췄을 때만 맞추는 proximity를 쓴다. 지도 끌기·확대(지도 안 휠)와 표 안 스크롤은
# 그 요소가 휠을 먼저 받으므로 영향이 없다. Streamlit 버전마다 스크롤하는 칸이 달라 두 곳 모두에 건다
_SNAP_CSS = """
<style>
[data-testid="stMain"], [data-testid="stAppViewContainer"] { scroll-snap-type: y proximity; }
.sy-mast, [class*="st-key-sycard"] { scroll-snap-align: start; scroll-margin-top: 64px; }
</style>
"""

PAGE_CSS += (_GRADIENT_CSS if GRADIENT_TEXT else "") + (_FADE_CSS if FADE_UP else "") + (_SNAP_CSS if SCROLL_SNAP else "")


# --- 다크 모드 ---
# 사이드바의 "다크 모드" 스위치를 켜면 app.py가 DARK_CSS를 PAGE_CSS 뒤에 한 번 더 붙인다(나중 규칙이 이긴다).
# 그래프는 chart_fig()로 어두운 바탕용 글자색·선색을 입히고, 지도는 어둡게 누른 배경 지도로 바꾼다.
DARK_BG = "#0F1420"  # 화면 바탕
DARK_CARD = "#171D2B"  # 카드
DARK_RAISED = "#212A3B"  # 카드 안 칸(숫자 카드, 입력 칸)
DARK_TEXT = "#E6E9EF"
DARK_MUTED = "#A7B0C0"
DARK_LINE = "rgba(255, 255, 255, 0.14)"
LIGHT_FIELD_TEXT = "#1F2328"  # 다크 모드에서도 밝게 남는 입력 칸 안 글자색(밝은 모드 글자색과 같음)
DARK_ACCENT = "#60A5FA"  # 어두운 바탕에서 읽히는 밝은 파랑(포인트 색 자리)
DARK_HL_GRADIENT = f"linear-gradient(120deg, {DARK_ACCENT} 0%, #22D3EE 100%)"

DARK_CSS = f"""
<style>
/* 바탕과 카드 */
.stApp, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {{ background: {DARK_BG}; }}
[class*="st-key-sycard"], .sy-mast, .sy-level, a.sy-entry {{ background: {DARK_CARD}; box-shadow: 0 1px 2px rgba(0,0,0,0.4); }}
.sy-stat, .sy-side-levels {{ background: {DARK_RAISED}; }}

/* 글자: 본문, 제목, 이름표, 작은 설명 */
.stApp p, .stApp li, .stApp label, .stApp h1, .stApp h2, .stApp h3,
[data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"] p {{ color: {DARK_TEXT}; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: {DARK_MUTED} !important; }}
.sy-title, .sy-question, .sy-lede, .sy-stat-label, .sy-stat-value, .sy-stat-sub, .sy-level-name, .sy-level-desc,
.sy-entry-title, .sy-entry-desc, .sy-nav-label, .sy-section-title, .sy-side-label, .sy-side-level b, .sy-side-level span {{
  color: {DARK_TEXT}; }}
.sy-eyebrow, .sy-section-no, .sy-entry-icon {{ color: {DARK_ACCENT}; }}
.sy-section-no {{ border-bottom-color: {DARK_ACCENT}; }}
a.sy-entry:hover {{ border-color: {DARK_ACCENT}; }}

/* 사이드바 */
[data-testid="stSidebar"] {{ background: #121826; border-right-color: {DARK_LINE}; }}
a.sy-side-link {{ color: {DARK_TEXT} !important; }}
a.sy-side-link:hover {{ background: {DARK_RAISED}; color: {DARK_ACCENT} !important; }}
a.sy-side-link svg {{ color: {DARK_ACCENT}; }}
[data-testid="stSidebar"] [data-testid="stSelectbox"] > label p {{ color: {DARK_MUTED}; opacity: 1; }}

/* Streamlit 입력 칸(고르기 칸, 글 입력 칸)과 펼친 목록은 밝은 상자 그대로 두고, 안의 글자만 진하게 쓴다.
   다크 모드 글자색(밝은 색)이 상자 안까지 번져 흰 상자에 흰 글자가 되는 것을 막는다 */
[data-baseweb="select"] div, [data-baseweb="select"] span, [data-baseweb="select"] input,
[data-baseweb="input"] input, [data-baseweb="base-input"] input, [data-baseweb="textarea"] textarea {{
  color: {LIGHT_FIELD_TEXT} !important; -webkit-text-fill-color: {LIGHT_FIELD_TEXT} !important; }}
[data-baseweb="select"] svg {{ color: {LIGHT_FIELD_TEXT}; fill: {LIGHT_FIELD_TEXT}; }}
[data-baseweb="input"] input::placeholder, [data-baseweb="textarea"] textarea::placeholder {{
  color: #6B7280 !important; -webkit-text-fill-color: #6B7280 !important; }}
[data-baseweb="popover"] li, [data-baseweb="popover"] [role="option"], [data-baseweb="popover"] [role="option"] * {{
  color: {LIGHT_FIELD_TEXT} !important; }}
[data-baseweb="tag"] span {{ color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }}
.stButton button, [data-testid="stFormSubmitButton"] button {{ background: {DARK_RAISED}; color: {DARK_TEXT};
  border-color: {DARK_LINE}; }}
[data-testid="stForm"] {{ border-color: {DARK_LINE}; }}
[data-testid="stAlert"] p, [data-testid="stAlert"] li {{ color: {DARK_TEXT} !important; }}

/* 표(다크 모드에서는 st.table로 그린다): 머리줄과 칸 선 */
[data-testid="stTable"] table {{ color: {DARK_TEXT}; }}
[data-testid="stTable"] th {{ color: {DARK_MUTED}; border-color: {DARK_LINE}; background: transparent; }}
[data-testid="stTable"] td {{ border-color: {DARK_LINE}; }}
</style>
"""
# 강조 글자 그라데이션을 켜 둔 경우에만 어두운 바탕용 밝은 그라데이션으로 바꾼다
if GRADIENT_TEXT:
    DARK_CSS += (
        f"<style>.sy-hl {{ background: {DARK_HL_GRADIENT}; -webkit-background-clip: text; "
        "background-clip: text; }</style>\n"
    )


def chart_fig(fig, dark: bool):
    """그래프를 화면 모드에 맞춘다. 밝은 모드는 그대로 두고, 다크 모드면 바탕을 비우고 글자·선을 밝게,
    지도는 어둡게 누른 배경 지도로 바꾼다. 모델 파랑과 단계 색(초록·노랑·빨강)은 그대로 둔다."""
    if not dark:
        return fig
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font_color=DARK_TEXT, title_font_color=DARK_TEXT, legend_font_color=DARK_TEXT,
        hoverlabel={"bgcolor": DARK_RAISED, "font_color": DARK_TEXT},
    )
    fig.update_xaxes(gridcolor=DARK_LINE, linecolor=DARK_LINE, zerolinecolor=DARK_LINE)
    fig.update_yaxes(gridcolor=DARK_LINE, linecolor=DARK_LINE, zerolinecolor=DARK_LINE)
    style = fig.layout.map.style if fig.layout.map is not None else None
    if isinstance(style, dict) and style.get("id") == MAP_STYLE["id"]:
        fig.update_layout(map_style=MAP_STYLE_DARK)
    return fig


def chart_theme(dark: bool) -> str | None:
    """st.plotly_chart의 theme 인자. 다크 모드에서는 Streamlit 기본 꾸밈(밝은 화면용 글자색)을 끈다."""
    return None if dark else "streamlit"


# 화면의 날짜는 한국 시간으로 적는다. 서머타임이 없어 고정 +9시간으로 충분하고, tzdata 설치 여부와 상관없이 같다
KST = timezone(timedelta(hours=9), "KST")


def built_at_text(built_at: str | None) -> str:
    """meta.json의 built_at(ISO 시각)을 '2026년 12월 18일'처럼 읽기 쉽게 바꾼다. 읽지 못하면 그대로 둔다.

    시간대가 적힌 시각(예: '...+00:00')은 한국 시간으로 바꾼 날짜를 쓴다(UTC 오후 4시 이후는 한국에선 다음 날).
    시간대가 없는 시각은 적힌 날짜를 그대로 쓴다.
    """
    if not built_at:
        return "기록 없음"
    try:
        t = datetime.fromisoformat(built_at)
    except ValueError:
        return built_at
    if t.tzinfo is not None:
        t = t.astimezone(KST)
    return f"{t.year}년 {t.month}월 {t.day}일"


def level_chip(level: str) -> str:
    """예보 단계 이름을 단계 색 바탕의 작은 띠로 만든다(HTML)."""
    bg = LEVEL_COLORS.get(level, LEVEL_COLORS["평이"])
    fg = LEVEL_TEXT_COLORS.get(level, "#FFFFFF")
    return f'<span class="sy-chip" style="background:{bg};color:{fg}">{escape(level)}</span>'


def gate_sentence(meta: dict) -> str:
    """성적표 맨 위 한 줄: 과거 시험에서 기존 방식보다 잘 맞힌 해가 몇 번인지 쉬운 말로.

    meta.json의 gate_gain_per_year(해마다 모델 AUC - 두 비교 방식 중 나은 쪽)를 세어 만든다.
    기준(config.GATE_MIN_AUC_GAIN, 0.02) 이상 앞선 해만 '더 잘 맞힌 해'로 센다. 값이 없으면 빈 문자열.
    """
    from core import config

    gains = {int(y): g for y, g in (meta.get("gate_gain_per_year") or {}).items() if g is not None}
    if not gains:
        return ""
    years = sorted(gains)
    passed = sum(1 for g in gains.values() if g >= config.GATE_MIN_AUC_GAIN)
    span = f"{years[0]}~{years[-1]}년 말 예보" if len(years) > 1 else f"{years[0]}년 말 예보"
    count = f"{len(years)}번 모두" if passed == len(years) else f"{len(years)}번 중 {passed}번"
    return (
        f"지난 시험({span})을 돌아보면, {count} 작년 폐업률이나 최근 3년 평균만 보고 줄 세우는 방법보다 "
        "폐업이 몰릴 곳을 더 잘 골라냈어요."
    )


def key_numbers(scores: pd.DataFrame, meta: dict, base_year: int | None) -> list[tuple[str, str, str]]:
    """머리 영역 핵심 숫자 줄에 넣을 (이름, 값, 설명) 목록. 결과 파일(scores.csv, meta.json)에 있는 값만 쓴다.

    값이 없는 항목은 빼고, 임의 숫자로 채우지 않는다.
      - 예보한 지역 수와 업종 수: scores.csv
      - 과거 맞히기: meta.json gate_gain_per_year 중 기준(config.GATE_MIN_AUC_GAIN) 이상인 해의 수
      - '주의' 적중률: meta.json caution_hit_rate의 가장 최근 시험 연도
      - 예보 대상 연도: base_year + 1
    """
    from core import config  # 화면 스타일 모듈이 설정을 늘 읽을 필요는 없어 여기서만 읽는다

    out: list[tuple[str, str, str]] = []
    if len(scores):
        n_areas = scores["area_code"].nunique()
        n_ind = scores["industry_name"].dropna().nunique()
        out.append(("예보한 지역", f"{n_areas:,}<small>곳</small>", f"외식업 {n_ind}개 업종"))
    gains = meta.get("gate_gain_per_year") or {}
    if gains:
        passed = sum(1 for g in gains.values() if g is not None and g >= config.GATE_MIN_AUC_GAIN)
        out.append(("과거 맞히기", f"{passed}/{len(gains)}<small>년</small>", "기존 방식보다 순위를 더 잘 맞힌 해"))
    hits = {int(y): r for y, r in (meta.get("caution_hit_rate") or {}).items()
            if isinstance(r, dict) and r.get("hit_rate") is not None and r.get("base_rate") is not None}
    if hits:
        year = max(hits)
        out.append(("'주의' 적중률", f"{hits[year]['hit_rate']:.0%}",
                    f"{year}년 말 예보 · 아무 곳이나 골랐다면 {hits[year]['base_rate']:.0%}"))
    if base_year is None:
        out.append(("예보 대상", "확인 중", "기준 연도 정보 없음"))
    else:
        out.append(("예보 대상", f"{base_year + 1}<small>년</small>", f"{base_year}년 말 자료 기준"))
    return out


def masthead_html(dataset_label: str, base_year: int | None,
                  numbers: list[tuple[str, str, str]] | None = None) -> str:
    """머리 영역 HTML: 이름표(데이터 이름), 큰 제목, 질문 한 줄, 핵심 숫자 줄.

    dataset_label: 화면 위에 보일 데이터 이름(예: '서울판 (상권 단위)').
    base_year: 예보에 쓴 마지막 연도. 없으면 '확인 중'으로 둔다(0이나 임의 값으로 채우지 않는다).
    numbers: key_numbers()의 결과. 값 칸의 <small>(단위)만 HTML로 두고 나머지는 escape한다.
             넘기지 않으면 예보 대상 연도만 보여 준다.
    """
    if numbers is None:
        numbers = key_numbers(pd.DataFrame(), {}, base_year)
    stats = "".join(
        f'<div class="sy-stat"><div class="sy-stat-label">{escape(label)}</div>'
        f'<div class="sy-stat-value">{escape(value).replace("&lt;small&gt;", "<small>").replace("&lt;/small&gt;", "</small>")}</div>'
        f'<div class="sy-stat-sub">{escape(sub)}</div></div>'
        for label, value, sub in numbers
    )
    return (
        '<div class="sy-mast">'
        f'<div class="sy-mast-icon">{logo_svg()}</div>'
        f'<div class="sy-eyebrow">{escape(APP_EYEBROW)} <span>· {escape(dataset_label)}</span></div>'
        f'<div class="sy-title">{escape(APP_NAME)}</div>'
        '<p class="sy-question">이 동네에 이 가게를 차리면, <span class="sy-hl">내년에 버틸 수 있을까요?</span></p>'
        '<p class="sy-lede">같은 업종 안에서 폐업이 몰릴 만한 곳을 미리 짚고, '
        "그 예보가 과거에 얼마나 맞았는지도 같이 보여 드려요.</p>"
        f'<div class="sy-stats">{stats}</div>'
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


# 바로가기 카드에 쓰는 선 아이콘(24px, 선 굵기 2). 색은 글자색(currentColor = 포인트 파랑)을 따른다
_ICON_PATHS: dict[str, str] = {
    "scorecard": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "map": '<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "forecast": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 10v10"/>',
    "ask": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.5-4.5"/>',
    "compare": '<rect x="3" y="4" width="7" height="16" rx="1.5"/><rect x="14" y="4" width="7" height="16" rx="1.5"/>',
    "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
}


def _icon(name: str) -> str:
    path = _ICON_PATHS.get(name, _ICON_PATHS["about"])
    return (
        '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>'
    )


def logo_svg(size: int = 56) -> str:
    """머리 영역 로고: 단계 색 막대 세 개(평이 → 관심 → 주의). 브라우저 탭 아이콘(favicon)과 같은 모양."""
    bars = "".join(
        f'<rect x="{6 + i * 19}" y="{34 - i * 14}" width="14" height="{26 + i * 14}" rx="2" fill="{LEVEL_COLORS[lv]}"/>'
        for i, lv in enumerate(LEVEL_ORDER)
    )
    return f'<svg width="{size}" height="{size}" viewBox="0 0 64 64" aria-hidden="true">{bars}</svg>'


def nav_html(items: list[tuple[str, str, str]]) -> str:
    """같은 화면 안 바로가기 카드 묶음. items: (보일 이름, 앵커 id, 회색 한 줄 설명) 목록.

    설명 없이 (이름, 앵커) 두 칸만 넘겨도 된다. 아이콘은 앵커 id로 고른다(_ICON_PATHS).
    """
    cards = []
    for item in items:
        name, anchor = item[0], item[1]
        desc = item[2] if len(item) > 2 else ""
        desc_html = f'<div class="sy-entry-desc">{escape(desc)}</div>' if desc else ""
        cards.append(
            f'<a class="sy-entry" href="#{escape(anchor)}" target="_self">'
            f'<div class="sy-entry-icon">{_icon(anchor)}</div>'
            f'<div class="sy-entry-title">{escape(name)}</div>{desc_html}</a>'
        )
    return f'<div class="sy-nav-label">바로가기</div><div class="sy-entries">{"".join(cards)}</div>'


def sidebar_head_html(base_year: int | None = None) -> str:
    """사이드바 맨 위 남색 띠: 로고, 서비스 이름, 한 줄 소개, 예보 연도 배지.

    배지 연도는 결과 파일의 기준 연도 + 1. 기준 연도를 모르면 배지를 빼고 지어내지 않는다.
    """
    badge = f'<div class="sy-side-badge">{base_year + 1}년 예보</div>' if base_year is not None else ""
    return (
        '<div class="sy-side-head"><div class="sy-side-brand">'
        f'<div class="sy-side-logo">{logo_svg(30)}</div>'
        f'<div><div class="sy-side-name">{escape(APP_NAME)}</div>'
        f'<div class="sy-side-sub">{escape(APP_EYEBROW)}</div></div></div>{badge}</div>'
    )


def sidebar_nav_html(items: list[tuple]) -> str:
    """사이드바 바로가기 목록. items: nav_html과 같은 (이름, 앵커 id[, 설명]) 목록. 설명은 쓰지 않는다."""
    links = "".join(
        f'<a class="sy-side-link" href="#{escape(item[1])}" target="_self">{_icon(item[1])}{escape(item[0])}</a>'
        for item in items
    )
    return f'<div class="sy-side-label">바로가기</div>{links}'


def sidebar_levels_html() -> str:
    """사이드바 예보 단계 안내: 단계 색 점 + 이름 + 첫 화면과 같은 한 줄 뜻."""
    rows = "".join(
        f'<div class="sy-side-level"><div class="sy-side-dot" style="background:{LEVEL_COLORS[lv]}"></div>'
        f'<div><b>{escape(lv)}</b><span>{escape(LEVEL_DESCRIPTIONS[lv])}</span></div></div>'
        for lv in LEVEL_ORDER
    )
    return f'<div class="sy-side-label">예보 단계</div><div class="sy-side-levels">{rows}</div>'


def highlight_label(title: str) -> str:
    """'지도: 어디에 …' 같은 제목에서 콜론 앞 이름('지도')만 그라데이션 글자로 감싼다(HTML). 콜론이 없으면 그대로."""
    head, sep, rest = title.partition(":")
    if not sep:
        return escape(title)
    return f'<span class="sy-hl">{escape(head)}</span>:{escape(rest)}'


def section_html(number: int, title: str, subtitle: str = "", anchor: str = "") -> str:
    """번호가 붙은 섹션 머리(가는 선 + 번호 + 제목 + 한 줄 설명)."""
    anchor_attr = f' id="{escape(anchor)}"' if anchor else ""
    sub = f'<p class="sy-section-sub">{escape(subtitle)}</p>' if subtitle else ""
    return (
        f'<div class="sy-section"{anchor_attr}>'
        f'<div class="sy-section-no">{number:02d}</div>'
        f'<div class="sy-section-title">{highlight_label(title)}</div>{sub}</div>'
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
        f"지난 시험({year}년 예보): '주의' 예보 중 <b>{hit_rate:.0%}</b>가 실제로 다음 해 "
        f"같은 업종 상위 25%. 아무 곳이나 골랐다면 {base_rate:.0%}.</div>"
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


def favicon():
    """브라우저 탭 아이콘. 단계 색 막대 세 개(평이 → 관심 → 주의)가 오른쪽으로 갈수록 높아지는 모양.

    아이콘을 따로 정하지 않으면 Streamlit 기본 아이콘(왕관)이 뜬다. 이모지는 쓰지 않으므로(AGENTS.md)
    그림 파일 없이 여기서 바로 그린다. Pillow는 Streamlit을 깔면 함께 깔린다.
    """
    from PIL import Image, ImageDraw

    size = 64
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    width, gap, left = 14, 5, 6
    for i, level in enumerate(LEVEL_ORDER):
        x0 = left + i * (width + gap)
        top = 34 - i * 14  # 막대 높이: 26, 40, 54
        draw.rectangle([x0, top, x0 + width, 60], fill=LEVEL_COLORS[level])
    return img

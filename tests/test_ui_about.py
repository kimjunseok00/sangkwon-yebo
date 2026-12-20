"""ui/about.py 테스트 (#19 데이터 출처·한계 안내 화면, 주초현).

화면 문구가 docs/ABOUT.md(문구 원본, 팀장)와 같은지, 다시 만들면 바뀌는 값을 meta.json에서 읽는지,
AGENTS.md 화면 규칙(금지어, 점수 숨김, 이모지 없음)을 지키는지, app.py에 실제로 붙었는지 확인한다.
"""
import re
from html import unescape

import pytest
from streamlit.testing.v1 import AppTest

from core import config
from ui import about
from ui.map import LEVEL_COLORS

ABOUT_MD = config.ROOT / "docs" / "ABOUT.md"
APP = config.ROOT / "app.py"

# 이모지 범위(기호·그림 문자). 화면에 이모지를 쓰지 않는다
_EMOJI = re.compile("[\U0001F300-\U0001FAFF\U00002600-\U000027BF]")

META = {
    "name": "seoul",
    "source": "real",
    "built_at": "2026-12-18T12:28:56+00:00",
    "base_year": 2025,
    "caution_hit_rate": {
        "2022": {"n_caution": 10, "hit_rate": 0.41, "base_rate": 0.25},
        "2024": {"n_caution": 10, "hit_rate": 0.49, "base_rate": 0.25},
        "2023": {"n_caution": 10, "hit_rate": 0.378, "base_rate": 0.25},
    },
}


def _plain(text: str) -> str:
    """HTML 태그·마크다운 굵게·코드 표시를 걷어 내고 띄어쓰기를 하나로 줄인다(문구 비교용)."""
    text = unescape(re.sub(r"<[^>]+>", "", text))
    text = text.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", text).strip()


def _about_md() -> str:
    return _plain(ABOUT_MD.read_text(encoding="utf-8"))


def _all_copied_lines() -> list[str]:
    lines = [*about.WHAT_LINES, about.SOURCE_NOTE, about.LEVEL_INTRO, about.RANDOM_NOTE,
             *about.TRACK_INTRO, *about.LIMITS, *about.HEADINGS]
    # 성적표 요약의 첫 항목은 ABOUT.md에서 두 줄로 나뉘어 있어 문장 단위로 확인한다
    for point in about.TRACK_POINTS:
        lines.extend(s if s.endswith(".") else s + "." for s in point.split(". "))
    for row in about.SOURCE_ROWS:
        lines.extend(row)
    lines.extend(about.SOURCE_HEADER)
    lines.extend(about.LEVEL_MEANINGS.values())
    return lines


@pytest.mark.parametrize("line", _all_copied_lines())
def test_copied_text_matches_about_md(line):
    """화면 문구는 docs/ABOUT.md에서 그대로 옮긴 것이다. ABOUT.md가 바뀌면 여기가 실패해 다시 옮기라고 알려 준다."""
    assert _plain(line) in _about_md()


def test_level_meanings_follow_level_order_and_colors():
    html = about.about_html(META)
    positions = [html.index(f">{lv}<") for lv in ["평이", "관심", "주의"]]
    assert positions == sorted(positions)
    for color in LEVEL_COLORS.values():
        assert color in html


def test_meta_values_are_filled_in():
    text = _plain(about.about_html(META))
    assert "결과를 만든 날: 2026년 12월 18일, 예보 기준 연도: 2025년 말 (→ 2026년 예보)" in text
    # 시험 연도 순서대로, 한 숫자로 줄이지 않고 모두 보여 준다
    assert "'주의' 예보의 지난 적중률: 2022년 말 예보 41%, 2023년 말 예보 38%, 2024년 말 예보 49% (무작위로 골랐다면 약 25%)" in text
    assert "{" not in text and "}" not in text


def test_missing_meta_never_invents_values():
    """meta.json에 값이 없으면 임의 날짜·연도·적중률 대신 '확인 중', '기록 없음'으로 둔다."""
    text = _plain(about.about_html({"caution_hit_rate": {"2024": {"hit_rate": None, "base_rate": 0.25}}}))
    assert "결과를 만든 날: 기록 없음, 예보 기준 연도: 확인 중" in text
    assert "'주의' 예보의 지난 적중률: 기록 없음" in text
    assert not re.search(r"20\d\d년 말 \(", text)


def test_follows_screen_rules():
    """AGENTS.md·ABOUT.md '옮길 때 지킬 것': 금지어 없음, 점수(0~1) 없음, 이모지·그라데이션·그림자 없음."""
    html = about.ABOUT_CSS + about.about_html(META)
    text = _plain(about.about_html(META))
    for word in ["경보", "위험 지역", "고위험", "AI 예측", "AI가 분석", "반드시", "망한다"]:
        assert word not in text
    # ABOUT.md에 적힌 평가 지표(AUC, 순위 상관, 기준값) 말고는 0~1 소수가 없다(점수를 보여 주지 않는다)
    rest = text
    for allowed in ["AUC 0.62~0.67", "상관 -0.09", "기준 0.5"]:
        rest = rest.replace(allowed, "")
    assert not re.search(r"\b0\.\d+\b", rest)
    assert not _EMOJI.search(html)
    assert "gradient" not in html and "box-shadow" not in html
    assert config.CAUTION_TEXT in text


def test_app_shows_about_section(tmp_path, monkeypatch):
    """app.py 맨 아래에 안내 화면이 붙고, 바로가기에서 그 자리로 갈 수 있다."""
    monkeypatch.setattr(config, "PUBLISHED_DIR", tmp_path / "empty")  # 가상 데이터로 띄운다
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception
    blocks = [m.value for m in at.main.markdown]  # 옆 칸(사이드바 머리 띠)은 빼고 본문만 본다
    assert any('href="#about"' in b and "출처·한계" in b for b in blocks)
    assert any('id="about"' in b for b in blocks)
    about_block = next(b for b in blocks if 'class="sy-about"' in b)
    assert "데이터 출처" in about_block and "한계" in about_block
    # 안내 화면이 마지막 섹션이다
    assert blocks.index(about_block) == len(blocks) - 1

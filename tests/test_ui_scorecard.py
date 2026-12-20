"""ui/scorecard.py 성적표 그래프 테스트 (화면 다듬기 12/20, 주초현).

Streamlit 없이 그래프(Figure)만 만들어 색과 제목·범례 배치를 확인한다.
"""

import pandas as pd

from ui.scorecard import _METHOD_COLORS, _metric_chart
from ui.theme import ACCENT


def _results() -> pd.DataFrame:
    rows = []
    for year in (2022, 2023, 2024):
        for method, auc in (("model", 0.66), ("baseline_last_year", 0.58), ("baseline_3y_avg", 0.60)):
            rows.append({"test_year": year, "method": method, "auc": auc, "precision_at_top": auc - 0.2})
    return pd.DataFrame(rows)


def test_model_bar_is_accent_blue_and_baselines_stay_gray():
    fig = _metric_chart(_results(), "precision_at_top", "상위 10% 경고 정밀도", percent=True)
    colors = {trace.name: trace.marker.color for trace in fig.data}
    assert colors["모델"] == ACCENT
    assert colors["작년 폐업률 기준선"] == _METHOD_COLORS["baseline_last_year"]
    assert colors["최근 3년 평균 기준선"] == _METHOD_COLORS["baseline_3y_avg"]
    for name in ("작년 폐업률 기준선", "최근 3년 평균 기준선"):
        assert colors[name] != ACCENT


def test_title_sits_above_legend_instead_of_beside_it():
    # 긴 제목("상위 10% 경고 정밀도")이 범례 첫 항목("모델")과 겹치지 않게
    # 제목은 그림 맨 위에, 범례는 그래프 영역 바로 위(여백 안)에 둔다
    fig = _metric_chart(_results(), "precision_at_top", "상위 10% 경고 정밀도", percent=True)
    assert fig.layout.title.text == "상위 10% 경고 정밀도"
    assert fig.layout.title.yanchor == "top" and fig.layout.title.y >= 0.95
    assert fig.layout.legend.yanchor == "bottom" and fig.layout.legend.y > 1
    assert fig.layout.margin.t >= 80  # 제목 한 줄 + 범례 한 줄이 들어갈 여백


def test_timemachine_source_uses_readable_names():
    """타임머신 아래 출처는 내부 이름(national_dong) 대신 사람이 읽는 이름."""
    from pathlib import Path
    from ui.theme import SOURCES
    code = (Path(__file__).resolve().parents[1] / "ui" / "scorecard.py").read_text(encoding="utf-8")
    assert "SOURCES.get(ds.name" in code
    assert SOURCES["national_dong"].startswith("행정안전부")


def test_auc_note_matches_target_definition():
    from ui.scorecard import AUC_NOTE
    assert AUC_NOTE.startswith("! AUC:")
    assert "같은 업종 폐업률 상위 25%" in AUC_NOTE and "0.5면 동전 던지기" in AUC_NOTE


def test_auc_chart_title_spells_out_full_name_and_axis_stays_short():
    fig = _metric_chart(_results(), "auc", "AUC", percent=False, full_title="AUC (Area Under the Curve)")
    assert fig.layout.title.text == "AUC (Area Under the Curve)"
    assert fig.layout.yaxis.title.text == "AUC"

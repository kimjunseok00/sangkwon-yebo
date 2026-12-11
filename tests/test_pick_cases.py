"""#7 타임머신 사례 선정이 규칙대로, 정답을 보지 않고 고르는지 확인한다."""

import pandas as pd

from experiments.pick_cases import pick_cases
from experiments.publish import history
from experiments.synthetic import make_panel
from features.build import build_dataset


def _hist():
    return history(build_dataset(make_panel(n_areas=30)))


def test_three_cases_from_latest_year_one_industry():
    h = _hist()
    cases = pick_cases(h)
    assert list(cases["case"]) == ["주의 1위", "관심 한가운데", "평이 맨 끝"]
    assert cases["base_year"].nunique() == 1 and cases["base_year"].iloc[0] == h["base_year"].max()
    assert cases["industry_code"].nunique() == 1
    assert list(cases["level"]) == ["주의", "관심", "평이"]
    assert cases["rank_in_industry"].iloc[0] == 1
    assert cases["rank_in_industry"].iloc[2] == cases["n_in_industry"].iloc[2]


def test_choice_does_not_depend_on_outcome():
    """정답 열을 바꿔도 같은 칸을 고른다(맞힌 사례만 고르는 일을 막는다)."""
    h = _hist()
    flipped = h.assign(actual_caution=1 - h["actual_caution"], next_close_rate=0.0)
    key = ["area_code", "industry_code", "base_year"]
    pd.testing.assert_frame_equal(pick_cases(h)[key], pick_cases(flipped)[key])

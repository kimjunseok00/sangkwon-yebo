import pandas as pd
import pytest

from core import llm
from engine.ask import Conditions, extract, search


@pytest.mark.parametrize("region,industry", [("부산", "한식"), ("서울", "없는 업종"), (None, "한식")])
def test_unsupported_conditions(monkeypatch, region, industry):
    monkeypatch.setattr(llm, "call_llm_json", lambda *a, **k: Conditions(region=region, industry=industry, order="low"))
    assert extract("서울에서 한식", ["한식"]) is None


def test_filter_and_sort_published_rows():
    data = pd.DataFrame({"area_name": ["서울 A", "서울 B", "서울 C", "부산 D"],
                         "industry_name": ["한식", "한식", "치킨", "한식"],
                         "rank_in_industry": [1, 3, 2, 4], "area_code": ["1", "2", "3", "4"]})
    for order, expected in [("low", ["2", "1"]), ("high", ["1", "2"])]:
        result = search(data, Conditions(region="서울", industry="한식", order=order))
        assert result.area_code.tolist() == expected
    assert search(data, Conditions(region=".*", industry="한식", order="low")).empty

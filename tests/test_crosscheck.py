"""#20 C3 교차 확인: 판정 문구와 원인 점검이 규칙대로 나오는지 확인한다."""

import pandas as pd

from experiments.crosscheck import C3_MIN_SPEARMAN, compare, diagnose, record_line, verdict
from ingest.localdata import SEOUL_CROSSWALK


def _frames(sign: int = 1):
    """서울판·전국판 연 단위 표(필요한 열만). sign=1이면 두 출처의 폐업률 순서가 같다."""
    rows_s, rows_n = [], []
    for i, (code, name) in enumerate(SEOUL_CROSSWALK.items()):
        for year in (2022, 2023, 2024):
            rate = 0.05 + 0.01 * i + 0.002 * (year - 2022)
            rows_s.append({"industry_name": name, "year": year, "close_sum": rate * 100, "stores_avg": 100})
            n_rate = rate if sign > 0 else 0.3 - rate
            rows_n.append({"area_name": "서울특별시 마포구", "industry_code": code, "year": year,
                           "close_sum": n_rate * 50, "stores_avg": 50})
    # 서울 밖 행과 대응표에 없는 업종은 비교에서 빠져야 한다
    rows_n.append({"area_name": "부산광역시 중구", "industry_code": "NL01", "year": 2022, "close_sum": 99, "stores_avg": 100})
    rows_n.append({"area_name": "서울특별시 마포구", "industry_code": "NL07", "year": 2022, "close_sum": 9, "stores_avg": 10})
    return pd.DataFrame(rows_s), pd.DataFrame(rows_n)


def test_same_order_passes():
    s, n = _frames(1)
    r = compare(s, n)
    assert r["n"] == len(SEOUL_CROSSWALK) * 3
    assert r["spearman"] > 0.99 and verdict(r["spearman"], r["n"]) == "통과"
    assert "| 통과 |" in record_line(r)


def test_reverse_order_fails():
    s, n = _frames(-1)
    r = compare(s, n)
    assert r["spearman"] < C3_MIN_SPEARMAN and verdict(r["spearman"], r["n"]) == "불통과"


def test_name_mismatch_is_reported_and_not_judged():
    """서울판 업종 이름이 대응표와 다르면 비교 점이 사라진다. 이때 '확인 불가'로 두고 원인을 알려 준다."""
    s, n = _frames(1)
    s["industry_name"] = s["industry_name"] + "X"
    r = compare(s, n)
    assert r["n"] == 0 and verdict(r["spearman"], r["n"]) == "확인 불가"
    assert any("서울판에 없는 대응 업종 이름" in note for note in diagnose(s, n))

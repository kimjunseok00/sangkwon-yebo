"""전국판 변환 테스트. 손으로 셀 수 있는 작은 가게 기록으로 분기 점포·개업·폐업 수를 확인한다."""

import pandas as pd
import pytest

from core.schemas import PANEL_REQUIRED
from features.build import build_dataset
from ingest.localdata import _area_name, clean_records, read_localdata, to_quarterly_panel


def _raw(rows):
    cols = ["개방자치단체코드", "업태구분명", "인허가일자", "폐업일자", "영업상태명", "소재지전체주소"]
    return pd.DataFrame(rows, columns=cols)


ADDR = "서울특별시 마포구 망원동 1-1"
RAW = _raw([
    # 2018년 개업, 계속 영업 → 2019Q1부터 점포 수에 들어가야 한다(2019년 이전 기록도 누적)
    ["3130000", "한식", "20180510", "", "영업/정상", ADDR],
    # 2019Q2 개업, 2019Q4 폐업
    ["3130000", "한식", "2019-04-02", "2019-11-30", "폐업", ADDR],
    # 2019Q1 개업, 2019Q1 폐업 (같은 분기)
    ["3130000", "한식", "20190105", "20190320", "폐업", ADDR],
    # 폐업인데 폐업일자 없음 → 계산에서 빼고 보고
    ["3130000", "한식", "20170101", "", "폐업", ADDR],
    # 미분류 업태(푸드트럭) → 빼고 보고
    ["3130000", "푸드트럭", "20190101", "", "영업/정상", ADDR],
    # 휴업은 영업 중으로 본다
    ["3130000", "중국식", "20190201", "", "휴업", ADDR],
])


def test_clean_records_reports_dropped_rows():
    records, report = clean_records(RAW.rename(columns={
        "개방자치단체코드": "authority_code", "업태구분명": "biz_type", "인허가일자": "open_date",
        "폐업일자": "close_date", "영업상태명": "status", "소재지전체주소": "address"}))
    assert report["rows"] == 6
    assert report["closed_without_date"] == 1
    assert report["unmapped_biz_type"] == 1
    assert report["kept"] == 4
    assert set(records["industry_code"]) == {"NL01", "NL02"}


@pytest.fixture()
def panel(tmp_path):
    path = tmp_path / "food.csv"
    RAW.to_csv(path, index=False, encoding="cp949")
    records, _ = clean_records(read_localdata(path))
    return to_quarterly_panel(records, first_year=2019, last_quarter=(2019, 4))


def test_panel_has_schema_columns(panel):
    assert list(panel.columns) == PANEL_REQUIRED
    assert panel["franchise_stores"].isna().all()  # 0으로 채우지 않는다
    assert (panel["area_type"] == "시군구").all()


def test_quarter_counts_by_hand(panel):
    k = panel[panel["industry_code"] == "NL01"].set_index("quarter")
    # Q1: 2018년 가게 + 같은 분기 개업·폐업 가게 = 2곳 영업, 개업 1, 폐업 1
    assert (k.loc[1, "stores"], k.loc[1, "open_stores"], k.loc[1, "close_stores"]) == (2, 1, 1)
    # Q2: 2018년 가게 + 4월 개업 가게 = 2곳, 개업 1, 폐업 0
    assert (k.loc[2, "stores"], k.loc[2, "open_stores"], k.loc[2, "close_stores"]) == (2, 1, 0)
    # Q3: 2곳, 사건 없음 → 0건(결측 아님)
    assert (k.loc[3, "stores"], k.loc[3, "open_stores"], k.loc[3, "close_stores"]) == (2, 0, 0)
    # Q4: 11월 폐업 가게도 그 분기에는 점포 수에 들어간다(서울시 정의와 같게)
    assert (k.loc[4, "stores"], k.loc[4, "open_stores"], k.loc[4, "close_stores"]) == (2, 0, 1)


def test_area_name_parsing():
    s = pd.Series(["서울특별시 마포구 망원동 1", "경기도 수원시 장안구 정자동 2", "경기도 가평군 가평읍 3", None])
    assert list(_area_name(s)) == ["서울특별시 마포구", "경기도 수원시 장안구", "경기도 가평군", ""]


def test_national_panel_runs_through_same_pipeline():
    """전국판 패널이 서울판과 같은 특징·정답 코드를 그대로 통과하는지(형식 호환 확인)."""
    rng = pd.Series(range(400))
    rows = []
    for i in rng:
        area = f"{3000000 + (i % 8) * 10000}"
        open_y = 2016 + i % 8
        closed = i % 3 == 0
        close_y = min(open_y + 1 + i % 4, 2025)
        rows.append([area, ["한식", "분식"][i % 2], f"{open_y}0{1 + i % 9}15",
                     f"{close_y}0{1 + i % 9}20" if closed else "", "폐업" if closed else "영업/정상",
                     f"서울특별시 가상{i % 8}구 어느동"])
    records, _ = clean_records(_raw(rows).rename(columns={
        "개방자치단체코드": "authority_code", "업태구분명": "biz_type", "인허가일자": "open_date",
        "폐업일자": "close_date", "영업상태명": "status", "소재지전체주소": "address"}))
    panel = to_quarterly_panel(records, last_quarter=(2025, 4))
    data = build_dataset(panel)
    assert data["year"].min() == 2019 and data["year"].max() == 2025
    assert data["risk_next"].notna().any()


def test_reads_public_data_portal_format(tmp_path):
    """공공데이터포털 파일 형식(지번주소·도로명주소, 소재지전체주소 없음)도 읽는다."""
    df = pd.DataFrame({
        "개방자치단체코드": ["3130000", "3130000"],
        "관리번호": ["a", "b"],
        "인허가일자": ["20190105", "20190210"],
        "영업상태명": ["영업/정상", "폐업"],
        "폐업일자": ["", "20200101"],
        "업태구분명": ["한식", "분식"],
        "지번주소": ["", "서울특별시 마포구 망원동 2"],
        "도로명주소": ["서울특별시 마포구 월드컵로 1", ""],
    })
    path = tmp_path / "portal.csv"
    df.to_csv(path, index=False, encoding="cp949")
    raw = read_localdata(path)
    assert list(raw["address"]) == ["서울특별시 마포구 월드컵로 1", "서울특별시 마포구 망원동 2"]
    records, report = clean_records(raw)
    assert report["kept"] == 2


def test_area_centroids_from_store_coordinates():
    """가게 좌표(EPSG:5174) 중앙값 → 위경도. 서울 시청 부근 좌표가 서울 위경도로 바뀌는지 확인."""
    from pyproj import Transformer

    from ingest.localdata import area_centroids

    # 서울 시청(약 37.566, 126.978)을 EPSG:5174로 바꾼 좌표 주변에 가게 3곳
    x0, y0 = Transformer.from_crs("EPSG:4326", "EPSG:5174", always_xy=True).transform(126.978, 37.566)
    records = pd.DataFrame({
        "authority_code": ["3000000"] * 3 + ["9999999"],
        "address": ["서울특별시 중구 태평로1가 1"] * 3 + ["바다 어딘가"],
        "x": [x0 - 10, x0, x0 + 10, 0.0],  # 마지막 가게는 좌표 없음(0) → 빠져야 함
        "y": [y0 - 10, y0, y0 + 10, 0.0],
    })
    out = area_centroids(records)
    assert list(out["area_code"]) == ["3000000"]
    assert abs(out["lat"].iloc[0] - 37.566) < 0.001 and abs(out["lon"].iloc[0] - 126.978) < 0.001
    assert out["area_name"].iloc[0] == "서울특별시 중구"


# --- 읍면동 단위(12/20) ---
from ingest.localdata import _dong_of, to_dong_units  # noqa: E402


@pytest.mark.parametrize("address, expected", [
    ("서울특별시 마포구 망원동 123-1", "망원동"),
    ("경기도 수원시 장안구 정자동 11", "정자동"),  # 시 아래 구가 있는 곳
    ("경기도 양평군 양평읍 양근리 1", "양평읍"),  # 리가 아니라 읍
    ("서울특별시 중구 을지로3가 5", "을지로3가"),
    ("세종특별자치시 조치원읍 원리 1", "조치원읍"),  # 시군구 토큰이 없는 곳
    ("부산광역시 해운대구 해운대로 100 (우동, 빌딩)", "우동"),  # 도로명주소는 괄호 속 법정동
    ("서울특별시 강남구 테헤란로 1", None),  # 동을 알 수 없음
    (None, None),
])
def test_dong_of(address, expected):
    assert _dong_of(address) == expected


def test_to_dong_units_keys_by_authority_and_dong_and_reports_drops():
    rec = pd.DataFrame({
        "authority_code": ["3000000", "3000000", "3100000", "3100000"],
        "address": ["서울특별시 종로구 청운동 1", "서울특별시 종로구 청운동 2",
                    "서울특별시 중구 청운동 1", "서울특별시 중구 세종대로 1"],
    })
    out, report = to_dong_units(rec)
    assert report == {"rows": 4, "no_dong": 1, "kept": 3}
    # 같은 동 이름이라도 자치단체가 다르면 다른 칸
    assert out["authority_code"].tolist() == ["3000000-청운동", "3000000-청운동", "3100000-청운동"]
    assert out["area_label"].tolist()[0] == "서울특별시 종로구 청운동"
    assert rec["authority_code"].iloc[0] == "3000000"  # 입력은 바꾸지 않는다

"""명령 하나로 서울판·전국판 결과를 만들고, 화면이 그 결과만 읽어 뜨는지 확인한다."""

import json

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from core import config
from core.published import load_all
from experiments.make_all import make_all
from experiments.synthetic import make_panel
from ingest.seoul import COLUMN_MAP_STORE

APP = config.ROOT / "app.py"


def _write_seoul_raw(raw_dir):
    """가상 패널을 서울시 원본 열 이름으로 되돌려 연도별 store_*.csv로 쓴다(실제 파일과 같은 길을 타게)."""
    panel = make_panel(n_areas=25)
    back = {v: k for k, v in COLUMN_MAP_STORE.items()}
    raw = panel[list(back)].rename(columns=back).astype(str)
    for year, part in raw.groupby(panel["year"]):
        part.to_csv(raw_dir / f"store_{year}.csv", index=False, encoding="cp949")
    # 영역-상권 파일(#6): 강남역 부근 TM 좌표(EPSG:5174) 주변에 상권마다 중심점 하나.
    # 파일 속 이름은 일부러 dataset과 다르게 둔다(make_all이 dataset 이름을 먼저 쓰는지 확인).
    codes = sorted(panel["area_code"].astype(str).unique())
    pd.DataFrame({
        "상권_코드": codes,
        "상권_코드_명": [f"파일이름{i}" for i in range(len(codes))],
        "엑스좌표_값": [202454 + i * 100 for i in range(len(codes))],
        "와이좌표_값": [444235 + i * 100 for i in range(len(codes))],
    }).to_csv(raw_dir / "area.csv", index=False, encoding="cp949")


def _write_national_raw(raw_dir, n=3000, seed=0):
    rng = np.random.default_rng(seed)
    open_d = pd.Timestamp("2012-01-01") + pd.to_timedelta(rng.integers(0, 5000, n), unit="D")
    close_d = open_d + pd.to_timedelta(rng.exponential(1500, n).astype(int), unit="D")
    closed = close_d < pd.Timestamp("2026-06-30")
    area = rng.integers(0, 8, n)
    pd.DataFrame({
        "개방자치단체코드": (3000000 + area * 10000).astype(str),
        "업태구분명": rng.choice(["한식", "분식", "기타"], n),
        "인허가일자": open_d.strftime("%Y%m%d"),
        "영업상태명": np.where(closed, "폐업", "영업/정상"),
        "폐업일자": np.where(closed, close_d.strftime("%Y%m%d"), ""),
        "지번주소": [f"경기도 가상{a}군 어느읍 1" for a in area],
        "도로명주소": "",
        # 경기도 어딘가(EPSG:5174 대략값) 주변 좌표. 지역마다 조금씩 다르게
        "좌표정보(X)": 200000 + area * 3000 + rng.normal(0, 200, n),
        "좌표정보(Y)": 520000 + area * 2000 + rng.normal(0, 200, n),
    }).to_csv(raw_dir / "localdata_food.csv", index=False, encoding="cp949")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    root = tmp_path_factory.mktemp("work")
    raw, processed = root / "raw", root / "processed"
    raw.mkdir()
    _write_seoul_raw(raw)
    _write_national_raw(raw)
    summary = make_all(raw, processed)
    return processed, summary


def test_both_datasets_published(built):
    processed, summary = built
    # 휴게음식점·제과점 파일이 없으면 national_plus는 건너뛴다
    assert set(summary) == {"seoul", "national", "national_dong", "national_plus"}
    assert "skipped" in summary["national_plus"]
    assert all(m["source"] == "real" for k, m in summary.items() if k != "national_plus")
    loaded = load_all(processed / "published")
    assert set(loaded) == {"seoul", "national", "national_dong"}
    meta = json.loads((processed / "published" / "national" / "meta.json").read_text(encoding="utf-8"))
    assert "gate_detail" in meta and "gate_gain_per_year" in meta and meta["has_areas"]
    national = loaded["national"]
    assert national.history is not None and len(national.areas) == 8
    assert national.areas["lat"].between(33, 39).all()


def test_national_dong_uses_dong_cells(built):
    """읍면동 단위 전국판: 칸 이름에 읍면동이 붙고, 단위가 '읍면동'이다(12/20)."""
    processed, _ = built
    dong = load_all(processed / "published")["national_dong"]
    assert (dong.scores["area_type"] == "읍면동").all()
    assert dong.scores["area_name"].str.endswith("어느읍").all()
    assert len(dong.areas) == 8


def test_national_plus_merges_rest_and_bakery_files(tmp_path):
    """휴게음식점·제과점영업 파일을 일반음식점과 합쳐 카페·제과·패스트푸드 칸을 늘린다(12/20)."""
    raw = tmp_path / "raw"
    raw.mkdir()
    _write_national_raw(raw, n=1500, seed=0)
    food = pd.read_csv(raw / "localdata_food.csv", encoding="cp949", dtype=str)
    rest = food.assign(업태구분명=np.where(np.arange(len(food)) % 2 == 0, "커피숍", "패스트푸드"))
    rest.to_csv(raw / "localdata_rest.csv", index=False, encoding="cp949")
    food.assign(업태구분명="").to_csv(raw / "localdata_bakery.csv", index=False, encoding="cp949")
    summary = make_all(raw, tmp_path / "processed", only=["national_plus"])
    assert summary["national_plus"]["source"] == "real"
    data = pd.read_csv(tmp_path / "processed" / "national_plus_dataset.csv")
    assert {"카페", "패스트푸드", "제과·디저트", "한식"} <= set(data["industry_name"])


def test_missing_source_is_skipped(tmp_path):
    (tmp_path / "raw").mkdir()
    summary = make_all(tmp_path / "raw", tmp_path / "processed")
    assert all("skipped" in v for v in summary.values())


def test_app_reads_published_files(built, monkeypatch):
    """화면이 실험을 다시 돌리지 않고 published/를 읽어 띄운다.

    처음에는 서울판, 전국판도 고를 수 있다(12/20). 전국판을 고르면 맨 위에 한계 안내가 뜬다.
    """
    processed, _ = built
    monkeypatch.setattr(config, "PUBLISHED_DIR", processed / "published")
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not at.exception
    assert not at.warning  # 실제 결과이므로 가상 데이터 경고가 없어야 한다
    assert not at.info  # 서울판에는 전국판 안내가 없다
    # 데이터 고르기는 옆 칸의 드롭다운(12/20 화면 다듬기)
    data_choice = at.sidebar.selectbox(key="dataset_choice")
    assert data_choice.value == "seoul"
    assert list(data_choice.options) == ["서울판 (상권 단위)", "전국판 (시군구 단위)"]
    assert any(config.CAUTION_TEXT in c.value for c in at.caption)

    at.sidebar.selectbox(key="dataset_choice").set_value("national").run()
    assert not at.exception
    assert at.info and "행정안전부 인허가 데이터" in at.info[0].value
    assert any("자료: 행정안전부 인허가 데이터" in c.value for c in at.caption)

    # 전국판을 고르면 지도도 전국판 지역(서울 밖)부터 보여 준다
    assert at.selectbox(key="map_region_national").value.dataset == "national"
    # 서울판으로 돌아가면 지도도 서울부터
    at.sidebar.selectbox(key="dataset_choice").set_value("seoul").run()
    assert not at.exception
    assert at.selectbox(key="map_region_seoul").value.dataset == "seoul"


def test_app_falls_back_to_synthetic(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PUBLISHED_DIR", tmp_path / "empty")
    at = AppTest.from_file(str(APP), default_timeout=120).run()
    assert not at.exception
    assert at.warning and "가상 데이터" in at.warning[0].value


def test_seoul_areas_published(built):
    """서울판도 지도 좌표(areas.csv)를 만든다(#6). 이름은 dataset 기준, n_points는 1."""
    processed, summary = built
    assert summary["seoul"]["has_areas"]
    seoul = load_all(processed / "published")["seoul"]
    assert len(seoul.areas) == 25
    assert seoul.areas["lat"].between(37.4, 37.7).all() and seoul.areas["lon"].between(126.7, 127.3).all()
    assert (seoul.areas["n_points"] == 1).all()
    assert seoul.areas["area_name"].str.startswith("가상상권").all()


def test_seoul_without_area_file_still_builds(tmp_path):
    """영역 파일이 없으면 지도 좌표만 빠지고 서울판은 그대로 만든다."""
    raw = tmp_path / "raw"
    raw.mkdir()
    _write_seoul_raw(raw)
    (raw / "area.csv").unlink()
    summary = make_all(raw, tmp_path / "processed", only=["seoul"])
    assert not summary["seoul"]["has_areas"]
    assert not (tmp_path / "processed" / "published" / "seoul" / "areas.csv").exists()

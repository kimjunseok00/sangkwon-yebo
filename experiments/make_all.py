"""명령 하나로 서울판·전국판의 dataset과 서비스용 결과(published/)를 모두 만든다.

  python -m experiments.make_all
  python -m experiments.make_all --only national      # 한쪽만

흐름 (원본 파일이 있는 쪽만 돈다. 없는 쪽은 건너뛰고 이유를 알려 준다)
  서울판: data/raw/store_*.csv (+ sales_*.csv) → dataset.csv          → published/seoul/
  전국판: data/raw/localdata_food.csv          → national_dataset.csv → published/national/

화면(app.py)과 API(api/)는 published/만 읽는다. 자동 갱신(#24)도 이 명령만 부르면 된다.
각 단계는 기존 모듈(ingest, features, experiments.publish)을 그대로 부른다. 새 계산은 없다.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from core import config
from experiments.publish import publish
from features.build import build_dataset


@dataclass
class Source:
    """원본 하나(서울판 또는 전국판)를 dataset으로 만드는 방법."""

    name: str
    dataset_file: str

    def find_inputs(self, raw_dir: Path) -> list[Path]:
        raise NotImplementedError

    def build(self, inputs: list[Path]) -> pd.DataFrame:
        raise NotImplementedError

    def areas(self) -> pd.DataFrame | None:
        """지도용 지역 좌표. build() 뒤에 부른다. 없으면 None."""
        return None


class SeoulSource(Source):
    #: 영역-상권 파일 이름(docs/DATA_SOURCES.md의 저장 이름). 없으면 지도만 빠지고 나머지는 만든다.
    AREA_FILE = "area.csv"

    def find_inputs(self, raw_dir: Path) -> list[Path]:
        return sorted(raw_dir.glob("store_*.csv"))

    def build(self, inputs: list[Path]) -> pd.DataFrame:
        from ingest.seoul import attach_sales, load_store_files

        panel = load_store_files(inputs)
        sales = sorted(inputs[0].parent.glob("sales_*.csv"))
        if sales:
            panel = attach_sales(panel, sales)
        data = build_dataset(panel)
        # areas()가 쓰도록 원본 폴더와 상권 이름을 기억해 둔다(build() 뒤에 부르는 약속).
        self._raw_dir = inputs[0].parent
        self._names = data[["area_code", "area_name"]].drop_duplicates("area_code")
        return data

    def areas(self) -> pd.DataFrame | None:
        """영역-상권 파일 → 상권 중심점(#6). 서울시가 상권마다 중심점 하나를 주므로 n_points는 1.

        전국판의 n_points는 '중심점을 계산한 가게 수'다. 서울판은 계산하지 않고 공식 중심점을 그대로 쓰므로
        1로 둔다(0이나 결측이 아니라 '점 하나'라는 뜻).
        상권 이름은 dataset의 이름을 먼저 쓴다. 화면이 scores와 합칠 때 이름이 어긋나지 않게 하려는 것이다.
        """
        raw_dir = getattr(self, "_raw_dir", None)
        if raw_dir is None:
            return None
        path = raw_dir / self.AREA_FILE
        if not path.exists():
            print(f"  [{self.name}] {path.name} 없음: 지도 좌표(areas.csv) 없이 만든다")
            return None
        from ingest.seoul import load_area_coords

        coords = load_area_coords(path)
        name_from_data = coords["area_code"].map(self._names.set_index("area_code")["area_name"])
        coords["area_name"] = name_from_data.fillna(coords["area_name"])
        coords["n_points"] = 1
        return coords.reset_index(drop=True)


@dataclass
class NationalSource(Source):
    #: 칸 단위. 'sigungu'(시군구, 기본) 또는 'dong'(읍면동, 12/20 추가)
    unit: str = "sigungu"
    #: 함께 쓸 추가 인허가 파일 종류(ingest.localdata.EXTRA_FILES의 키). 비어 있으면 일반음식점만.
    extras: tuple[str, ...] = ()

    def find_inputs(self, raw_dir: Path) -> list[Path]:
        """일반음식점 파일 + 추가 파일. 추가 파일을 쓰는 데이터셋은 추가 파일이 하나도 없으면 건너뛴다."""
        from ingest.localdata import EXTRA_FILES

        f = raw_dir / "localdata_food.csv"
        if not f.exists():
            return []
        extra = [raw_dir / EXTRA_FILES[k][0] for k in self.extras if (raw_dir / EXTRA_FILES[k][0]).exists()]
        if self.extras and not extra:
            return []
        return [f, *extra]

    def build(self, inputs: list[Path]) -> pd.DataFrame:
        from ingest.localdata import clean_records, read_localdata, to_quarterly_panel

        from ingest.localdata import area_centroids, to_dong_units

        from ingest.localdata import EXTRA_FILES

        records, report = clean_records(read_localdata(inputs[0]))
        print(f"  정리 보고(일반음식점): {report}")
        by_file = {spec[0]: spec for spec in EXTRA_FILES.values()}
        parts = [records]
        for path in inputs[1:]:
            _, imap, default = by_file[path.name]
            extra, extra_report = clean_records(read_localdata(path), imap, default)
            print(f"  정리 보고({path.name}): {extra_report}")
            parts.append(extra)
        records = pd.concat(parts, ignore_index=True)
        if self.unit == "dong":
            records, dong_report = to_dong_units(records)
            print(f"  읍면동 보고: {dong_report}")
        self._areas = area_centroids(records)
        return build_dataset(to_quarterly_panel(records))

    def areas(self) -> pd.DataFrame | None:
        return getattr(self, "_areas", None)


SOURCES: dict[str, Source] = {
    "seoul": SeoulSource("seoul", "dataset.csv"),
    "national": NationalSource("national", "national_dataset.csv"),
    # 읍면동 단위 전국판(12/20). 판정을 통과할 때만 화면에서 시군구 대신 쓴다(ui/national_map.py FINER).
    "national_dong": NationalSource("national_dong", "national_dong_dataset.csv", unit="dong"),
    # 읍면동 + 휴게음식점·제과점영업 파일(12/20). 판정을 통과할 때만 national_dong 대신 쓴다.
    "national_plus": NationalSource("national_plus", "national_plus_dataset.csv", unit="dong",
                                    extras=("rest", "bakery")),
}


def make_all(raw_dir: Path = config.RAW_DIR, processed_dir: Path = config.PROCESSED_DIR,
             only: list[str] | None = None) -> dict[str, dict]:
    """원본이 있는 데이터셋마다 dataset → published 를 만든다. 데이터셋 이름 → meta(또는 건너뛴 이유)."""
    summary: dict[str, dict] = {}
    for name, src in SOURCES.items():
        if only and name not in only:
            continue
        inputs = src.find_inputs(raw_dir)
        if not inputs:
            summary[name] = {"skipped": f"{raw_dir}에 원본 파일이 없음"}
            print(f"[{name}] 건너뜀: 원본 파일 없음")
            continue
        print(f"[{name}] 원본 {len(inputs)}개 → dataset")
        data = src.build(inputs)
        processed_dir.mkdir(parents=True, exist_ok=True)
        data.to_csv(processed_dir / src.dataset_file, index=False)
        meta = publish(data, processed_dir / "published", name, "real", areas=src.areas())
        print(f"[{name}] 완료: 칸 {meta['n_cells']:,}개, {meta['gate_detail']}")
        summary[name] = meta
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", nargs="+", choices=sorted(SOURCES))
    opts = parser.parse_args()
    summary = make_all(only=opts.only)
    if all("skipped" in v for v in summary.values()):
        raise SystemExit("만든 데이터셋이 없습니다. docs/DATA_SOURCES.md의 파일을 data/raw/에 넣으세요.")
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()

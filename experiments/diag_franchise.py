"""#20 C3 불통과 원인 점검(12/14, 판정 뒤 참고용). 판정은 바꾸지 않는다.

가설: 서울시 점포-상권 자료의 '점포_수'는 프랜차이즈를 뺀 수이고(점포_수 + 프랜차이즈_점포_수 = 유사_업종_점포_수),
'폐업_점포_수'는 프랜차이즈 폐업까지 센다면, 지금 서울판 폐업률(폐업 합 / 점포_수 평균)은
프랜차이즈가 많은 업종(치킨·패스트푸드)에서 부풀려진다.

1) 원본 파일의 폐업_률이 어느 분모(점포_수 / 유사_업종_점포_수)와 맞는지 본다.
2) 분모를 '점포 + 프랜차이즈'로 바꿨을 때 C3 순위 상관이 어떻게 되는지 본다(참고 값).

실행: python -m experiments.diag_franchise
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from experiments.crosscheck import C3_MIN_SPEARMAN, compare
from ingest.seoul import read_csv_any

# 원본 열(한글 / 2025 영문) → 이 점검에서 쓰는 이름
RAW_COLS = {
    "industry": ("서비스_업종_코드_명", "svc_induty_cd_nm"),
    "stores": ("점포_수", "stor_co"),
    "similar": ("유사_업종_점포_수", "similr_induty_stor_co"),
    "franchise": ("프랜차이즈_점포_수", "frc_stor_co"),
    "close": ("폐업_점포_수", "clsbiz_stor_co"),
    "close_rt": ("폐업_률", "clsbiz_rt"),
}
FOOD = ["한식음식점", "중식음식점", "일식음식점", "양식음식점", "분식전문점", "치킨전문점", "패스트푸드점"]


def _pick(df: pd.DataFrame) -> pd.DataFrame | None:
    out = {}
    for key, names in RAW_COLS.items():
        col = next((c for c in names if c in df.columns), None)
        if col is None:
            return None
        out[key] = df[col]
    out = pd.DataFrame(out)
    for c in ["stores", "similar", "franchise", "close", "close_rt"]:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    return out


def check_raw(raw_dir: Path) -> None:
    print("== 1) 원본 폐업_률의 분모 확인 ==")
    for p in sorted(raw_dir.glob("store_*.csv")):
        d = _pick(read_csv_any(p))
        if d is None:
            print(f"{p.name}: 필요한 열이 없어 건너뜀")
            continue
        d = d[(d["stores"] > 0) & d["close_rt"].notna()]
        ident = (d["stores"] + d["franchise"] == d["similar"]).mean()
        err_st = (d["close"] / d["stores"] * 100 - d["close_rt"]).abs().median()
        err_si = (d["close"] / d["similar"] * 100 - d["close_rt"]).abs().median()
        print(f"{p.name}: 행 {len(d):,} | 점포+프랜차이즈=유사업종 성립 비율 {ident:.3f} | "
              f"폐업_률과의 차이 중앙값: 점포_수 분모 {err_st:.2f}%p, 유사_업종 분모 {err_si:.2f}%p")
        food = d[d["industry"].isin(FOOD)]
        share = (food.groupby("industry")["franchise"].sum() / food.groupby("industry")["similar"].sum())
        print("  업종별 프랜차이즈 비중:", ", ".join(f"{k} {v:.0%}" for k, v in share.sort_values(ascending=False).items()))


def recompute_c3(seoul_csv: Path, national_csv: Path) -> None:
    print("\n== 2) 분모를 '점포 + 프랜차이즈'로 바꾼 C3 (참고 값, 판정 아님) ==")
    s = pd.read_csv(seoul_csv)
    n = pd.read_csv(national_csv)
    s2 = s.assign(stores_avg=s["stores_avg"] + s["franchise_avg"].fillna(0))
    r = compare(s2, n)
    print(r["table"].to_string(index=False))
    print(f"\n비교한 점 {r['n']}개, Spearman {r['spearman']:.3f} (기준 {C3_MIN_SPEARMAN}), Pearson {r['pearson']:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=Path("data/raw"))
    ap.add_argument("--seoul", type=Path, default=Path("data/processed/dataset.csv"))
    ap.add_argument("--national", type=Path, default=Path("data/processed/national_dataset.csv"))
    o = ap.parse_args()
    check_raw(o.raw)
    recompute_c3(o.seoul, o.national)


if __name__ == "__main__":
    main()

"""전국판 데이터를 믿어도 되는지 확인: 서울에서 두 출처의 폐업률이 같은 방향으로 움직이는가.

서울시 상권분석서비스(서울판)와 인허가 데이터(전국판)는 출처가 다르다.
서울만 떼어 '업종 × 연도'별 폐업률을 두 출처로 각각 계산하고 순위 상관을 본다.
상관이 높으면 '인허가로 계산한 폐업률이 공식 통계와 같은 것을 재고 있다'는 근거가 된다.
판정 기준은 docs/EXPERIMENTS.md의 '#20 전국판 판정'에 결과를 보기 전에 적어 둔다.

실행: python -m experiments.crosscheck --seoul data/processed/dataset.csv --national data/processed/national_dataset.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from ingest.localdata import SEOUL_CROSSWALK

# C3 통과 기준. docs/EXPERIMENTS.md '#20 전국판 판정'에 11/23(결과 보기 전) 적은 값이다. 결과를 본 뒤 바꾸지 않는다.
C3_MIN_SPEARMAN = 0.5


def citywide_close_rate(annual: pd.DataFrame, area_filter: pd.Series | None = None) -> pd.DataFrame:
    """칸별 연 단위 표 → 업종 × 연도 합계 폐업률(폐업 합 / 평균 점포 수 합)."""
    df = annual if area_filter is None else annual[area_filter]
    g = df.groupby(["industry_name", "year"], as_index=False)[["close_sum", "stores_avg"]].sum()
    g["close_rate"] = g["close_sum"] / g["stores_avg"]
    return g[["industry_name", "year", "close_rate"]]


def compare(seoul_annual: pd.DataFrame, national_annual: pd.DataFrame) -> dict:
    """서울판과 전국판(서울 부분)의 업종 × 연도 폐업률 순위 상관."""
    seoul = citywide_close_rate(seoul_annual)
    in_seoul = national_annual["area_name"].fillna("").str.startswith("서울")
    nat = national_annual[in_seoul].copy()
    # 전국판 업종 이름을 서울판 이름으로 바꾼다. 대응표에 없는 업종(호프·뷔페 등)은 비교에서 뺀다.
    code_to_seoul = nat["industry_code"].map(SEOUL_CROSSWALK)
    nat = nat[code_to_seoul.notna()].assign(industry_name=code_to_seoul[code_to_seoul.notna()])
    nat = citywide_close_rate(nat)

    both = seoul.merge(nat, on=["industry_name", "year"], suffixes=("_seoul", "_national"))
    if len(both) < 3:
        return {"n": len(both), "spearman": float("nan"), "pearson": float("nan"), "table": both}
    return {
        "n": len(both),
        "spearman": float(both["close_rate_seoul"].corr(both["close_rate_national"], method="spearman")),
        "pearson": float(both["close_rate_seoul"].corr(both["close_rate_national"])),
        "table": both,
    }


def diagnose(seoul_annual: pd.DataFrame, national_annual: pd.DataFrame) -> list[str]:
    """비교가 안 될 때 원인을 찾도록, 업종 이름 대응과 서울 행 수를 점검해 문장 목록으로 돌려준다.

    서울판 업종 이름이 SEOUL_CROSSWALK의 이름과 글자 하나만 달라도 비교 점이 0이 되므로 먼저 확인한다.
    """
    notes = []
    seoul_names = set(seoul_annual["industry_name"].dropna().unique())
    missing = sorted(set(SEOUL_CROSSWALK.values()) - seoul_names)
    if missing:
        notes.append(f"서울판에 없는 대응 업종 이름: {missing} (서울판 업종: {sorted(seoul_names)})")
    n_seoul_rows = int(national_annual["area_name"].fillna("").str.startswith("서울").sum())
    if n_seoul_rows == 0:
        notes.append("전국판에 area_name이 '서울'로 시작하는 행이 없음")
    return notes


def verdict(spearman: float, n: int) -> str:
    """C3 판정 문구. 비교 점이 3개 미만이면 상관을 낼 수 없으므로 '확인 불가'(EXPERIMENTS.md 규칙)."""
    if n < 3 or pd.isna(spearman):
        return "확인 불가"
    return "통과" if spearman >= C3_MIN_SPEARMAN else "불통과"


def record_line(r: dict) -> str:
    """EXPERIMENTS.md '판정 기록' 표의 C3 행에 그대로 붙일 한 줄."""
    t = r["table"]
    if r["n"] < 3:
        return f"| C3 | 비교 점 {r['n']}개(3개 미만) | {verdict(r['spearman'], r['n'])} |"
    years = f"{int(t['year'].min())}~{int(t['year'].max())}"
    return (f"| C3 | Spearman {r['spearman']:.3f} (기준 {C3_MIN_SPEARMAN}), Pearson {r['pearson']:.3f}. "
            f"비교 점 {r['n']}개 = 업종 {t['industry_name'].nunique()}개 × {years}년 | "
            f"{verdict(r['spearman'], r['n'])} |")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seoul", type=Path, required=True, help="서울판 dataset.csv")
    parser.add_argument("--national", type=Path, required=True, help="전국판 national_dataset.csv")
    opts = parser.parse_args()
    seoul, national = pd.read_csv(opts.seoul), pd.read_csv(opts.national)
    for note in diagnose(seoul, national):
        print("점검:", note)
    r = compare(seoul, national)
    print(r["table"].to_string(index=False))
    print(f"\n비교한 점 {r['n']}개, 순위 상관(Spearman) {r['spearman']:.3f}, 상관(Pearson) {r['pearson']:.3f}")
    print(f"C3 판정: {verdict(r['spearman'], r['n'])} (기준 Spearman >= {C3_MIN_SPEARMAN})")
    print("EXPERIMENTS.md 기록용:")
    print(record_line(r))


if __name__ == "__main__":
    main()

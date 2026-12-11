"""#7 타임머신 시연 사례를 '미리 정한 규칙'으로 고른다. 맞힌 사례만 골라 보여 주지 않기 위한 장치.

규칙(docs/EXPERIMENTS.md '타임머신 시연 사례 선정 규칙', 12/11 결과를 보기 전에 적음)
  1. 연도: history.csv에서 정답이 있는 가장 최근 예보 기준 연도(base_year)
  2. 업종: 그해 칸이 가장 많은 업종(같으면 업종 코드가 앞선 것)
  3. 그 업종 안에서 세 칸
     - 주의: 업종 내 순위 1위(가장 위험하다고 예보한 칸)
     - 관심: 백분위가 관심 구간 한가운데(0.625)에 가장 가까운 칸
     - 평이: 업종 내 순위 맨 끝(가장 덜 위험하다고 예보한 칸)
  결과(맞았는지)는 고른 뒤에 공개한다. 결과가 어떻든 이 세 칸을 그대로 쓴다.
  세 칸은 대표 사례가 아니므로, 화면·발표에서 그해 '주의' 적중률과 무작위 기준을 반드시 함께 보여 준다.

실행: python -m experiments.pick_cases --name seoul   (published/seoul/ 을 읽는다. 전국판은 --name national)
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from core import config
from core.published import load_dataset
from core.schemas import LEVELS

# 관심 구간(백분위 0.5~RISK_QUANTILE)의 한가운데. 구간 정의가 바뀌면 같이 따라가도록 config에서 계산한다.
MID_INTEREST = (0.5 + config.RISK_QUANTILE) / 2


def pick_cases(hist: pd.DataFrame) -> pd.DataFrame:
    """규칙대로 세 칸을 고른다. 고르는 데 정답 열(next_close_rate, actual_caution)은 쓰지 않는다."""
    done = hist.dropna(subset=["actual_caution"])
    if done.empty:
        raise ValueError("정답이 있는 예보가 없습니다. make_all로 history.csv를 먼저 만드세요.")
    year = int(done["base_year"].max())
    g = done[done["base_year"] == year]
    counts = g.groupby("industry_code").size().reset_index(name="n").sort_values(["n", "industry_code"],
                                                                                   ascending=[False, True])
    industry = counts["industry_code"].iloc[0]
    g = g[g["industry_code"] == industry]

    top = g.sort_values(["rank_in_industry", "area_code"]).iloc[[0]]
    bottom = g.sort_values(["rank_in_industry", "area_code"]).iloc[[-1]]
    mid = g.assign(_gap=(g["percentile"] - MID_INTEREST).abs()).sort_values(["_gap", "area_code"]).iloc[[0]]
    picked = pd.concat([top, mid.drop(columns="_gap"), bottom], ignore_index=True)
    picked.insert(0, "case", ["주의 1위", "관심 한가운데", "평이 맨 끝"])
    return picked


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="seoul", help="published/ 아래 데이터셋 이름(seoul 또는 national)")
    opts = parser.parse_args()
    ds = load_dataset(Path(config.PUBLISHED_DIR) / opts.name)
    if ds.history is None:
        raise SystemExit("history.csv가 없습니다. python -m experiments.make_all 을 먼저 실행하세요.")
    cases = pick_cases(ds.history)
    year = int(cases["base_year"].iloc[0])
    cols = ["case", "area_name", "industry_name", "level", "rank_in_industry", "n_in_industry",
            "close_rate", "next_close_rate", "actual_caution"]
    print(f"[{opts.name}] {year}년 말 예보 → {year + 1}년 실제 (업종: {cases['industry_name'].iloc[0]})")
    print(cases[cols].to_string(index=False))
    hit = ds.meta.get("caution_hit_rate", {}).get(str(year)) or {}
    if hit:
        print(f"\n그해 '{LEVELS[-1]}' 예보 적중률 {hit.get('hit_rate')} (무작위 기준 {hit.get('base_rate')}, "
              f"주의 칸 {hit.get('n_caution')}개). 세 사례와 함께 반드시 보여 준다.")


if __name__ == "__main__":
    main()

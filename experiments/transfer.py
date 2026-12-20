"""서울에서 학습한 모델로 전국 시군구를 예보하면 맞는가: 옮겨 적용하기(transfer) 실험.

왜 하나
  제품의 목적은 서울 데이터로 배운 패턴으로 전국을 예보하는 것이다(12/20 팀장).
  #20 C3는 '두 출처의 폐업률 수준·순위가 같은가'를 본 검사이고, 이 실험은
  '서울에서 배운 모델이 전국의 실제 다음 해 결과를 맞히는가'를 전국 정답으로 직접 채점한다.
  C3를 다시 판정하는 것이 아니다(C3 기록은 그대로 둔다).

어떻게 옮기나
  1. 공통 특징만 쓴다. 프랜차이즈 비율·점포당 매출은 인허가 데이터에 없으므로 뺀다.
     업종 평균 폐업률(industry_close_mean)은 출처마다 수준이 달라(서울판이 몇 배 높음) 뺀다.
  2. 값 대신 '같은 업종·같은 연도 안의 백분위(0~1)'로 바꿔 넣는다.
     서울은 상권, 전국은 시군구라 점포 수·폐업률 수준이 크게 달라 값 그대로는 옮길 수 없다.
     정답도 '업종 안 상위 25%'라는 상대 기준이므로 상대 위치로 맞추는 것이 일관된다.
  3. 분할은 backtest와 같다: 시험 연도 T에는 서울의 기준 연도 ≤ T-1 행으로 학습하고,
     전국의 기준 연도 T 행을 채점한다(미래 정보 누설 없음).
  4. 기준선(models/baselines.py)과 통과 판정(experiments.backtest.gate, core/config.py 값)은 그대로 쓴다.
     기준선은 전국 시험 행에서 계산한다.

실행: python -m experiments.transfer --seoul data/processed/dataset.csv --national data/processed/national_dataset.csv
       python -m experiments.transfer --synthetic   (가상 데이터로 코드 점검. 판정에 쓰지 않는다)
"""

from __future__ import annotations

import argparse

import pandas as pd

from core import config
from core.schemas import RESULT_COLUMNS, TARGET
from experiments.backtest import evaluate, gate, run_backtest, split
from models import model as model_mod
from models.baselines import BASELINES

# 두 출처에 모두 있고, 출처마다 수준이 달라도 백분위로 바꾸면 뜻이 같은 특징.
# 열 이름은 core.schemas.FEATURES의 것을 그대로 쓴다(값만 백분위로 바꾼다).
COMMON_FEATURES: list[str] = [
    "close_rate",
    "close_rate_prev",
    "close_rate_3y",
    "open_rate",
    "store_growth",
    "log_stores",
]

# 같은 업종·같은 연도 안에서 상대 위치를 잡는다. 정답(risk_next)도 이 묶음 안에서 정해진다.
GROUP_KEYS: list[str] = ["industry_code", "year"]


def to_within_percentiles(df: pd.DataFrame, features: list[str] = COMMON_FEATURES) -> pd.DataFrame:
    """특징 값을 같은 업종·연도 안의 백분위(0~1]로 바꾼 사본을 돌려준다.

    입력: 연 단위 표(features.build 결과). 출력: 같은 행·열, features 열만 백분위로 바뀐 사본.
    결측은 결측 그대로 둔다(0으로 채우면 '가장 낮음'으로 오해된다). 다른 열은 건드리지 않는다.
    """
    out = df.copy()
    grp = out.groupby(GROUP_KEYS)
    for col in features:
        out[col] = grp[col].rank(pct=True, method="average")
    return out


def run_transfer(seoul: pd.DataFrame, national: pd.DataFrame,
                 test_years=config.TEST_FEATURE_YEARS) -> pd.DataFrame:
    """시험 연도마다 '서울 학습 → 전국 채점' 모델과 전국 기준선 2개를 같은 전국 시험 행으로 채점한다.

    입력: 서울판·전국판 dataset(features.build 결과). 출력: RESULT_COLUMNS 표(method='model'이 옮긴 모델).
    """
    seoul_p = to_within_percentiles(seoul)
    national_p = to_within_percentiles(national)
    rows = []
    for year in test_years:
        train, _ = split(seoul_p, year)
        _, test_p = split(national_p, year)
        if train.empty or test_p.empty:
            continue
        # 기준선은 원래 값(백분위 전)으로 계산한다. 백분위로 바꿔도 같은 업종·연도 안 순위는 같지만,
        # 기준선 코드를 그대로 쓰기 위해 원래 표에서 같은 행을 가져온다.
        test_raw = national.loc[test_p.index]
        scores = {name: fn(test_raw) for name, fn in BASELINES.items()}
        fitted = model_mod.fit(train, features=COMMON_FEATURES)
        scores["model"] = model_mod.predict_score(fitted, test_p, features=COMMON_FEATURES)
        for method, s in scores.items():
            rows.append({"test_year": year, "target_year": year + 1, "method": method,
                         **evaluate(test_p[TARGET], s)})
    return pd.DataFrame(rows, columns=RESULT_COLUMNS)


def _synthetic_pair() -> tuple[pd.DataFrame, pd.DataFrame]:
    """코드 점검용 가상 서울·전국 dataset. 시드만 다르게 해 '다른 출처'를 흉내 낸다."""
    from experiments.synthetic import make_panel
    from features.build import build_dataset

    seoul = build_dataset(make_panel(seed=config.RANDOM_SEED))
    national = build_dataset(make_panel(seed=config.RANDOM_SEED + 1))
    return seoul, national


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seoul", help="서울판 dataset.csv")
    parser.add_argument("--national", help="전국판 national_dataset.csv")
    parser.add_argument("--synthetic", action="store_true", help="가상 데이터로 실행(판정에 쓰지 않음)")
    args = parser.parse_args()
    if args.synthetic:
        seoul, national = _synthetic_pair()
        print("※ 가상 데이터 결과입니다. 발표나 판정에 쓰지 마세요.")
    else:
        if not (args.seoul and args.national):
            parser.error("--seoul과 --national을 모두 주거나 --synthetic을 쓰세요.")
        seoul, national = pd.read_csv(args.seoul), pd.read_csv(args.national)

    pd.set_option("display.width", 160)
    results = run_transfer(seoul, national)
    print("[서울 학습 → 전국 채점]")
    print(results.round(3).to_string(index=False))
    g = gate(results)
    print(g)
    print(f"판정: {'통과' if g['passed'] else '불통과'} ({g['detail']})")

    # 참고: 전국 데이터로 직접 학습한 모델(11/23·12/18 실행과 같은 방식). 판정에는 쓰지 않는다.
    own = run_backtest(national)
    print("\n[참고: 전국 데이터로 직접 학습]")
    print(own[own["method"] == "model"].round(3).to_string(index=False))


if __name__ == "__main__":
    main()

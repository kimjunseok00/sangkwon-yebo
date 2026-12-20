"""experiments/transfer.py 테스트: 서울 학습 → 전국 채점 실험이 규칙을 지키는지."""
import numpy as np
import pandas as pd

from core.schemas import TARGET, TARGET_HELPERS
from experiments import transfer
from experiments.synthetic import make_panel
from features.build import build_dataset


def test_common_features_exclude_future_and_seoul_only():
    """미래 정보(next_*, 정답)와 서울에만 있는 특징(프랜차이즈·매출)은 입력에 없다."""
    banned = set(TARGET_HELPERS) | {TARGET, "risk_threshold", "franchise_share", "sales_per_store_growth"}
    assert not banned & set(transfer.COMMON_FEATURES)


def test_percentiles_are_within_industry_year_and_keep_missing():
    df = pd.DataFrame({
        "industry_code": ["A", "A", "A", "B", "B"],
        "year": [2022] * 5,
        **{c: [0.1, 0.3, np.nan, 5.0, 1.0] for c in transfer.COMMON_FEATURES},
    })
    out = transfer.to_within_percentiles(df)
    assert out["close_rate"].tolist()[:2] == [0.5, 1.0]  # A 안에서 값이 있는 2개의 순위
    assert np.isnan(out["close_rate"].iloc[2])  # 결측은 결측 그대로(0으로 채우지 않음)
    assert out["close_rate"].tolist()[3:] == [1.0, 0.5]  # B는 따로 순위
    assert df["close_rate"].iloc[0] == 0.1  # 입력은 바꾸지 않는다


def test_transfer_uses_only_past_seoul_and_scores_national(monkeypatch):
    """시험 연도 T에는 서울의 기준 연도 ≤ T-1 행으로만 학습하고, 전국의 T 행만 채점한다."""
    seoul = build_dataset(make_panel(n_areas=30, seed=0))
    national = build_dataset(make_panel(n_areas=30, seed=1))
    seen = []
    real_fit = transfer.model_mod.fit

    def spy_fit(train, features):
        seen.append((int(train["year"].max()), list(features)))
        return real_fit(train, features=features)

    monkeypatch.setattr(transfer.model_mod, "fit", spy_fit)
    res = transfer.run_transfer(seoul, national, test_years=(2022, 2023))
    assert [y for y, _ in seen] == [2021, 2022]
    assert all(f == transfer.COMMON_FEATURES for _, f in seen)
    n_test = national[(national["year"] == 2022) & national[TARGET].notna()].shape[0]
    assert (res[res["test_year"] == 2022]["n"] == n_test).all()
    assert set(res["method"]) == {"model", "baseline_last_year", "baseline_3y_avg"}

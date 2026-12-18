"""전국판 예보의 주요 요인을 설명하고 발표용 결과를 저장한다."""

import argparse
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from core import config, llm
from core.schemas import LLMExplanation
from engine.mock import _NAMES


def explain(row: dict, risk_score: float, top_factors: list[tuple[str, float]]) -> LLMExplanation:
    """같은 입력과 프롬프트로 검증한 설명은 디스크에서 재사용한다."""
    options = []
    for feature, drop in top_factors[:3]:
        name = _NAMES[feature]
        value = f"{drop:.6f}"
        options.append([f"{name} 값을 같은 업종 평균으로 바꾸면 모델 점수가 {value} 내려갑니다.",
                        f"같은 업종의 평균 {name} 값을 적용했을 때 모델 점수가 {value} 낮아졌습니다."])
    if not options:
        options.append(["업종 평균으로 바꿨을 때 점수가 내려간 요인이 없습니다."])
    headline = f"{row['area_name']} {row['industry_name']}의 예보에 영향을 준 요인입니다."
    prompt = json.dumps(dict(headline=headline, reasons=options, caution=config.CAUTION_TEXT), ensure_ascii=False)
    system = (config.ROOT / "prompts/explain.txt").read_text(encoding="utf-8")
    key = json.dumps([config.GEMINI_MODEL, system, prompt, risk_score, str(row.get("year")),
                      str(row.get("area_code")), str(row.get("industry_code"))], ensure_ascii=False)
    cache = config.PROCESSED_DIR / "explanations"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / (hashlib.sha256(key.encode()).hexdigest() + ".json")
    if path.exists():
        return LLMExplanation.model_validate_json(path.read_text(encoding="utf-8"))
    result = llm.call_llm_json(prompt, LLMExplanation, system=system)
    if (result.headline != headline or result.caution != config.CAUTION_TEXT
            or len(result.reasons) != len(options)
            or any(reason not in allowed for reason, allowed in zip(result.reasons, options))):
        raise llm.LLMError("입력 근거와 일치하지 않는 설명입니다.")
    with NamedTemporaryFile(mode="w", dir=cache, delete=False, encoding="utf-8") as tmp:
        tmp.write(result.model_dump_json())
    Path(tmp.name).replace(path)
    return result


def main():
    """최신 예보 중 모델 점수 상위 열 칸의 발표 자료를 생성한다."""
    import pandas as pd
    from core.schemas import FEATURES, TARGET
    from models.model import fit, predict_score, risk_factors

    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    data = pd.read_csv(args.data, dtype={"area_code": str, "industry_code": str})
    latest = data.loc[(data.year == data.year.max()) & (data.stores_avg >= config.MIN_STORES)].copy()
    model = fit(data.loc[data.year.lt(data.year.max()) & data[TARGET].notna()])
    latest["score"] = predict_score(model, latest)
    means = latest.groupby("industry_code")[FEATURES].mean()
    cases = []
    for _, row in latest.sort_values(["score","area_code","industry_code"], ascending=[False,True,True]).head(10).iterrows():
        factors = risk_factors(model, row, means.loc[row.industry_code])
        cases.append(dict(area_code=row.area_code, industry_code=row.industry_code, year=int(row.year),
                          factors=dict(factors), explanation=explain(row.to_dict(), row.score, factors).model_dump()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

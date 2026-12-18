"""질문에서 조건을 추출하고 배포된 성적 데이터에서 일치하는 행만 조회한다."""

import json
from typing import Literal

import pandas as pd
from pydantic import BaseModel

from core import config, llm


class Conditions(BaseModel):
    region: str | None
    industry: str | None
    order: Literal["low", "high"]


def extract(question: str, industries: list[str]) -> Conditions | None:
    """Gemini가 고른 조건이 질문 및 지원 업종과 일치하는지 확인한다."""
    if not question.strip():
        return None
    system = (config.ROOT / "prompts/ask.txt").read_text(encoding="utf-8")
    payload = json.dumps({"question": question, "industries": industries}, ensure_ascii=False)
    result = llm.call_llm_json(payload, Conditions, system=system)
    if not result.region or not result.region.strip() or result.region not in question or result.industry not in industries:
        return None
    return result


def search(scores: pd.DataFrame, conditions: Conditions) -> pd.DataFrame:
    """배포된 지역명과 업종으로 필터링한 뒤 같은 업종 위험 순위로 정렬한다."""
    rows = scores.loc[scores["industry_name"].eq(conditions.industry)
                      & scores["area_name"].str.contains(conditions.region, regex=False, na=False)]
    return rows.sort_values(["rank_in_industry", "area_code"], ascending=[conditions.order == "high", True])

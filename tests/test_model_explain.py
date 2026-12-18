import json

import pytest

from core import config, llm
from core.schemas import LLMExplanation
from engine.explain import explain


def test_verified_explanation_cached(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    calls = []

    def generate(prompt, schema, **kwargs):
        payload = json.loads(prompt)
        calls.append(prompt)
        return schema(**dict(payload, reasons=[opts[0] for opts in payload["reasons"]]))

    monkeypatch.setattr(llm, "call_llm_json", generate)
    args = (dict(area_name="마포구", industry_name="한식"), 0.6, [("close_rate", 0.123456)])
    result = explain(*args)
    assert "0.123456" in result.reasons[0]
    assert explain(*args) == result and len(calls) == 1
    monkeypatch.setattr(llm, "call_llm_json", lambda *a, **kw: LLMExplanation(
        headline=result.headline, caution=result.caution, reasons=["반드시 99% 폐업합니다."]))
    with pytest.raises(llm.LLMError):
        explain(args[0], 0.7, args[2])

"""The TypeScript types must contain every field of the Pydantic models (no silent drift)."""
import re
from pathlib import Path

import pytest

pytest.importorskip("pydantic")

from python_backend import schemas  # noqa: E402

TS = (Path(__file__).resolve().parent.parent / "frontend_ui" / "src" / "types" / "index.ts").read_text()

# Pydantic model -> TypeScript interface of the same meaning
PAIRS = {
    "Metrics": "RiskMetrics", "AllocationRow": "AllocationRow", "Order": "Order",
    "ExecutionInfo": "ExecutionInfo", "MacroInfo": "MacroInfo", "ForecastInfo": "ForecastInfo",
    "AlphaInfo": "AlphaInfo", "BacktestInfo": "BacktestInfo", "PipelineResult": "PipelineResult",
}


def _ts_fields(name: str) -> set:
    block = re.search(r"export interface %s\s*\{(.*?)\n\}" % name, TS, re.S)
    assert block, f"interface {name} not found in types/index.ts"
    return set(re.findall(r"^\s*(\w+)\??:", block.group(1), re.M))


def test_every_pydantic_field_exists_in_the_typescript_interface():
    for py_name, ts_name in PAIRS.items():
        py_fields = set(getattr(schemas, py_name).model_fields)
        missing = py_fields - _ts_fields(ts_name)
        assert not missing, f"{ts_name} is missing {sorted(missing)}"

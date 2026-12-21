"""Stage 8 evaluation harness: 10-scenario golden benchmark & offline interactive review.html."""
from .benchmark import GOLDEN_SCENARIOS, run_golden_benchmark
from .review_board import (
    extract_pptx_geometry,
    generate_benchmark_review_board,
    generate_review_board,
    measure_dom_pptx_drift,
)

__all__ = [
    "GOLDEN_SCENARIOS",
    "extract_pptx_geometry",
    "generate_benchmark_review_board",
    "generate_review_board",
    "measure_dom_pptx_drift",
    "run_golden_benchmark",
]

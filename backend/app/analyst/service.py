from typing import Optional

from app.analyst.base import ExperimentAnalyzer
from app.analyst.rule_based_analyzer import RuleBasedAnalyzer
from app.analyst.schemas import AnalystInput
from app.schemas.p1 import AnalysisReport


def analyze_experiment(
    analyst_input: AnalystInput,
    analyzer: Optional[ExperimentAnalyzer] = None,
) -> AnalysisReport:
    selected_analyzer = analyzer or RuleBasedAnalyzer()
    return selected_analyzer.analyze(analyst_input)


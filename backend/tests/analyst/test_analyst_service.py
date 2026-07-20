from app.analyst.base import ExperimentAnalyzer
from app.analyst.rule_based_analyzer import RuleBasedAnalyzer
from app.analyst.schemas import AnalystInput
from app.analyst.service import analyze_experiment
from app.schemas.p1 import AnalysisReport
from tests.analyst.factories import make_input


class StubAnalyzer(ExperimentAnalyzer):
    def analyze(self, analyst_input: AnalystInput) -> AnalysisReport:
        return AnalysisReport(
            experiment_id=analyst_input.result.experiment_id,
            run_id=analyst_input.run_id,
            round_id=analyst_input.round_id,
            best_model="stub",
            primary_metric="macro_f1",
            metric_direction="maximize",
            score=1.0,
            recommendation="save_model",
            summary="Stub analysis.",
        )


def test_service_uses_rule_based_analyzer_by_default() -> None:
    report = analyze_experiment(make_input())
    assert report.best_model == "random_forest"
    assert isinstance(RuleBasedAnalyzer(), ExperimentAnalyzer)


def test_service_accepts_analyzer_injection() -> None:
    report = analyze_experiment(make_input(), analyzer=StubAnalyzer())
    assert report.best_model == "stub"


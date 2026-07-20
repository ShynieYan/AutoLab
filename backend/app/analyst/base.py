from abc import ABC, abstractmethod

from app.analyst.schemas import AnalystInput
from app.schemas.p1 import AnalysisReport


class ExperimentAnalyzer(ABC):
    """Interface for side-effect-free experiment analysis."""

    @abstractmethod
    def analyze(self, analyst_input: AnalystInput) -> AnalysisReport:
        raise NotImplementedError


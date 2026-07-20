from app.evaluation.collector import OOFPredictionCollector


def binary_oof(with_score: bool = True):
    collector = OOFPredictionCollector(4, global_class_order=[0, 1])
    collector.add_fold([0, 2], [0, 1], [0, 1], 1, [[0.9, 0.1], [0.2, 0.8]] if with_score else None, [0, 1] if with_score else None)
    collector.add_fold([1, 3], [0, 1], [1, 1], 2, [[0.4, 0.6], [0.1, 0.9]] if with_score else None, [0, 1] if with_score else None)
    return collector.finalize()


def regression_oof(count: int = 4):
    collector = OOFPredictionCollector(count)
    values = [float(index) for index in range(count)]
    collector.add_fold(list(range(count)), values, [value + 0.5 for value in values], 1)
    return collector.finalize()

from sklearn.model_selection import GroupKFold, KFold, LeaveOneGroupOut, StratifiedKFold

from app.automl.config_schema import ExperimentConfig


def build_splitter(config: ExperimentConfig):
    strategy = config.validation.strategy
    n_splits = config.validation.n_splits or 5

    if config.task.type == "classification" and strategy == "stratified_k_fold":
        return StratifiedKFold(
            n_splits=n_splits,
            shuffle=config.validation.shuffle,
            random_state=config.experiment.random_seed if config.validation.shuffle else None,
        )

    if config.task.type == "regression" and strategy == "k_fold":
        return KFold(
            n_splits=n_splits,
            shuffle=config.validation.shuffle,
            random_state=config.experiment.random_seed if config.validation.shuffle else None,
        )

    if strategy == "group_k_fold":
        return GroupKFold(n_splits=n_splits)

    if strategy == "leave_one_group_out":
        return LeaveOneGroupOut()

    raise ValueError(f"Unsupported Sprint3.2-A validation strategy: {strategy} for {config.task.type}")

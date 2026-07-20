from app.agent.schemas import AgentAuthorization, AgentSession, DatasetRef, ExperimentGoal, GoalObjective, VersionRef


def goal():
    dataset = DatasetRef(dataset_id="dataset-1", dataset_version="v1", target="target", group="patient_id")
    return ExperimentGoal(
        dataset_ref=dataset,
        objectives=[
            GoalObjective(objective_id="required", metric="recall", operator=">=", target_value=.8, priority="required", reason="控制漏检"),
            GoalObjective(objective_id="primary", metric="macro_f1", operator="maximize", priority="primary", reason="优化分类性能"),
        ],
    )


def authorization(value=None):
    value = value or goal()
    return AgentAuthorization(goal_ref=VersionRef(id=value.goal_id, revision=value.revision), confirmed_plan_id="plan-1", dataset_scope=value.dataset_ref)


def session():
    value = goal()
    return AgentSession(goal=value, authorization=authorization(value), confirmed_plan_id="plan-1")

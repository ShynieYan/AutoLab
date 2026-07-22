from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
WORKSPACE_DIR = PROJECT_ROOT / "workspace"
UPLOADS_DIR = WORKSPACE_DIR / "uploads"
EXPERIMENTS_DIR = WORKSPACE_DIR / "experiments"
FINAL_MODELS_DIR = WORKSPACE_DIR / "final_models"
SETTINGS_DIR = WORKSPACE_DIR / "settings"
REPORTS_DIR = WORKSPACE_DIR / "reports"
CODE_PREVIEWS_DIR = WORKSPACE_DIR / "code_previews"

DEFAULT_AGENT_MODE = "rule"
DEFAULT_PROVIDER = "rule_based"

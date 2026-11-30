import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv


def load_project_env() -> Optional[str]:
    """
    Walks up the directory tree from the file location and the current
    working directory to locate configs/.env (primary) or .env (fallback).
    Loads the environment variables using dotenv.
    """
    start_dirs = [
        os.path.dirname(os.path.abspath(__file__)),
        os.getcwd(),
    ]

    for start_dir in start_dirs:
        curr = start_dir
        for _ in range(10):
            configs_env = os.path.join(curr, "configs", ".env")
            if os.path.isfile(configs_env):
                load_dotenv(configs_env)
                return configs_env

            root_env = os.path.join(curr, ".env")
            if os.path.isfile(root_env):
                load_dotenv(root_env)
                return root_env

            parent = os.path.dirname(curr)
            if parent == curr:
                break
            curr = parent

    load_dotenv()
    return None


@dataclass(frozen=True)
class AppConfig:
    """Centralized, typed runtime configuration."""

    broker_mode: str
    broker_base_url: str
    llm_provider: str
    ollama_base_url: str
    ollama_model: str
    gemini_model: str
    initial_paper_balance: float
    max_open_positions: int
    max_daily_drawdown_pct: float
    max_consecutive_losses: int
    warning_overall_drawdown_pct: float
    max_overall_drawdown_pct: float


def get_app_config() -> AppConfig:
    """Build AppConfig from current environment variables."""
    explicit_mode = os.getenv("BROKER_MODE", "").strip().lower()
    if explicit_mode in {"paper", "rest"}:
        broker_mode = explicit_mode
    else:
        use_mock = os.getenv("USE_MOCK_BROKER", "true").strip().lower() == "true"
        broker_mode = "paper" if use_mock else "rest"

    return AppConfig(
        broker_mode=broker_mode,
        broker_base_url=os.getenv("BROKER_BASE_URL", "").strip(),
        llm_provider=os.getenv("LLM_PROVIDER", "auto").strip().lower(),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip(),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen3:8b").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        initial_paper_balance=float(os.getenv("INITIAL_BALANCE", "10000.0")),
        max_open_positions=int(os.getenv("MAX_OPEN_POSITIONS", "5")),
        max_daily_drawdown_pct=float(os.getenv("MAX_DAILY_DRAWDOWN_PCT", "5.0")),
        max_consecutive_losses=int(os.getenv("MAX_CONSECUTIVE_LOSSES", "4")),
        warning_overall_drawdown_pct=float(os.getenv("WARNING_OVERALL_DRAWDOWN_PCT", "15.0")),
        max_overall_drawdown_pct=float(os.getenv("MAX_OVERALL_DRAWDOWN_PCT", "30.0")),
    )


def is_mock_broker() -> bool:
    """Return True when operating in local Paper/Mock mode (default)."""
    return get_app_config().broker_mode == "paper"


def get_max_open_positions() -> int:
    return get_app_config().max_open_positions


def get_max_daily_drawdown_pct() -> float:
    return get_app_config().max_daily_drawdown_pct


def get_max_consecutive_losses() -> int:
    return get_app_config().max_consecutive_losses

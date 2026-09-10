import os
from typing import Optional
from dotenv import load_dotenv


def load_project_env() -> Optional[str]:
    """
    Walks up the directory tree from the file location and the current
    working directory to locate configs/.env (primary) or .env (fallback).
    Loads the environment variables using dotenv.

    Returns:
        The path of the loaded .env file, or None if not found.
    """
    start_dirs = [
        os.path.dirname(os.path.abspath(__file__)),
        os.getcwd()
    ]

    for start_dir in start_dirs:
        curr = start_dir
        # Limit traversal to avoid infinite loop (e.g., in virtual/unc paths)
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

    # Default fallback to standard load_dotenv
    load_dotenv()
    return None


def is_mock_broker() -> bool:
    """
    Restituisce True se deve essere usato il broker simulato (MockBroker),
    False altrimenti (carica LiveBrokerClient).
    """
    return os.getenv("USE_MOCK_BROKER", "true").lower() == "true"


def get_max_open_positions() -> int:
    return int(os.getenv("MAX_OPEN_POSITIONS", "5"))


def get_max_daily_drawdown_pct() -> float:
    return float(os.getenv("MAX_DAILY_DRAWDOWN_PCT", "5.0"))


def get_max_consecutive_losses() -> int:
    return int(os.getenv("MAX_CONSECUTIVE_LOSSES", "4"))

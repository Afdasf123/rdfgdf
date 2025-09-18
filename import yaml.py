import yaml
import json
from pathlib import Path

CONFIG_PATH = Path(__file__).parent.parent / "config" / "config.yml"
BANK_PROFILES_PATH = Path(__file__).parent.parent / "config" / "bank_profiles.json"

def load_config() -> dict:
    """
    Loads all configuration files and returns a single merged dictionary.
    Exits the application if critical configuration is missing.
    """
    config = {}
    try:
        with open(CONFIG_PATH, 'r') as f:
            config.update(yaml.safe_load(f))
    except FileNotFoundError:
        print(f"FATAL: config.yml not found at {CONFIG_PATH}. Please create it.")
        raise SystemExit(1)
    except yaml.YAMLError as e:
        print(f"FATAL: Error parsing config.yml: {e}")
        raise SystemExit(1)

    try:
        with open(BANK_PROFILES_PATH, 'r') as f:
            config['bank_profiles'] = json.load(f)
    except FileNotFoundError:
        print(f"INFO: bank_profiles.json not found at {BANK_PROFILES_PATH}. Continuing without it.")
    except json.JSONDecodeError as e:
        print(f"FATAL: Error parsing bank_profiles.json: {e}")
        raise SystemExit(1)

    return config

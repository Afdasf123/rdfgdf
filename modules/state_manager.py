import json
import os
import shutil
from .logger import get_logger

log = get_logger(__name__)
STATE_FILE_PATH = "state.json"

def save_state(state_data: dict):
    """
    Atomically saves the application state to a JSON file.
    Writes to a temporary file first, then renames it to prevent corruption.
    """
    temp_file_path = f"{STATE_FILE_PATH}.tmp"
    try:
        with open(temp_file_path, 'w') as f:
            json.dump(state_data, f, indent=4)
        os.rename(temp_file_path, STATE_FILE_PATH)
        log.info(f"Successfully saved state to {STATE_FILE_PATH}")
    except Exception as e:
        log.error(f"Error saving state: {e}")
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)

def load_state() -> dict:
    """
    Loads the application state from a JSON file.
    Handles file not found and corrupted file scenarios.
    """
    if not os.path.exists(STATE_FILE_PATH):
        log.info(f"{STATE_FILE_PATH} not found. Starting with a fresh state.")
        return {}

    try:
        with open(STATE_FILE_PATH, 'r') as f:
            state = json.load(f)
            log.info(f"Successfully loaded state from {STATE_FILE_PATH}")
            return state
    except json.JSONDecodeError:
        log.critical(f"Corrupted state file found at {STATE_FILE_PATH}.")
        corrupted_backup_path = f"{STATE_FILE_PATH}.corrupted"
        shutil.copy(STATE_FILE_PATH, corrupted_backup_path)
        log.critical(f"Backed up corrupted file to {corrupted_backup_path}. Starting with a fresh state.")
        return {}
    except Exception as e:
        log.error(f"Error loading state from {STATE_FILE_PATH}: {e}. Starting with a fresh state.")
        return {}

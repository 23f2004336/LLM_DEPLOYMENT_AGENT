import os, json, time, hmac
from dotenv import load_dotenv
import pathlib

# Force load .env from the same directory as server.py
env_path = pathlib.Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

def verify_secret(header_secret: str):
    """Verifies the shared secret in request headers (with debug info)."""
    #load_dotenv(dotenv_path=env_path)  # ensure fresh load
    env_secret = os.getenv("EVAL_SECRET")
    if not header_secret or not env_secret:
        return False
    return hmac.compare_digest(header_secret, env_secret)

def log_to_file(filename: str, data: dict, level="info"):
    os.makedirs("logs", exist_ok=True)
    entry = {
        **data,
        "level": level,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    }
    with open(f"logs/{filename}.jsonl", "a", encoding="utf-8") as f:
        json.dump(entry, f)
        f.write("\n")




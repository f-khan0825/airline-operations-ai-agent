"""Save the development API key locally without echoing the secret."""

from getpass import getpass
from pathlib import Path
import os

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"

if ENV_PATH.exists() or ENV_PATH.is_symlink():
    raise SystemExit("A .env file already exists. It was not changed.")

key = getpass("Paste your OpenAI API key (input is hidden): ").strip()
if not key.startswith("sk-") or any(char.isspace() for char in key):
    raise SystemExit("That does not look like an OpenAI API key. No file was created.")

fd = os.open(ENV_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w", encoding="utf-8") as env_file:
    env_file.write(f"OPENAI_API_KEY={key}\n")

print("API key saved securely to the local .env file.")

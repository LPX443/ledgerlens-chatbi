"""Create local development database credentials on first run."""

import secrets
from pathlib import Path

if __name__ == "__main__":
    file = Path(__file__).resolve().parents[1] / ".env"
    if file.exists():
        print("Keeping existing .env")
    else:
        with file.open("x", encoding="ascii") as output:
            for name in ("ANALYST_PASSWORD", "LOADER_PASSWORD"):
                output.write(f"{name}={secrets.token_hex(24)}\n")
        print("Created .env. Use docker compose up --build")

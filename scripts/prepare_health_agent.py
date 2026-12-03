"""Create a dedicated ignored Core/Agent secret file, without reading existing secrets."""
from pathlib import Path
import secrets


def main() -> None:
    target = Path(__file__).resolve().parents[1] / "config" / ".env.health-agent"
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("x", encoding="utf-8") as stream:
            stream.write("AGENT_SERVICE_KEY=" + secrets.token_hex(32) + "\n")
    except FileExistsError:
        print("Core/Agent secret file already exists; preserved.")
    else:
        print("Created ignored Core/Agent secret file; no secret printed.")


if __name__ == "__main__":
    main()

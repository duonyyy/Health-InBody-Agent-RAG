"""Local runner; configuration files are explicit and never printed."""
import argparse


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the BodyWise Health/InBody agent")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--env-file", action="append", default=[])
    args = parser.parse_args()
    if args.env_file:
        from dotenv import load_dotenv
        from pathlib import Path
        for filename in args.env_file:
            if not Path(filename).is_file():
                parser.error("An explicit environment file does not exist")
            load_dotenv(filename, override=True)
    import uvicorn
    uvicorn.run("bodywise_agent.app:app", host=args.host, port=args.port,
                workers=1, access_log=False)

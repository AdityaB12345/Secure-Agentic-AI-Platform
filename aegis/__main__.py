import argparse
import os

from pydantic import ValidationError

from .agents import PROFILES
from .data import DEFAULT_DB, seed_database
from .models import ChatRequest
from .provider import DEMO_MESSAGE
from .security import Security
from .workflow import Assistant
from .inference import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the fictional enterprise assistant offline.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("reset", help="Restore the demo data and remove local demo tickets.")
    demo = commands.add_parser("demo", help="Run the three-agent onboarding example.")
    ask = commands.add_parser("ask", help="Run one custom request.")
    ask.add_argument("message")
    ask.add_argument("--allow-ticket", action="store_true")
    login = commands.add_parser("login-code", help="Issue a five-minute, one-use local UI login code.")
    login.add_argument("--profile", choices=PROFILES, default=os.environ.get("AEGIS_DEMO_PROFILE", "coordinator"))
    for command in (demo, ask):
        command.add_argument("--profile", choices=PROFILES, default="coordinator")
    args = parser.parse_args()
    if args.command == "login-code":
        seed_database(DEFAULT_DB)
        print(Security(DEFAULT_DB).issue_code(args.profile))
        return
    if args.command == "reset":
        seed_database(DEFAULT_DB, reset=True)
        print("Restored fictional records and cleared demo tickets.")
        return
    if args.command == "demo":
        request = ChatRequest(message=DEMO_MESSAGE, allow_ticket=True)
    else:
        try:
            request = ChatRequest(message=args.message, allow_ticket=args.allow_ticket)
        except ValidationError:
            parser.error("Enter a message between 1 and 1,000 characters.")
    settings = Settings.environment()
    if settings.transport == "stdio":
        parser.error("Use the API and Streamlit for stdio, or select memory MCP for the standalone CLI.")
    result = Assistant(profile=args.profile, settings=settings).run(request)
    print(f"{result.provider} | {result.user} ({result.role})")
    for entry in result.trace:
        print(f"[{entry.outcome}] {entry.agent} / {entry.action} {entry.transport} | {entry.detail}")
    if result.usage["calls"]:
        print("Provider usage", result.usage)


if __name__ == "__main__":
    main()

import argparse
import asyncio

from pydantic import EmailStr, TypeAdapter

from tasksnipper_api.database import create_database_engine
from tasksnipper_api.features.auth.accounts.repository import AccountRepository
from tasksnipper_api.features.auth.service import AuthService
from tasksnipper_api.settings import Settings


async def run(args: argparse.Namespace) -> None:
    settings = Settings.load()
    engine = create_database_engine(settings.get_db_url(), settings.api_db)
    try:
        if args.command == "disable-account":
            await AccountRepository(engine).disable_account(args.account_id)
            return
        email = TypeAdapter(EmailStr).validate_python(args.email)
        service = AuthService.from_engine(engine, settings.auth)
        _, token = await service.invite(
            args.organization_id,
            email,
            "admin",
            invited_by=None,
            target=args.target_user_id,
        )
        print(token)
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage TaskSnipper authentication")
    commands = parser.add_subparsers(dest="command", required=True)
    bootstrap = commands.add_parser("bootstrap-invite")
    bootstrap.add_argument("organization_id", type=int)
    bootstrap.add_argument("email")
    bootstrap.add_argument("--target-user-id", type=int)
    disable = commands.add_parser("disable-account")
    disable.add_argument("account_id", type=int)
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()

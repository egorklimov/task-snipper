import asyncio

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from tasksnipper_api.settings import Settings


def connection_string(settings: Settings) -> str:
    return settings.get_db_url().set(drivername="postgresql").render_as_string(hide_password=False)


async def setup() -> None:
    async with AsyncPostgresSaver.from_conn_string(connection_string(Settings.load())) as saver:
        await saver.setup()


if __name__ == "__main__":
    asyncio.run(setup())

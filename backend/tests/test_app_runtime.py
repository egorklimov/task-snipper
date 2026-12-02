import asyncio

import pytest

from tasksnipper_api.app import create_app
from tasksnipper_api.event_stream import EventStream
from tasksnipper_api.features.ingestion.providers import Providers
from tasksnipper_api.features.organizations.analytics.broker import ReportDispatcher
from tasksnipper_api.settings import RuntimeSettings, Settings
from tasksnipper_api.temporal_dispatcher import TemporalDispatcher

LISTENERS = {"issue-events", "analytics-events", "ingestion-events"}
DISPATCHERS = {"analytics-dispatcher", "ingestion-dispatcher"}


@pytest.mark.parametrize(
    ("run_dispatchers", "tagging", "assistant", "expected"),
    [
        (False, True, True, LISTENERS),
        (True, False, False, LISTENERS | DISPATCHERS),
        (
            True,
            True,
            True,
            LISTENERS | DISPATCHERS | {"tagging-dispatcher", "embedding-dispatcher"},
        ),
    ],
)
def test_injected_settings_control_dispatch_without_stopping_sse(
    monkeypatch: pytest.MonkeyPatch,
    run_dispatchers: bool,
    tagging: bool,
    assistant: bool,
    expected: set[str],
) -> None:
    # Given injected settings for background dispatchers and assistant features
    settings = Settings.load()
    settings.runtime = RuntimeSettings(run_dispatchers=run_dispatchers)
    settings.tagging.enabled = tagging
    settings.assistant.enabled = assistant
    started, cancelled, closed = set[str](), set[str](), set[str]()

    def unexpected_load() -> Settings:
        pytest.fail("The factory loaded settings despite receiving them")

    async def loop(_: object) -> None:
        task = asyncio.current_task()
        assert task is not None
        name = task.get_name()
        started.add(name)
        try:
            await asyncio.Event().wait()
        finally:
            cancelled.add(name)

    async def close(component: object) -> None:
        closed.add(type(component).__name__)

    monkeypatch.setattr(Settings, "load", unexpected_load)
    monkeypatch.setattr("tasksnipper_api.app.enabled", lambda: False)
    monkeypatch.setattr(EventStream, "listen", loop)
    monkeypatch.setattr(TemporalDispatcher, "run", loop)
    monkeypatch.setattr(ReportDispatcher, "run", loop)
    monkeypatch.setattr(ReportDispatcher, "close", close)
    monkeypatch.setattr(Providers, "close", close)
    # When the application starts and shuts down with those settings
    app = create_app(settings, authentication_required=False)

    async def run() -> None:
        async with app.router.lifespan_context(app):
            await asyncio.sleep(0)
            # Then the expected tasks run and are cancelled and shared resources close
            assert started == expected
        assert cancelled == expected
        assert closed == {"ReportDispatcher", "Providers"}

    asyncio.run(run())


def test_factory_loads_settings_and_environment_can_turn_dispatch_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Given an environment override that disables dispatchers
    monkeypatch.setenv("RUNTIME_RUN_DISPATCHERS", "false")
    # When settings are loaded without constructor overrides
    settings = Settings.load()
    # Then the environment takes precedence over the default
    assert settings.runtime.run_dispatchers is False
    assert RuntimeSettings().run_dispatchers is True
    assert Settings(runtime=RuntimeSettings(run_dispatchers=True)).runtime.run_dispatchers is True
    loaded: list[Settings] = []

    def load() -> Settings:
        loaded.append(settings)
        return settings

    monkeypatch.setattr(Settings, "load", load)
    # When the application factory receives no settings object
    create_app()
    # Then the factory calls the settings loader
    assert loaded == [settings]

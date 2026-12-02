import uvicorn

from tasksnipper_api.app import create_app


def run() -> None:
    uvicorn.run(create_app(), host="127.0.0.1", port=8000, log_config=None)

.PHONY: lint test-contract generate-openapi generate-ingestion-proto check-openapi db-migrate db-clean db-recreate

DATABASE_URL ?= postgresql+asyncpg://localhost/tasksnipper
FLYWAY_URL = $(subst postgresql+asyncpg:,jdbc:postgresql:,$(DATABASE_URL))
FLYWAY_USER ?= postgres
FLYWAY_PASSWORD ?= postgres
FLYWAY_IMAGE ?= flyway/flyway:11.17.2-alpine
FLYWAY_DOCKER_NETWORK ?= host

define run_flyway
	docker run --rm --network "$(FLYWAY_DOCKER_NETWORK)" \
		-v "$(CURDIR)/flyway.toml:/flyway/project/flyway.toml:ro" \
		-v "$(CURDIR)/migrations:/flyway/project/migrations:ro" \
		-e FLYWAY_URL="$(FLYWAY_URL)" \
		-e FLYWAY_USER="$(FLYWAY_USER)" \
		-e FLYWAY_PASSWORD="$(FLYWAY_PASSWORD)" \
		$(FLYWAY_IMAGE) -workingDirectory=/flyway/project $(1)
endef

generate-openapi:
	pnpm --dir ../docs/spec bundle
	rm -rf -- src/tasksnipper_api/generated
	uv run --locked datamodel-codegen --strict-refs

generate-ingestion-proto:
	uv run --locked python -m grpc_tools.protoc -I tasksnipper_api/features/ingestion/youtrack/proto=../local/tracker-mocks --python_out=src --pyi_out=src ../local/tracker-mocks/mock_youtrack.proto

check-openapi:
	pnpm --dir ../docs/spec check
	uv run --locked datamodel-codegen --check --strict-refs

db-migrate:
	$(call run_flyway,migrate)

db-clean:
	$(call run_flyway,clean)

db-recreate: db-clean db-migrate

test-contract:
	uv run --locked pytest tests/contract --hypothesis-show-statistics

lint:
	uv run --no-sync ruff check .
	uv run --no-sync lint-imports --no-cache --no-logo

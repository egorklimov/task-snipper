FROM node:22-alpine AS builder

WORKDIR /app
RUN corepack enable

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

COPY . .
ARG VITE_TASKSNIPPER_OTEL_ENABLED=false
ENV VITE_TASKSNIPPER_OTEL_ENABLED=$VITE_TASKSNIPPER_OTEL_ENABLED \
    VITE_TASKSNIPPER_MODE=api \
    VITE_TASKSNIPPER_API_BASE_URL=/v1
RUN pnpm build

FROM caddy:2.10.2-alpine

COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=builder /app/dist /srv

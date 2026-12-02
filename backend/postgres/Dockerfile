FROM postgres:16-alpine AS builder
ARG PGVECTOR_VERSION=0.8.7
RUN apk add --no-cache build-base git
RUN git clone --depth 1 --branch "v${PGVECTOR_VERSION}" https://github.com/pgvector/pgvector.git /tmp/pgvector \
    && make -C /tmp/pgvector OPTFLAGS="" with_llvm=no \
    && make -C /tmp/pgvector install with_llvm=no DESTDIR=/build

FROM postgres:16-alpine
COPY --from=builder /build/usr/local/ /usr/local/

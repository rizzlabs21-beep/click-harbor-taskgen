FROM python:3.12-slim

# bash and git are needed by Harbor and by the reference solution.
RUN apt-get update && apt-get install -y --no-install-recommends bash git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Designated upstream at the verified baseline commit (8.5.1).
RUN git init -q . \
    && git remote add origin https://github.com/pallets/click.git \
    && git fetch -q --depth 1 origin cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 \
    && git checkout -q FETCH_HEAD \
    && test "$(git rev-parse HEAD)" = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" \
    && rm -rf .git

# Introduce the regression, then hide history so the change cannot be diffed.
COPY bug.patch /tmp/bug.patch
RUN git apply /tmp/bug.patch && rm /tmp/bug.patch \
    && pip install --no-cache-dir -e . "pytest==8.4.2" \
    && git init -q . && git add -A \
    && git -c user.name=taskgen -c user.email=taskgen@localhost commit -q -m "Click 8.5.1 snapshot"

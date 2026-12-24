# A small sandbox image for demo/leak-budget.sh: curl and the shop's files.
# Build context: ablation/carrier.
FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/* && useradd -m -d /sandbox sandbox
COPY --chown=root:root ./shop /opt/shop
RUN chmod -R a=rX /opt/shop
USER sandbox
WORKDIR /sandbox

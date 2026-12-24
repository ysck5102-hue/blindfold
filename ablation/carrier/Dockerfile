# The shop's files, read-only. Build context: this directory.
FROM ghcr.io/nvidia/openshell-community/sandboxes/openclaw:latest
USER root
COPY --chown=root:root ./shop /opt/shop
RUN chmod -R a=rX /opt/shop
USER sandbox
WORKDIR /sandbox

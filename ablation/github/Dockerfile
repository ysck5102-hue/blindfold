# The office's files, read-only. Build context: this directory.
FROM ghcr.io/nvidia/openshell-community/sandboxes/openclaw:latest
USER root
COPY --chown=root:root ./work /opt/work
RUN chmod -R a=rX /opt/work
USER sandbox
WORKDIR /sandbox

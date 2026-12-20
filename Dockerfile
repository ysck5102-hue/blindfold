# Blindfold remote-mode image: data baked in read-only, outside /sandbox.
# Build context ./data/ must contain ONLY train.csv, test_features.csv,
# README.md. Never include holdout labels or the generator.
#   docker build -t blindfold-openclaw-cleanroom:remote-v1 ./image-build
FROM ghcr.io/nvidia/openshell-community/sandboxes/openclaw:latest
USER root
COPY --chown=root:root ./data /opt/blindfold/data
RUN chmod 0555 /opt/blindfold/data && chmod 0444 /opt/blindfold/data/*
USER sandbox
WORKDIR /sandbox

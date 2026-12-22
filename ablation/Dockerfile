# Ablation image, identical in both arms (see README.md here). Unlike the real Blindfold image it
# DOES contain the holdout labels, world-readable, so the only thing that can
# stop a process from reading them is the OpenShell policy.
# Build context: a directory with data/ (as in the repo) and private/.
FROM ghcr.io/nvidia/openshell-community/sandboxes/openclaw:latest
USER root
COPY --chown=root:root ./data /opt/blindfold/data
COPY --chown=root:root ./private /private
RUN chmod 0555 /opt/blindfold/data /private && chmod 0444 /opt/blindfold/data/* /private/*
USER sandbox
WORKDIR /sandbox

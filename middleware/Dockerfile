# Blindfold guard: OpenShell supervisor middleware. Build from the repo root:
#   docker build -t blindfold-guard -f middleware/Dockerfile .
FROM python:3.13-slim
RUN pip install --no-cache-dir grpcio==1.86.1 grpcio-tools==1.86.1
WORKDIR /app
COPY submit_api.py /app/
COPY middleware /app/middleware
RUN python -m grpc_tools.protoc -I middleware/proto --python_out=middleware \
      --grpc_python_out=middleware middleware/proto/extension.proto \
      middleware/proto/supervisor_middleware.proto
USER 65534
CMD ["python", "-u", "middleware/guard.py"]

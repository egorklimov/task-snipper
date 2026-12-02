FROM python:3.13-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY *.py mock_youtrack.proto ./
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. mock_youtrack.proto

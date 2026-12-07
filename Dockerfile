FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends pandoc \
 && rm -rf /var/lib/apt/lists/*

COPY src/ /app/
ENTRYPOINT ["python", "/app/main.py"]

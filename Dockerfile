FROM python:3.12-slim

WORKDIR /app

RUN pip install --no-cache-dir fastmcp cryptography

CMD ["python", "--version"]

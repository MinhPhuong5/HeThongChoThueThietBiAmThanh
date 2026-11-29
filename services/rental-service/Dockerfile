FROM python:3.12-slim
WORKDIR /code
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
COPY services/rental-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/common /code/common
COPY services/rental-service /code
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "python -m common.migrate && uvicorn app.main:app --host 0.0.0.0 --port 8001 --no-access-log --root-path /api/rental"]

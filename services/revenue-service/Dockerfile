FROM python:3.12-slim
WORKDIR /code
COPY services/revenue-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/common /code/common
COPY services/revenue-service /code
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "python -m common.migrate && uvicorn app.main:app --host 0.0.0.0 --port 8003 --no-access-log --root-path /api/revenue"]


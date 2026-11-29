FROM python:3.12-slim
WORKDIR /code
COPY services/equipment-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY services/common /code/common
COPY services/equipment-service /code
COPY frontend/public/demo/products /seed/products
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "python -m common.migrate && uvicorn app.main:app --host 0.0.0.0 --port 8002 --no-access-log --root-path /api/equipment"]

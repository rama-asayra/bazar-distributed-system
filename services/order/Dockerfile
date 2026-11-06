FROM python:3.12-slim

WORKDIR /app

# Install dependencies first so Docker can cache this layer.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the service code.
COPY . .

# Folder that holds the SQLite file (docker-compose mounts a volume here).
RUN mkdir -p /data

# Default settings; docker-compose overrides these.
ENV ORDER_PORT=5002 \
    ORDER_DB_PATH=/data/orders.db

EXPOSE 5002

CMD ["python", "run.py"]
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
ENV DATABASE_PATH=/app/data/catalog.db
EXPOSE 5001
CMD ["flask", "--app", "app:create_app", "run", "--host=0.0.0.0", "--port=5001"]
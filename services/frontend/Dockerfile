
# Use a lightweight Python image.
FROM python:3.12-slim

# Set the working directory inside the container.
WORKDIR /app

# Install Python dependencies.
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy the Frontend application.
COPY app ./app

# Configure the Frontend service port.
ENV FRONTEND_PORT=5000

# Document the port used by Flask.
EXPOSE 5000

# Start the Flask application.
CMD ["flask", "--app", "app:create_app", "run", "--host=0.0.0.0", "--port=5000"]

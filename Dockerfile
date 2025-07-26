# 1. Base image Python 3.10
FROM python:3.10-slim

# 2. Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. Create and switch to app directory
WORKDIR /app

# 4. Install system dependencies
RUN apt-get update \
 && apt-get install -y --no-install-recommends gcc libpq-dev \
 && rm -rf /var/lib/apt/lists/*

# 5. Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 6. Copy Django project into container
COPY . .

# 7. Expose port
EXPOSE 8000

# 8. Default command: run Gunicorn
CMD ["gunicorn", "eksporbot.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "200"]
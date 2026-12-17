#!/bin/bash
# Arcane Port Hub - Universal Installer
set -e

INSTALL_DIR="/root/docker/arcane-port-hub"
echo "=== Installing Arcane Port Hub ==="

mkdir -p "$INSTALL_DIR"
cd "$INSTALL_DIR"

if [ ! -f "compose.yaml" ]; then
    echo "Creating compose.yaml..."
    cat << 'EOF' > compose.yaml
version: '3.8'

services:
  arcane-port-hub:
    image: ghcr.io/sunsetgolfer/arcane-port-hub:latest
    build: .
    container_name: arcane-port-hub
    restart: unless-stopped
    ports:
      - "3553:3553"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    environment:
      - PYTHONUNBUFFERED=1
EOF
fi

if [ ! -f "Dockerfile" ]; then
    echo "Creating Dockerfile..."
    cat << 'EOF' > Dockerfile
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 procps && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 3553
CMD ["python", "app.py"]
EOF
fi

if [ ! -f "requirements.txt" ]; then
    echo "Creating requirements.txt..."
    cat << 'EOF' > requirements.txt
flask==3.0.2
requests==2.31.0
docker==7.0.0
gunicorn==21.2.0
EOF
fi

if [ ! -f "app.py" ]; then
    echo "Please ensure app.py is present in $INSTALL_DIR"
    exit 1
fi

echo "Building and starting container..."
docker compose up -d --build

echo "=== Arcane Port Hub installed successfully! ==="
echo "Access the dashboard at: http://<your-server-ip>:3553"

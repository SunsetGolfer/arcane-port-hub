#!/bin/bash
# Arcane Port Hub - Universal curl Installer (x86_64 / arm64 / armv7)
set -e

INSTALL_DIR="${ARCANE_PORT_HUB_DIR:-/root/docker/arcane-port-hub}"
echo "=== Installing Arcane Port Hub to $INSTALL_DIR ==="

mkdir -p "$INSTALL_DIR"
cd "$INSTALL_DIR"

cat << 'EOF_YAML' > compose.yaml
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
EOF_YAML

cat << 'EOF_DOCKER' > Dockerfile
FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 procps && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
EXPOSE 3553
CMD ["python", "app.py"]
EOF_DOCKER

cat << 'EOF_REQ' > requirements.txt
flask==3.0.2
requests==2.31.0
docker==7.0.0
gunicorn==21.2.0
EOF_REQ

if [ ! -f "app.py" ]; then
    echo "Downloading app.py..."
    curl -sSL "https://raw.githubusercontent.com/SunsetGolfer/arcane-port-hub/main/app.py" -o app.py
fi

echo "Building and starting container..."
docker compose up -d --build

echo "=== Arcane Port Hub installed successfully! ==="
echo "Access the dashboard at: http://<your-server-ip>:3553"

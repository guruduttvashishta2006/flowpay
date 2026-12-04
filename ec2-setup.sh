#!/bin/bash
set -e

echo "=== FlowPay EC2 Bootstrap: Installing Docker & Compose Plugin ==="

if command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update -y
    sudo apt-get install -y docker.io docker-compose-plugin curl
    sudo systemctl enable --now docker
    sudo usermod -aG docker "$USER"
elif command -v dnf >/dev/null 2>&1; then
    sudo dnf update -y
    sudo dnf install -y docker curl
    sudo systemctl enable --now docker
    sudo usermod -aG docker "$USER"
    sudo mkdir -p /usr/local/lib/docker/cli-plugins
    sudo curl -SL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-$(uname -m)" \
        -o /usr/local/lib/docker/cli-plugins/docker-compose
    sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
elif command -v yum >/dev/null 2>&1; then
    sudo yum update -y
    sudo yum install -y docker curl
    sudo systemctl enable --now docker
    sudo usermod -aG docker "$USER"
    sudo mkdir -p /usr/local/lib/docker/cli-plugins
    sudo curl -SL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-$(uname -m)" \
        -o /usr/local/lib/docker/cli-plugins/docker-compose
    sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
fi

echo "Docker setup complete! Log out and log back in (or run: newgrp docker) so group changes take effect."

#!/usr/bin/env bash
set -euo pipefail

# Ubuntu 24.04 LTS EC2 Bootstrap for WinterShift (run only after cost approval)
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg ufw certbot

# Install Docker Engine + Compose plugin
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu noble stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

# Host Firewall (block 5432 & 8000 publicly)
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

echo "Bootstrap complete. Copy .env and run: docker compose up -d --build"

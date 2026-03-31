FROM python:3.11-slim

WORKDIR /app

# Installation des dépendances système nécessaires pour psycopg2
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# On expose le port 5000 (Flask)
EXPOSE 5000

# Commande pour lancer l'application avec eventlet pour SocketIO
CMD ["python", "app/app.py"]

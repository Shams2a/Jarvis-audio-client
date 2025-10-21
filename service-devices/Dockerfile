FROM python:3.11-slim

WORKDIR /app

# Copier les requirements
COPY services/service-devices/requirements.txt .

# Installer les dépendances
RUN pip install --no-cache-dir -r requirements.txt

# Copier le dossier shared
COPY shared /app/shared

# Copier le code du service
COPY services/service-devices /app

# Exposer le port
EXPOSE 8000

# Commande de démarrage
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

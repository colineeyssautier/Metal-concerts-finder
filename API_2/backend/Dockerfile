# Utilisation d'une image Python stable et légère
FROM python:3.11-slim

# Définition du répertoire de travail
WORKDIR /app

# Installation des dépendances système pour SQLite et les performances
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libsqlite3-dev \
    && rm -rf /var/lib/apt/lists/*

# Copie des dépendances en premier pour optimiser le cache Docker
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- CRITIQUE : L'ÉTAPE MANQUANTE ---
# On crée le dossier qui va recevoir le volume de données. 
# Sans ce dossier, ton point de montage dans fly.toml risque de foirer.
RUN mkdir -p /app/data

# Copie du reste du code de l'API
COPY . .

# Exposition du port (Fly utilise 8080 par défaut)
EXPOSE 8080

# Commande de lancement de FastAPI
# --host 0.0.0.0 est OBLIGATOIRE (pour écouter le trafic externe)
# --port 8080 doit correspondre à ton fly.toml
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]

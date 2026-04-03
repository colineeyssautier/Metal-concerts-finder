# 🛠️ Configuration rapide du projet

## Si vous récupérez ce projet (ou après nettoyage)

### 1️⃣ Créer l'environnement virtuel Python
```bash
python -m venv .venv
```

### 2️⃣ Activer l'environnement
**Windows PowerShell:**
```powershell
.venv\Scripts\Activate.ps1
```

**Windows CMD:**
```cmd
.venv\Scripts\activate.bat
```

### 3️⃣ Installer les dépendances
```bash
pip install -r API_2/backend/requirements.txt
```

### 4️⃣ Configurer les clés API
```bash
# Copier le template
copy API_2\backend\.env.example API_2\backend\.env

# Éditer .env et ajouter vos vraies clés
```

### 5️⃣ La base de données se créera automatiquement
Au premier lancement de `main.py`, SQLAlchemy créera `concerts.db` automatiquement.

### 6️⃣ Lancer le serveur
```bash
cd API_2/backend
python main.py
```

---

## ⚠️ Fichiers JAMAIS à partager
Ces fichiers sont automatiquement ignorés par `.gitignore`:
- ✅ `.venv/` - Se recrée avec la commande 1
- ✅ `__pycache__/` - Se recrée automatiquement par Python  
- ✅ `concerts.db` - Se recrée au premier lancement
- ✅ `.env` - Contient VOS clés secrètes (utiliser .env.example)

## 📦 Ce qui est partagé
- ✅ Code source (.py, .js, .html, .css)
- ✅ `requirements.txt` - Liste des dépendances
- ✅ `.env.example` - Template de configuration
- ✅ Documentation (.md)

---

## 🎯 Temps de recréation totale
**~2 minutes** pour tout recréer depuis zéro !

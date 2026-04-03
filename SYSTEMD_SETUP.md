# Setup Systemd Service for Production

Ce guide explique comment configurer le backend Metal Concert Finder pour démarrer automatiquement sur un serveur Linux avec systemd.

## Prérequis

- Serveur Linux avec systemd (Ubuntu 16.04+, Debian 8+, CentOS 7+, etc.)
- Accès root ou sudo
- Le projet cloné dans `/home/user/METAL_WEBSITE_COMPLET/` (adapter le chemin selon votre setup)

## Installation

### 1. **Adapter le fichier de service**

Ouvrir `metal-backend.service` et remplacer les chemins :

```bash
# AVANT (exemple)
WorkingDirectory=/home/user/METAL_WEBSITE_COMPLET/API_2/backend
Environment="PATH=/home/user/METAL_WEBSITE_COMPLET/.venv/bin"
ExecStart=/home/user/METAL_WEBSITE_COMPLET/.venv/bin/python main.py

# APRÈS (votre serveur)
WorkingDirectory=/chemin/réel/METAL_WEBSITE_COMPLET/API_2/backend
Environment="PATH=/chemin/réel/METAL_WEBSITE_COMPLET/.venv/bin"
ExecStart=/chemin/réel/METAL_WEBSITE_COMPLET/.venv/bin/python main.py
```

⚠️ **Remplacer aussi l'utilisateur** (`User=www-data`) selon votre serveur (peut être `www-data`, `ubuntu`, `app`, etc.)

### 2. **Copier le fichier service**

```bash
sudo cp metal-backend.service /etc/systemd/system/
sudo chmod 644 /etc/systemd/system/metal-backend.service
```

### 3. **Recharger systemd**

```bash
sudo systemctl daemon-reload
```

### 4. **Activer et démarrer le service**

```bash
# Démarrer maintenant
sudo systemctl start metal-backend

# Vérifier le statut
sudo systemctl status metal-backend

# Activer au boot automatiquement
sudo systemctl enable metal-backend
```

## Commandes utiles

### Vérifier que le service tourne

```bash
sudo systemctl status metal-backend
```

### Voir les logs en temps réel

```bash
sudo journalctl -u metal-backend -f
```

### Arrêter le service

```bash
sudo systemctl stop metal-backend
```

### Redémarrer le service

```bash
sudo systemctl restart metal-backend
```

### Voir les logs complets

```bash
sudo journalctl -u metal-backend -n 100
```

## Vérifier le fonctionnement

1. **Rebooter le serveur**
   ```bash
   sudo reboot
   ```

2. **Après le reboot, vérifier que le backend tourne**
   ```bash
   sudo systemctl status metal-backend
   ```

3. **Tester l'API**
   ```bash
   curl http://127.0.0.1:8000/api/concerts/upcoming
   ```

## Dépannage

### Le service ne démarre pas

```bash
# Voir le status
sudo systemctl status metal-backend

# Voir les erreurs
sudo journalctl -u metal-backend -n 50
```

### Les chemins Python ne sont pas trouvés

Vérifier que le chemin vérifie vers le bon venv :
```bash
ls -la /home/user/METAL_WEBSITE_COMPLET/.venv/bin/python
```

Si différent, adapter dans le `.service`.

### Le process tourne mais l'API ne répond pas

Vérifier que le port 8000 est accessible :
```bash
netstat -tlnp | grep 8000
```

## Configuration avancée (optionnel)

### Ajouter un limite de mémoire

Dans le fichier `.service`, ajouter sous `[Service]`:

```ini
MemoryMax=512M
```

### Configurer les ulimits

```ini
[Service]
LimitNOFILE=65536
LimitNPROC=1024
```

### Ajouter un timeout avant redémarrage

```ini
RestartSec=30  # au lieu de 10, attendre 30s avant relancer
```

---

**Notes importantes :**
- Le backend se relancera automatiquement toutes les 10s s'il crash
- Les logs sont sauvegardés dans journald (systemd journal)
- En cas de mise à jour du code, utiliser `sudo systemctl restart metal-backend`
- Mettre à jour les permissions des fichiers si le backend ne peut pas écrire (ex: `concerts.db`)

#!/bin/bash
# Script d'installation automatique du service systemd
# Usage: sudo bash setup_systemd.sh

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}=== Metal Concert Finder - Systemd Setup ===${NC}\n"

# 1. Demander le chemin du projet
read -p "Chemin complet du projet (ex: /home/user/METAL_WEBSITE_COMPLET): " PROJECT_PATH

if [ ! -d "$PROJECT_PATH" ]; then
    echo -e "${RED}❌ Le chemin '$PROJECT_PATH' n'existe pas${NC}"
    exit 1
fi

if [ ! -f "$PROJECT_PATH/metal-backend.service" ]; then
    echo -e "${RED}❌ metal-backend.service non trouvé dans $PROJECT_PATH${NC}"
    exit 1
fi

# 2. Demander l'utilisateur systemd
read -p "Utilisateur Linux pour le service (ex: www-data, ubuntu): " SERVICE_USER

# 3. Vérifier que l'utilisateur existe
if ! id "$SERVICE_USER" &>/dev/null; then
    echo -e "${RED}❌ L'utilisateur '$SERVICE_USER' n'existe pas${NC}"
    exit 1
fi

# 4. Adapter le fichier service aux chemins réels
VENV_PATH="$PROJECT_PATH/.venv/bin"
BACKEND_PATH="$PROJECT_PATH/API_2/backend"

if [ ! -f "$VENV_PATH/python" ]; then
    echo -e "${RED}❌ Venv Python non trouvé à $VENV_PATH${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Configuration trouvée${NC}"
echo "  - Projet: $PROJECT_PATH"
echo "  - Utilisateur: $SERVICE_USER"
echo "  - Venv: $VENV_PATH"
echo "  - Backend: $BACKEND_PATH"
echo ""

# 5. Créer le fichier service final
SERVICE_FILE_TEMP=$(mktemp)
sed "s|/home/user/METAL_WEBSITE_COMPLET|$PROJECT_PATH|g" "$PROJECT_PATH/metal-backend.service" | \
sed "s|User=www-data|User=$SERVICE_USER|g" > "$SERVICE_FILE_TEMP"

# 6. Copier vers systemd
echo -e "${YELLOW}📋 Installation du service systemd...${NC}"
sudo cp "$SERVICE_FILE_TEMP" /etc/systemd/system/metal-backend.service
sudo chmod 644 /etc/systemd/system/metal-backend.service

# 7. Recharger systemd
sudo systemctl daemon-reload

# 8. Donner les permissions au fichier de base de données
sudo chown -R "$SERVICE_USER:$SERVICE_USER" "$BACKEND_PATH"
sudo chmod 755 "$BACKEND_PATH"

echo -e "${GREEN}✅ Service installé avec succès !${NC}\n"

# 9. Proposer de démarrer le service
read -p "Démarrer le service maintenant ? (y/n): " -n 1 -r
echo  
if [[ $REPLY =~ ^[Yy]$ ]]; then
    sudo systemctl start metal-backend
    echo -e "${GREEN}✅ Service démarré${NC}\n"
    
    sleep 2
    
    echo -e "${YELLOW}Statut du service:${NC}"
    sudo systemctl status metal-backend --no-pager
    
    echo ""
    echo -e "${YELLOW}Test de l'API:${NC}"
    curl -s http://127.0.0.1:8000/api/concerts/upcoming | head -c 100
    echo "..."
else
    echo -e "${YELLOW}⚠️  Démarrage manuel nécessaire:${NC}"
    echo "  sudo systemctl start metal-backend"
fi

# 10. Proposer d'activer au boot
read -p "Activer le service au boot ? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    sudo systemctl enable metal-backend
    echo -e "${GREEN}✅ Service activé au boot${NC}"
fi

echo -e "\n${GREEN}=== Installation terminée ===${NC}"
echo -e "Commandes utiles:"
echo "  sudo systemctl status metal-backend    # Vérifier le statut"
echo "  sudo journalctl -u metal-backend -f    # Voir les logs"
echo "  sudo systemctl restart metal-backend   # Redémarrer"

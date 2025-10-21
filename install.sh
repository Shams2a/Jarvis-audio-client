#!/bin/bash
# Script d'installation du client audio Jarvis pour Raspberry Pi

set -e

echo "🚀 Installation du client audio Jarvis pour Raspberry Pi"
echo "=========================================================="

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Vérifier qu'on est sur Linux
if [[ "$OSTYPE" != "linux-gnu"* ]]; then
    echo -e "${RED}❌ Ce script doit être exécuté sur Linux (Raspberry Pi)${NC}"
    exit 1
fi

# Vérifier les droits root pour certaines opérations
if [[ $EUID -ne 0 ]] && [[ "$1" != "--no-service" ]]; then
    echo -e "${YELLOW}⚠️  Certaines opérations nécessitent les droits root${NC}"
    echo "   Relancez avec: sudo $0"
    echo "   Ou utilisez: $0 --no-service (sans installation systemd)"
fi

# 1. Installer les dépendances système
echo ""
echo "📦 Installation des dépendances système..."
sudo apt-get update
sudo apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    portaudio19-dev \
    python3-pyaudio \
    alsa-utils \
    git \
    libopus0 \
    libopus-dev \
    pkg-config

echo ""
echo "✅ Dépendances système installées"
echo "   • PortAudio (capture/playback audio)"
echo "   • ALSA (drivers audio)"
echo "   • Opus (compression audio)"

# 2. Créer un environnement virtuel
echo ""
echo "🐍 Création de l'environnement virtuel Python..."
INSTALL_DIR="/opt/jarvis-client"
sudo mkdir -p "$INSTALL_DIR"
sudo chown $USER:$USER "$INSTALL_DIR"

python3 -m venv "$INSTALL_DIR/venv"
source "$INSTALL_DIR/venv/bin/activate"

# 3. Installer le package Python
echo ""
echo "📥 Installation du package Python..."
pip install --upgrade pip
pip install -e .

# 4. Créer les répertoires de configuration
echo ""
echo "📁 Création des répertoires de configuration..."
mkdir -p ~/.jarvis_client
mkdir -p /var/log

# 5. Créer un fichier de configuration par défaut
echo ""
echo "⚙️  Création de la configuration par défaut..."

cat > ~/.jarvis_client/config.json <<EOF
{
  "device_name": "Raspberry Pi Audio Client",
  "device_type": "combo",
  "location": "Salon",
  "manufacturer": "Raspberry Pi",
  "model": "4B",
  "jarvis_host": "192.168.1.100",
  "service_devices_port": 8000,
  "service_voice_port": 8010,
  "sample_rate": 16000,
  "channels": 1,
  "chunk_size": 1024,
  "format": "pcm16",
  "use_opus_compression": true,
  "enable_wake_word": true,
  "wake_words": ["jarvis"],
  "energy_threshold": 0.05,
  "use_porcupine": false,
  "porcupine_access_key": null,
  "heartbeat_interval": 30
}
EOF

echo -e "${GREEN}✅ Configuration créée dans ~/.jarvis_client/config.json${NC}"
echo -e "${YELLOW}⚠️  Modifiez jarvis_host pour pointer vers votre serveur Jarvis${NC}"
echo ""
echo "📋 Nouvelles fonctionnalités disponibles (v1.2.0):"
echo "   • Compression Opus (activée par défaut)"
echo "   • VAD - Détection auto fin de parole"
echo "   • Multi-room audio"
echo "   • WebSocket pairing (vs polling)"
echo "   • Authentification JWT"
echo ""
echo "Pour activer Porcupine (wake-word production):"
echo "   1. Obtenez une clé API: https://console.picovoice.ai/"
echo "   2. jarvis-client config --set use_porcupine=true"
echo "   3. jarvis-client config --set porcupine_access_key=YOUR_KEY"

# 6. Installer le service systemd (si root)
if [[ $EUID -eq 0 ]] && [[ "$1" != "--no-service" ]]; then
    echo ""
    echo "🔧 Installation du service systemd..."

    cat > /etc/systemd/system/jarvis-client.service <<EOF
[Unit]
Description=Jarvis Audio Client
After=network.target sound.target

[Service]
Type=simple
User=$SUDO_USER
WorkingDirectory=$INSTALL_DIR
ExecStart=$INSTALL_DIR/venv/bin/jarvis-client run
Restart=always
RestartSec=10
StandardOutput=append:/var/log/jarvis_client.log
StandardError=append:/var/log/jarvis_client.log

# Limites de ressources
LimitNOFILE=65536
LimitNPROC=4096

[Install]
WantedBy=multi-user.target
EOF

    # Recharger systemd
    systemctl daemon-reload

    echo -e "${GREEN}✅ Service systemd installé${NC}"
    echo ""
    echo "Pour démarrer le service:"
    echo "  sudo systemctl start jarvis-client"
    echo ""
    echo "Pour activer au démarrage:"
    echo "  sudo systemctl enable jarvis-client"
    echo ""
    echo "Pour voir les logs:"
    echo "  sudo journalctl -u jarvis-client -f"
fi

# 7. Test de configuration audio
echo ""
echo "🎤 Test de la configuration audio..."
echo "Périphériques d'enregistrement disponibles:"
arecord -l || echo "Aucun périphérique d'enregistrement trouvé"

echo ""
echo "Périphériques de lecture disponibles:"
aplay -l || echo "Aucun périphérique de lecture trouvé"

# 8. Instructions finales
echo ""
echo "=========================================================="
echo -e "${GREEN}✅ Installation terminée!${NC}"
echo "=========================================================="
echo ""
echo "📋 Prochaines étapes:"
echo ""
echo "1. Configurez votre serveur Jarvis:"
echo "   jarvis-client config --set jarvis_host=<IP_DE_VOTRE_SERVEUR>"
echo ""
echo "2. Appairez l'appareil avec Jarvis:"
echo "   jarvis-client pair"
echo ""
echo "3. Testez l'audio:"
echo "   jarvis-client test-audio"
echo ""
echo "4. Démarrez le client:"
echo "   jarvis-client run"
echo ""
echo "   OU en mode service:"
echo "   sudo systemctl start jarvis-client"
echo ""
echo "5. Vérifiez le statut:"
echo "   jarvis-client status"
echo ""
echo "=========================================================="
echo ""
echo "📚 Documentation complète: README.md"
echo "🐛 Bugs/Support: https://github.com/yourusername/jarvis-audio-client/issues"
echo ""

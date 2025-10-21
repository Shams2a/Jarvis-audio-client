#!/bin/bash
# Script de vérification production pour Jarvis Audio Client

echo "╔════════════════════════════════════════════════════════════╗"
echo "║  Vérification Production - Jarvis Audio Client v1.2.0      ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo ""

ERRORS=0
WARNINGS=0

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

function check_pass() {
    echo -e "${GREEN}✅ $1${NC}"
}

function check_fail() {
    echo -e "${RED}❌ $1${NC}"
    ((ERRORS++))
}

function check_warn() {
    echo -e "${YELLOW}⚠️  $1${NC}"
    ((WARNINGS++))
}

function check_info() {
    echo -e "${BLUE}ℹ️  $1${NC}"
}

# ============================================================================
# 1. FICHIERS CLIENT
# ============================================================================

echo "📦 Vérification des fichiers client..."
echo ""

CLIENT_FILES=(
    "client_raspberry/__init__.py"
    "client_raspberry/config.py"
    "client_raspberry/pairing.py"
    "client_raspberry/audio_capture.py"
    "client_raspberry/audio_playback.py"
    "client_raspberry/voice_client.py"
    "client_raspberry/wake_word.py"
    "client_raspberry/vad.py"
    "client_raspberry/audio_codec.py"
    "client_raspberry/multi_room.py"
    "client_raspberry/main.py"
    "client_raspberry/cli.py"
    "client_raspberry/requirements.txt"
)

for file in "${CLIENT_FILES[@]}"; do
    if [ -f "$file" ]; then
        check_pass "$file"
    else
        check_fail "$file MANQUANT"
    fi
done

# ============================================================================
# 2. FICHIERS SERVEUR
# ============================================================================

echo ""
echo "🖥️  Vérification des fichiers serveur..."
echo ""

SERVER_FILES=(
    "service-devices/app/middleware/auth.py"
    "service-devices/app/middleware/__init__.py"
    "service-devices/app/services/pairing_websocket.py"
    "service-devices/app/services/audio_group_manager.py"
    "service-devices/app/routes/pairing_ws.py"
    "service-devices/app/routes/audio_groups.py"
    "service-devices/app/models/audio_group.py"
)

for file in "${SERVER_FILES[@]}"; do
    if [ -f "$file" ]; then
        check_pass "$file"
    else
        check_fail "$file MANQUANT"
    fi
done

# ============================================================================
# 3. SCRIPTS D'INSTALLATION
# ============================================================================

echo ""
echo "🔧 Vérification des scripts d'installation..."
echo ""

if [ -f "install.sh" ]; then
    check_pass "install.sh"

    # Vérifier que libopus est dans les dépendances
    if grep -q "libopus" install.sh; then
        check_pass "  └─ Dépendances Opus présentes"
    else
        check_fail "  └─ Dépendances Opus MANQUANTES"
    fi

    # Vérifier la config par défaut
    if grep -q "use_opus_compression" install.sh; then
        check_pass "  └─ Configuration v1.2 à jour"
    else
        check_warn "  └─ Configuration ancienne version"
    fi
else
    check_fail "install.sh MANQUANT"
fi

if [ -f "setup.py" ]; then
    check_pass "setup.py"

    # Vérifier la version
    if grep -q "version=\"1.2.0\"" setup.py; then
        check_pass "  └─ Version 1.2.0"
    else
        check_warn "  └─ Version non mise à jour"
    fi

    # Vérifier webrtcvad et opuslib
    if grep -q "webrtcvad" setup.py && grep -q "opuslib" setup.py; then
        check_pass "  └─ Dépendances complètes"
    else
        check_fail "  └─ Dépendances MANQUANTES"
    fi
else
    check_fail "setup.py MANQUANT"
fi

# ============================================================================
# 4. DOCUMENTATION
# ============================================================================

echo ""
echo "📚 Vérification de la documentation..."
echo ""

DOC_FILES=(
    "README.md"
    "IMPROVEMENTS.md"
    "ADVANCED_FEATURES.md"
    "CHANGELOG.md"
)

for file in "${DOC_FILES[@]}"; do
    if [ -f "$file" ]; then
        check_pass "$file"
    else
        check_warn "$file manquant"
    fi
done

# ============================================================================
# 5. DÉPENDANCES PYTHON
# ============================================================================

echo ""
echo "🐍 Vérification des dépendances Python..."
echo ""

if [ -f "client_raspberry/requirements.txt" ]; then
    REQUIRED_DEPS=("pyaudio" "websockets" "numpy" "pydantic" "requests" "webrtcvad" "opuslib")

    for dep in "${REQUIRED_DEPS[@]}"; do
        if grep -q "$dep" client_raspberry/requirements.txt; then
            check_pass "$dep"
        else
            check_fail "$dep MANQUANT dans requirements.txt"
        fi
    done
fi

# ============================================================================
# 6. TESTS
# ============================================================================

echo ""
echo "🧪 Vérification des scripts de test..."
echo ""

if [ -f "test_improvements.py" ]; then
    check_pass "test_improvements.py"
else
    check_warn "test_improvements.py manquant"
fi

# ============================================================================
# 7. FONCTIONNALITÉS PRODUCTION
# ============================================================================

echo ""
echo "🚀 Vérification des fonctionnalités production..."
echo ""

# WebSocket Pairing
if grep -q "wait_pairing_websocket" client_raspberry/pairing.py; then
    check_pass "WebSocket Pairing"
else
    check_fail "WebSocket Pairing MANQUANT"
fi

# JWT Auth
if [ -f "service-devices/app/middleware/auth.py" ]; then
    check_pass "Authentification JWT"
else
    check_fail "Authentification JWT MANQUANTE"
fi

# Multi-room
if [ -f "client_raspberry/multi_room.py" ]; then
    check_pass "Multi-room Audio"
else
    check_fail "Multi-room Audio MANQUANT"
fi

# VAD
if [ -f "client_raspberry/vad.py" ]; then
    check_pass "VAD (Voice Activity Detection)"
else
    check_fail "VAD MANQUANT"
fi

# Opus
if [ -f "client_raspberry/audio_codec.py" ]; then
    check_pass "Compression Opus"
else
    check_fail "Compression Opus MANQUANTE"
fi

# Porcupine
if grep -q "PorcupineWakeWordDetector" client_raspberry/wake_word.py; then
    check_pass "Porcupine Wake-word"
else
    check_warn "Porcupine Wake-word manquant"
fi

# ============================================================================
# 8. INTÉGRATION
# ============================================================================

echo ""
echo "🔗 Vérification de l'intégration..."
echo ""

# Vérifier que main.py importe multi_room
if grep -q "from .multi_room import" client_raspberry/main.py; then
    check_pass "Multi-room intégré dans main.py"
else
    check_fail "Multi-room NON intégré"
fi

# Vérifier que main.py importe vad
if grep -q "from .vad import" client_raspberry/main.py; then
    check_pass "VAD intégré dans main.py"
else
    check_fail "VAD NON intégré"
fi

# Vérifier que main.py importe audio_codec
if grep -q "from .audio_codec import" client_raspberry/main.py; then
    check_pass "Codec intégré dans main.py"
else
    check_fail "Codec NON intégré"
fi

# Vérifier que service main.py enregistre les routes
if grep -q "pairing_ws_router" service-devices/app/main.py; then
    check_pass "Routes WebSocket pairing enregistrées"
else
    check_fail "Routes WebSocket pairing NON enregistrées"
fi

if grep -q "audio_groups_router" service-devices/app/main.py; then
    check_pass "Routes multi-room enregistrées"
else
    check_fail "Routes multi-room NON enregistrées"
fi

# ============================================================================
# RÉSUMÉ
# ============================================================================

echo ""
echo "════════════════════════════════════════════════════════════"
echo "                        RÉSUMÉ"
echo "════════════════════════════════════════════════════════════"
echo ""

if [ $ERRORS -eq 0 ] && [ $WARNINGS -eq 0 ]; then
    echo -e "${GREEN}✅ PRODUCTION READY !${NC}"
    echo ""
    echo "Tous les fichiers et fonctionnalités sont présents."
    echo "Le système est prêt pour le déploiement."
    exit 0
elif [ $ERRORS -eq 0 ]; then
    echo -e "${YELLOW}⚠️  PRODUCTION READY avec avertissements${NC}"
    echo ""
    echo -e "Erreurs:        ${GREEN}0${NC}"
    echo -e "Avertissements: ${YELLOW}$WARNINGS${NC}"
    echo ""
    echo "Le système peut être déployé, mais certains éléments"
    echo "optionnels sont manquants."
    exit 0
else
    echo -e "${RED}❌ NOT PRODUCTION READY${NC}"
    echo ""
    echo -e "Erreurs:        ${RED}$ERRORS${NC}"
    echo -e "Avertissements: ${YELLOW}$WARNINGS${NC}"
    echo ""
    echo "Corrigez les erreurs avant le déploiement."
    exit 1
fi

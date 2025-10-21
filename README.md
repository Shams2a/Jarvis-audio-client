# Jarvis Audio Client pour Raspberry Pi

Client audio léger pour Raspberry Pi permettant de capturer et diffuser de l'audio vers le système Jarvis.

## 🌟 Fonctionnalités

- ✅ **Capture audio** depuis microphone
- ✅ **Diffusion audio** (TTS) via haut-parleur
- ✅ **Détection de wake-word** locale ("Jarvis")
  - 🆕 **Support Porcupine** (>95% précision, <1% faux positifs)
  - Fallback sur détection basique si Porcupine indisponible
- ✅ **Streaming WebSocket** bidirectionnel
  - 🆕 **Compression Opus** (~90% réduction bande passante)
  - Fallback sur PCM16 si Opus indisponible
- ✅ **Pairing sécurisé** avec code PIN
  - 🆕 **Endpoint de vérification** automatique du statut
- ✅ **Auto-reconnexion** en cas de perte de connexion
- ✅ **Service systemd** pour exécution automatique
- ✅ **Heartbeat** pour monitoring de l'appareil
- 🆕 **VAD (Voice Activity Detection)** - Détection automatique de fin de parole
  - Plus de limite arbitraire de 5 secondes
  - Adaptation dynamique à la longueur des phrases

## 📋 Prérequis

- **Raspberry Pi** (testé sur Pi 3B+ et 4)
- **Python 3.9+**
- **Microphone USB** ou carte son avec micro
- **Haut-parleur** ou sortie audio
- **Serveur Jarvis** accessible sur le réseau

## 🚀 Installation rapide

### 1. Télécharger le projet

```bash
git clone https://github.com/yourusername/jarvis-audio-client.git
cd jarvis-audio-client
```

### 2. Exécuter le script d'installation

```bash
chmod +x install.sh
sudo ./install.sh
```

Le script va :
- Installer les dépendances système (PortAudio, ALSA, etc.)
- Créer un environnement virtuel Python
- Installer le package `jarvis-client`
- Créer la configuration par défaut
- Installer le service systemd (optionnel)

### 3. Configuration

Éditez la configuration pour pointer vers votre serveur Jarvis :

```bash
jarvis-client config --set jarvis_host=192.168.1.100
```

Autres paramètres configurables :

```bash
# Changer le nom de l'appareil
jarvis-client config --set device_name="Raspberry Pi Cuisine"

# Changer la localisation
jarvis-client config --set location="Cuisine"

# Activer/désactiver le wake-word
jarvis-client config --set enable_wake_word=true

# Changer le seuil d'énergie pour la détection vocale
jarvis-client config --set energy_threshold=0.05
```

### 4. Pairing avec Jarvis

```bash
jarvis-client pair
```

Un code PIN sera affiché. Entrez-le dans l'interface web de Jarvis pour confirmer le pairing.

```
==================================================
   CODE PIN DE PAIRING: ABC123
==================================================
Entrez ce code dans l'interface Jarvis
==================================================
```

### 5. Test audio

Vérifiez que l'audio fonctionne :

```bash
jarvis-client test-audio
```

### 6. Démarrage

#### Mode manuel (test)

```bash
jarvis-client run
```

#### Mode service (production)

```bash
# Démarrer le service
sudo systemctl start jarvis-client

# Activer au démarrage
sudo systemctl enable jarvis-client

# Voir les logs
sudo journalctl -u jarvis-client -f

# Arrêter le service
sudo systemctl stop jarvis-client
```

## 📖 Utilisation

### Commandes CLI

```bash
# Afficher le statut
jarvis-client status

# Gérer le pairing
jarvis-client pair
jarvis-client unpair

# Configuration
jarvis-client config                    # Afficher toute la config
jarvis-client config --show device_name # Afficher une valeur
jarvis-client config --set key=value    # Modifier une valeur

# Démarrer le client
jarvis-client run

# Tester l'audio
jarvis-client test-audio
```

### Workflow typique

1. **Détection du wake-word** : Le client écoute en permanence le wake-word ("Jarvis")
2. **Capture audio** : Après détection, capture ~5s d'audio
3. **Envoi au serveur** : L'audio est envoyé au service-voice via WebSocket
4. **Transcription** : Le serveur transcrit la parole (STT)
5. **Réponse TTS** : Le serveur renvoie une réponse audio (TTS)
6. **Lecture audio** : Le client joue la réponse

## 🔧 Configuration avancée

### Fichier de configuration

Emplacement : `~/.jarvis_client/config.json`

```json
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
  "enable_wake_word": true,
  "wake_words": ["jarvis"],
  "energy_threshold": 0.05,
  "heartbeat_interval": 30
}
```

### Wake-word avec Porcupine (Optionnel)

Pour une meilleure détection de wake-word, utilisez Porcupine de Picovoice :

```bash
# Installer Porcupine
pip install pvporcupine

# Obtenir une clé API gratuite sur https://console.picovoice.ai/
```

Modifiez le code dans `wake_word.py` pour utiliser `PorcupineWakeWordDetector` au lieu de `WakeWordDetector`.

### Configuration audio

#### Lister les périphériques audio

```bash
# Périphériques d'enregistrement
arecord -l

# Périphériques de lecture
aplay -l
```

#### Définir le périphérique par défaut

Éditez `/etc/asound.conf` ou `~/.asoundrc` :

```
pcm.!default {
    type hw
    card 1
    device 0
}
```

#### Tester le microphone

```bash
# Enregistrer 5 secondes
arecord -d 5 -f cd test.wav

# Lire l'enregistrement
aplay test.wav
```

## 🏗️ Architecture

```
client_raspberry/
├── config.py           # Configuration
├── pairing.py          # Gestion du pairing
├── audio_capture.py    # Capture audio (microphone)
├── audio_playback.py   # Lecture audio (haut-parleur)
├── voice_client.py     # Client WebSocket
├── wake_word.py        # Détection wake-word
├── main.py             # Application principale
└── cli.py              # Interface CLI
```

### Flux de données

```
Microphone
    ↓
AudioCapture (PyAudio)
    ↓
WakeWordDetector (détection locale)
    ↓
VoiceClient (WebSocket)
    ↓
service-voice (Jarvis)
    ↓ (STT)
Transcription
    ↓ (TTS)
VoiceClient
    ↓
AudioPlayback
    ↓
Haut-parleur
```

## 🐛 Dépannage

### Le microphone ne fonctionne pas

```bash
# Vérifier les périphériques
arecord -l

# Tester le micro
arecord -d 3 test.wav && aplay test.wav

# Vérifier les volumes
alsamixer
```

### Erreur "PortAudio not found"

```bash
sudo apt-get install portaudio19-dev python3-pyaudio
```

### Le pairing échoue

1. Vérifiez que le serveur Jarvis est accessible :
   ```bash
   ping <IP_JARVIS>
   curl http://<IP_JARVIS>:8000/health
   ```

2. Vérifiez les logs :
   ```bash
   jarvis-client run  # Mode verbeux
   ```

### Le wake-word ne se déclenche pas

1. Ajustez le seuil d'énergie :
   ```bash
   jarvis-client config --set energy_threshold=0.03  # Plus sensible
   ```

2. Vérifiez le volume du microphone :
   ```bash
   alsamixer  # Augmenter "Capture"
   ```

### Logs

```bash
# Logs du service systemd
sudo journalctl -u jarvis-client -f

# Logs manuels
tail -f /var/log/jarvis_client.log
```

## 🔐 Sécurité

- Les tokens de pairing sont stockés dans `~/.jarvis_client/config.json`
- Protégez ce fichier : `chmod 600 ~/.jarvis_client/config.json`
- Les communications WebSocket peuvent être sécurisées avec WSS (à configurer côté serveur)

## 🚀 Optimisations Raspberry Pi

### Désactiver le Bluetooth (si non utilisé)

```bash
# Éditer /boot/config.txt
sudo nano /boot/config.txt

# Ajouter
dtoverlay=disable-bt

# Redémarrer
sudo reboot
```

### Réduire la latence audio

```bash
# Éditer /boot/config.txt
sudo nano /boot/config.txt

# Ajouter
audio_pwm_mode=2
```

### Overclock (Raspberry Pi 4)

```bash
# Éditer /boot/config.txt
over_voltage=6
arm_freq=2000
```

## 📊 Monitoring

Le client envoie un heartbeat toutes les 30 secondes au service-devices. Vous pouvez monitorer l'état de l'appareil depuis l'interface Jarvis.

## 🆕 Nouvelles fonctionnalités

### Porcupine Wake-word (Production-ready)

Remplace la détection basique par un modèle ML professionnel :

```bash
# 1. Obtenir clé API gratuite sur https://console.picovoice.ai/
# 2. Installer
pip install pvporcupine

# 3. Configurer
jarvis-client config --set use_porcupine=true
jarvis-client config --set porcupine_access_key="YOUR_API_KEY"
```

**Avantages** : Précision >95%, <1% faux positifs, wake-words personnalisables

### VAD - Détection automatique de fin de parole

Plus besoin de limite de 5 secondes ! Le VAD détecte automatiquement quand vous avez fini de parler.

```bash
pip install webrtcvad
```

Ajustez la sensibilité dans `config.py` si nécessaire (800ms de silence par défaut).

### Compression Opus (~90% réduction)

Réduit drastiquement la bande passante sans perte de qualité perceptible :

```bash
pip install opuslib

jarvis-client config --set use_opus_compression=true
```

**Gain** : 1 minute d'audio passe de 1.92 MB (PCM16) à 180 KB (Opus) !

Pour plus de détails, voir [IMPROVEMENTS.md](IMPROVEMENTS.md).

## 🤝 Contribution

Les contributions sont les bienvenues !

1. Fork le projet
2. Créez une branche (`git checkout -b feature/AmazingFeature`)
3. Committez vos changements (`git commit -m 'Add AmazingFeature'`)
4. Push vers la branche (`git push origin feature/AmazingFeature`)
5. Ouvrez une Pull Request

## 📝 Licence

MIT License - voir le fichier `LICENSE`

## 🙏 Remerciements

- [PyAudio](https://people.csail.mit.edu/hubert/pyaudio/) pour la capture/lecture audio
- [Picovoice Porcupine](https://picovoice.ai/platform/porcupine/) pour la détection de wake-word
- [FastAPI](https://fastapi.tiangolo.com/) pour l'architecture serveur Jarvis

## 📞 Support

- 🐛 Issues : https://github.com/yourusername/jarvis-audio-client/issues
- 📧 Email : support@jarvis-project.com
- 💬 Discord : https://discord.gg/jarvis

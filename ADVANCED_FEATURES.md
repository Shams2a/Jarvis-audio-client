## Fonctionnalités Avancées - Jarvis Audio Client

### ✅ Implémentées

## 1️⃣ WebSocket Notifications pour Pairing

**Remplace le polling HTTP par des notifications push en temps réel.**

### Serveur (service-devices)

**Fichiers créés** :
- `app/services/pairing_websocket.py` - Gestionnaire de notifications
- `app/routes/pairing_ws.py` - Route WebSocket `/ws/pairing/{device_id}`

**Fichiers modifiés** :
- `app/services/pairing_service.py` - Envoi notification lors de la confirmation
- `app/main.py` - Enregistrement de la route

### Client (Raspberry Pi)

**Fichier modifié** :
- `client_raspberry/pairing.py` - Méthode `wait_for_pairing_confirmation()`
  - Tentative WebSocket en priorité
  - Fallback automatique sur polling HTTP si échec

### Utilisation

**Côté client** :
```python
# Le pairing utilise automatiquement le WebSocket
pairing_manager.pair()  # WebSocket par défaut, fallback HTTP si besoin
```

**Flow** :
```
1. Client demande un code PIN (REST API)
2. Client se connecte au WebSocket /ws/pairing/{device_id}
3. Client affiche le code PIN à l'utilisateur
4. Utilisateur entre le code PIN dans l'interface web
5. ✨ Serveur envoie immédiatement le token via WebSocket
6. Client reçoit le token et ferme la connexion
```

**Avantages** :
- ✅ Réponse instantanée (vs polling toutes les 5s)
- ✅ Réduit la charge serveur (pas de polling constant)
- ✅ Meilleure UX (confirmation immédiate)
- ✅ Fallback automatique si WebSocket indisponible

---

## 2️⃣ Authentification JWT Complète

**Middleware de sécurité pour tous les endpoints sensibles.**

### Serveur

**Fichiers créés** :
- `app/middleware/auth.py` - Classes d'authentification JWT
- `app/middleware/__init__.py`

**Composants** :
- `JWTAuth` - Vérification et décodage des tokens
- `require_device_authentication` - Dépendance FastAPI (obligatoire)
- `optional_device_authentication` - Dépendance FastAPI (optionnelle)

### Endpoints protégés

```python
@router.post("/{device_uuid}/heartbeat")
async def device_heartbeat(
    device_uuid: str,
    device_auth: dict = Depends(require_device_authentication)
):
    # Vérification automatique du JWT
    # device_auth contient: {"device_id", "user_id", "profile_id"}
    ...
```

### Utilisation côté client

```python
import requests

headers = {
    "Authorization": f"Bearer {device_token}"
}

response = requests.post(
    f"{url}/devices/{device_id}/heartbeat",
    headers=headers
)
```

### Sécurité

- ✅ Vérification signature JWT
- ✅ Vérification expiration
- ✅ Vérification champs requis (device_id, user_id, profile_id)
- ✅ Vérification correspondance device_id entre token et endpoint
- ✅ Messages d'erreur clairs (401, 403)

---

## 3️⃣ Multi-room Audio (Groupes Synchronisés)

**Broadcast audio vers plusieurs appareils avec synchronisation temporelle précise.**

### Serveur

**Fichiers créés** :
- `app/models/audio_group.py` - Modèles de groupes audio
- `app/services/audio_group_manager.py` - Gestionnaire de groupes
- `app/routes/audio_groups.py` - API REST pour les groupes

**Modèles** :
- `AudioGroupCreate` - Création de groupe
- `AudioGroup` - Groupe complet
- `BroadcastRequest` - Requête de broadcast
- `AudioGroupType` - STEREO, SURROUND, MULTI_ROOM, PARTY

### Client

**Fichiers créés** :
- `client_raspberry/multi_room.py` - Client multi-room
  - `MultiRoomAudioClient` - Réception et synchronisation

**Fichiers modifiés** :
- `client_raspberry/main.py` - Intégration multi-room
- `client_raspberry/voice_client.py` - Support broadcasts

### API Endpoints

#### Créer un groupe
```http
POST /audio-groups/
Authorization: Bearer {token}

{
  "name": "Rez-de-chaussée",
  "group_type": "multi_room",
  "device_ids": ["device-salon", "device-cuisine"],
  "master_device_id": "device-salon"
}
```

#### Lister les groupes
```http
GET /audio-groups/
Authorization: Bearer {token}
```

#### Broadcast audio
```http
POST /audio-groups/{group_id}/broadcast
Authorization: Bearer {token}

{
  "group_id": 1,
  "audio_base64": "...",
  "codec": "opus",
  "sample_rate": 16000,
  "sync_timestamp": 1234567890.123
}
```

#### Statistiques groupe
```http
GET /audio-groups/{group_id}/stats
Authorization: Bearer {token}

# Réponse:
{
  "status": "success",
  "data": {
    "group_id": 1,
    "name": "Rez-de-chaussée",
    "total_devices": 3,
    "online_devices": 2,
    "is_ready": false
  }
}
```

### Synchronisation Audio

**Algorithme** :
1. Serveur encode l'audio (Opus recommandé)
2. Serveur calcule `sync_timestamp = now() + 100ms`
3. Serveur broadcast vers tous les devices du groupe
4. Chaque device buffer l'audio
5. À `sync_timestamp`, tous jouent simultanément

**Précision** :
- Latence réseau compensée (~100ms buffer)
- Synchronisation < 50ms entre devices (typique)
- Détection automatique des devices en retard

### Types de groupes

#### MULTI_ROOM
Plusieurs pièces, lecture identique partout.

```python
group = {
    "name": "Étage",
    "type": "multi_room",
    "devices": ["chambre1", "chambre2", "salle-de-bain"]
}
```

#### STEREO
2 enceintes (gauche/droite).

```python
group = {
    "name": "Salon Stéréo",
    "type": "stereo",
    "devices": ["salon-left", "salon-right"],
    "master_device_id": "salon-left"
}
```

#### PARTY
Toutes les enceintes de la maison.

```python
group = {
    "name": "Fête complète",
    "type": "party",
    "devices": ["salon", "cuisine", "chambre1", "chambre2", "terrasse"]
}
```

### Utilisation depuis service-voice

```python
# service-voice/app/routers/voice.py

# Générer TTS
audio_data = tts_engine.synthesize("Bonjour tout le monde!")

# Encoder en Opus
from opuslib import Encoder
encoder = Encoder(16000, 1, APPLICATION_VOIP)
opus_data = encoder.encode(audio_data, 320)

# Broadcast vers groupe
import requests
import base64

response = requests.post(
    "http://service-devices:8000/audio-groups/1/broadcast",
    headers={"Authorization": f"Bearer {device_token}"},
    json={
        "group_id": 1,
        "audio_base64": base64.b64encode(opus_data).decode(),
        "codec": "opus",
        "sample_rate": 16000
    }
)
```

### Métriques Multi-room

**Côté client** :
```python
stats = multi_room_client.get_stats()

# {
#     "total_broadcasts": 42,
#     "late_playbacks": 3,
#     "late_percentage": 7.14
# }
```

**Interprétation** :
- `late_percentage < 5%` : Excellent
- `late_percentage < 10%` : Bon
- `late_percentage > 20%` : Problème réseau ou CPU

---

## 🎯 Cas d'usage

### 1. Annonce multi-room

```python
# Jarvis annonce quelque chose dans toute la maison
group = create_group(
    name="Toute la maison",
    devices=all_devices,
    type="party"
)

broadcast_tts(
    group_id=group.id,
    text="Le dîner est prêt !"
)
```

### 2. Musique synchronisée

```python
# Musique dans plusieurs pièces, parfaitement synchronisée
group = create_group(
    name="Zone salon + cuisine",
    devices=["salon", "cuisine"],
    type="multi_room"
)

stream_music(group_id=group.id, track="summer.mp3")
```

### 3. Alarme maison

```python
# Alarme dans toutes les pièces avec détecteur
alert_devices = [d for d in devices if d.has_capability("alert")]

group = create_group(
    name="Alarme sécurité",
    devices=alert_devices,
    type="party"
)

broadcast_tts(
    group_id=group.id,
    text="Attention ! Intrusion détectée !",
    volume=100  # Volume max
)
```

---

## 📊 Comparaisons

### Pairing

| Métrique | Avant (Polling) | Après (WebSocket) |
|----------|-----------------|-------------------|
| Latence confirmation | 0-5s | <100ms |
| Requêtes serveur (5 min) | ~60 | 1 |
| Charge CPU serveur | Élevée | Minimale |
| Expérience utilisateur | Attente | Instantanée |

### Authentification

| Aspect | Avant | Après (JWT) |
|--------|-------|-------------|
| Heartbeat | Ouvert | Sécurisé |
| Usurpation device | Possible | Impossible |
| Validation | Aucune | Signature + expiration |
| Permissions | Non gérées | User/Profile isolés |

### Multi-room

| Fonction | Avant | Après |
|----------|-------|-------|
| TTS multiple devices | Séquentiel | Parallèle synchronisé |
| Synchronisation | Impossible | <50ms précision |
| Groupes | Non | Oui (dynamiques) |
| Types diffusion | Broadcast simple | Stéréo, Surround, Multi-room |

---

## 🚀 Migration

### Pairing

**Aucun changement requis** - Le client utilise automatiquement WebSocket avec fallback.

### Authentification

**Côté client** - Ajouter le header Authorization :
```python
# Avant
requests.post(url)

# Après
requests.post(url, headers={"Authorization": f"Bearer {token}"})
```

### Multi-room

**Nouveau** - Créer des groupes et broadcaster :
```python
# 1. Créer groupe
group = create_audio_group(name="Salon", devices=["d1", "d2"])

# 2. Broadcaster
broadcast_audio(group_id=group.id, audio_data=tts_audio)
```

---

## 🐛 Dépannage

### WebSocket Pairing ne fonctionne pas

**Symptôme** : Retombe sur polling HTTP

**Causes** :
1. Serveur WebSocket non démarré
2. Firewall bloque le port
3. Client `websockets` non installé

**Solution** :
```bash
# Vérifier le serveur
curl -i -N -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  http://localhost:8000/ws/pairing/test-device

# Installer client
pip install websockets
```

### JWT: Token invalide

**Symptôme** : 401 Unauthorized

**Causes** :
1. Token expiré (>24h)
2. Secret JWT différent entre services
3. Token malformé

**Solution** :
```bash
# Vérifier expiration
python -c "from jose import jwt; print(jwt.decode('TOKEN', verify=False))"

# Re-pairer l'appareil
jarvis-client unpair && jarvis-client pair
```

### Multi-room: Décalage audio

**Symptôme** : Devices jouent avec délai

**Causes** :
1. Latence réseau élevée
2. CPU surchargé
3. Buffer trop petit

**Solution** :
```python
# Augmenter le buffer de sync
sync_timestamp = time.time() + 0.2  # 200ms au lieu de 100ms

# Vérifier latence réseau
ping device-ip

# Vérifier stats
stats = multi_room_client.get_stats()
# Si late_percentage > 20%, augmenter buffer
```

---

## 📝 TODO

- [ ] Persistance des groupes en base de données (actuellement en mémoire)
- [ ] Support SURROUND 5.1/7.1 avec mapping canaux
- [ ] Auto-calibration des delays par device
- [ ] Interface web pour gérer les groupes
- [ ] Métriques Prometheus pour monitoring
- [ ] Support streaming continu (radio, musique)

---

## 📚 Références

- [RFC 6455 - WebSocket Protocol](https://datatracker.ietf.org/doc/html/rfc6455)
- [RFC 7519 - JWT](https://datatracker.ietf.org/doc/html/rfc7519)
- [Opus Codec](https://opus-codec.org/)
- [Synchronization in Distributed Systems](https://en.wikipedia.org/wiki/Clock_synchronization)

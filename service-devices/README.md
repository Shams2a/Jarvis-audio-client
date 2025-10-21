# Service Devices - Gestion des Appareils IoT

Service de gestion des appareils IoT pour Jarvis (microphones, enceintes).

## Fonctionnalités

- ✅ Enregistrement d'appareils (micro, enceinte, combo)
- ✅ Système de pairing sécurisé avec code PIN
- ✅ Gestion du cycle de vie des appareils
- ⏳ Streaming audio bidirectionnel (WebSocket) - À venir
- ⏳ Intégration avec service-voice pour TTS/STT - À venir

## Architecture

### Flux de Pairing

```
1. Appareil démarre et génère un UUID
2. Appareil appelle POST /pairing/request avec ses infos
3. Serveur retourne un code PIN (ex: "A7B9C2")
4. Utilisateur entre le PIN dans l'app web Jarvis
5. Serveur valide et retourne un JWT device-specific
6. Appareil utilise ce JWT pour toutes futures requêtes
```

### Types d'Appareils

- **MICROPHONE**: Capture audio uniquement
- **SPEAKER**: Sortie audio uniquement
- **COMBO**: Micro + Enceinte (ex: smartphone, Echo Dot)

### Capacités

- `audio_input`: Peut capturer de l'audio
- `audio_output`: Peut jouer de l'audio
- `wake_word`: Détection de mot d'éveil ("Hey Jarvis")
- `noise_cancel`: Réduction de bruit

## API Endpoints

### Devices

- `POST /devices/register` - Enregistre un nouvel appareil
- `GET /devices` - Liste les appareils d'un utilisateur
- `GET /devices/{id}` - Détails d'un appareil
- `PUT /devices/{id}` - Met à jour un appareil
- `POST /devices/{uuid}/heartbeat` - Heartbeat (appareil en ligne)
- `DELETE /devices/{id}` - Supprime un appareil

### Pairing

- `POST /pairing/request` - Demande un code PIN pour pairing
- `POST /pairing/confirm` - Confirme le pairing avec le PIN
- `POST /pairing/revoke/{device_id}` - Révoque le pairing

## Exemple d'Utilisation

### 1. Enregistrer un appareil (depuis l'appareil)

```python
import requests
import uuid

device_uuid = str(uuid.uuid4())

response = requests.post("http://localhost:8006/devices/register", json={
    "device_id": device_uuid,
    "name": "Micro Salon",
    "device_type": "microphone",
    "manufacturer": "Raspberry Pi",
    "model": "ReSpeaker 4-Mic Array",
    "location": "Salon",
    "capabilities": ["audio_input", "wake_word", "noise_cancel"]
})

print(response.json())
```

### 2. Demander un code PIN (depuis l'appareil)

```python
response = requests.post("http://localhost:8006/pairing/request", json={
    "device_id": device_uuid,
    "device_name": "Micro Salon",
    "device_type": "microphone",
    "manufacturer": "Raspberry Pi",
    "model": "ReSpeaker 4-Mic Array"
})

pin_code = response.json()["pin_code"]
print(f"Code PIN: {pin_code}")
print("Entrez ce code dans l'app Jarvis")
```

### 3. Confirmer le pairing (depuis l'app web)

```javascript
const response = await fetch("http://localhost:8006/pairing/confirm", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    pin_code: "A7B9C2",
    user_id: 1,
    profile_id: 1
  })
});

const { data } = await response.json();
const device_token = data.device_token;

// Sauvegarder ce token sur l'appareil
```

### 4. Utiliser le token (depuis l'appareil)

```python
headers = {"Authorization": f"Bearer {device_token}"}

# Heartbeat toutes les 30 secondes
requests.post(
    f"http://localhost:8006/devices/{device_uuid}/heartbeat",
    headers=headers
)
```

## Base de Données

### Table `devices`

- `id`: ID auto-incrémenté
- `device_id`: UUID unique de l'appareil
- `user_id`: ID de l'utilisateur propriétaire
- `profile_id`: ID du profil associé
- `name`: Nom de l'appareil
- `device_type`: Type (microphone, speaker, combo)
- `manufacturer`: Fabricant
- `model`: Modèle
- `location`: Emplacement
- `capabilities`: Liste des capacités (JSON)
- `status`: online, offline, active, error
- `is_paired`: Booléen
- `last_seen`: Dernier heartbeat
- `created_at`: Date de création

### Table `pairing_tokens`

- `id`: ID auto-incrémenté
- `device_id`: UUID de l'appareil
- `pin_code`: Code PIN (6 caractères)
- `expires_at`: Expiration (5 minutes)
- `used`: Booléen
- `created_at`: Date de création

## Intégration avec Gateway

Les routes doivent être exposées via le gateway:

```python
# Dans service-gateway/app/main.py
app.include_router(
    devices_router,
    prefix="/api/devices",
    tags=["devices"]
)
```

## Prochaines Étapes

1. ⏳ Implémenter WebSocket pour streaming audio
2. ⏳ Intégration avec service-voice (STT/TTS)
3. ⏳ Wake word detection
4. ⏳ Frontend: page Settings > Devices
5. ⏳ Client Python pour Raspberry Pi
6. ⏳ Client ESP32 pour devices simples

## Développement

```bash
# Build et run
cd infra
docker-compose up -d --build service-devices

# Logs
docker-compose logs -f service-devices

# Health check
curl http://localhost:8006/health
```

#!/usr/bin/env python3
"""
Interface en ligne de commande pour le client Jarvis
"""
import asyncio
import argparse
import logging
import sys

from .config import ClientConfig
from .pairing import PairingManager
from .main import JarvisAudioClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def cmd_pair(args):
    """Commande de pairing"""
    config = ClientConfig.load()
    pairing_manager = PairingManager(config)

    logger.info("🔗 Démarrage du processus de pairing...")

    if pairing_manager.pair():
        logger.info("✅ Pairing réussi!")
        logger.info(f"📱 Device ID: {config.device_id}")
        logger.info(f"📍 Location: {config.location}")
        return 0
    else:
        logger.error("❌ Échec du pairing")
        return 1


def cmd_unpair(args):
    """Commande de suppression du pairing"""
    config = ClientConfig.load()
    pairing_manager = PairingManager(config)

    if pairing_manager.unpair():
        logger.info("✅ Pairing révoqué")
        return 0
    else:
        logger.error("❌ Échec de la révocation")
        return 1


def cmd_config(args):
    """Commande de configuration"""
    config = ClientConfig.load()

    if args.set:
        # Modifier une configuration
        key, value = args.set.split('=', 1)

        if hasattr(config, key):
            # Convertir le type si nécessaire
            current_value = getattr(config, key)
            if isinstance(current_value, bool):
                value = value.lower() in ('true', '1', 'yes')
            elif isinstance(current_value, int):
                value = int(value)
            elif isinstance(current_value, float):
                value = float(value)
            elif isinstance(current_value, list):
                value = value.split(',')

            setattr(config, key, value)
            config.save()
            logger.info(f"✅ Configuration mise à jour: {key} = {value}")
        else:
            logger.error(f"❌ Clé inconnue: {key}")
            return 1

    elif args.show:
        # Afficher une configuration
        if hasattr(config, args.show):
            value = getattr(config, args.show)
            print(f"{args.show} = {value}")
        else:
            logger.error(f"❌ Clé inconnue: {args.show}")
            return 1

    else:
        # Afficher toute la configuration
        print("\n📋 Configuration actuelle:")
        print("-" * 50)
        for key, value in config.model_dump().items():
            if key != "device_token":  # Ne pas afficher le token
                print(f"{key:30} = {value}")
        print("-" * 50)

    return 0


def cmd_status(args):
    """Commande d'affichage du statut"""
    config = ClientConfig.load()

    print("\n📊 Statut du client Jarvis")
    print("=" * 50)
    print(f"Appareil:           {config.device_name}")
    print(f"Type:               {config.device_type}")
    print(f"Location:           {config.location}")
    print(f"Device ID:          {config.device_id or 'Non enregistré'}")
    print(f"Appairé:            {'✅ Oui' if config.is_paired else '❌ Non'}")
    print(f"Serveur Jarvis:     {config.jarvis_host}")
    print(f"Wake-word activé:   {'✅ Oui' if config.enable_wake_word else '❌ Non'}")
    print(f"Wake-words:         {', '.join(config.wake_words)}")
    print(f"Sample rate:        {config.sample_rate} Hz")
    print("=" * 50 + "\n")

    return 0


async def cmd_run(args):
    """Commande de démarrage du client"""
    config = ClientConfig.load()

    # Vérifier le pairing
    if not config.is_paired:
        logger.error("❌ Appareil non appairé")
        logger.info("Exécutez d'abord: jarvis-client --pair")
        return 1

    # Créer et démarrer le client
    client = JarvisAudioClient(config)

    if not await client.initialize():
        logger.error("❌ Échec de l'initialisation")
        return 1

    try:
        await client.start()
    except KeyboardInterrupt:
        logger.info("🛑 Arrêt demandé...")
        await client.stop()

    return 0


async def cmd_test_audio(args):
    """Commande de test audio"""
    from .audio_capture import AudioCapture
    from .audio_playback import AudioPlayback

    config = ClientConfig.load()

    print("\n🎤 Test de capture audio...")

    # Test capture
    capture = AudioCapture(config)
    if capture.initialize():
        print("✅ Capture audio OK")
        device_info = capture.get_default_input_device()
        if device_info:
            print(f"   Device: {device_info.get('name')}")
        capture.close()
    else:
        print("❌ Capture audio KO")

    print("\n🔊 Test de playback audio...")

    # Test playback
    playback = AudioPlayback(config)
    if playback.initialize():
        print("✅ Playback audio OK")
        playback.close()
    else:
        print("❌ Playback audio KO")

    return 0


def main():
    """Point d'entrée CLI"""
    parser = argparse.ArgumentParser(
        description="Client audio Jarvis pour Raspberry Pi"
    )

    subparsers = parser.add_subparsers(dest='command', help='Commandes disponibles')

    # Commande pair
    parser_pair = subparsers.add_parser('pair', help='Appairer l\'appareil avec Jarvis')

    # Commande unpair
    parser_unpair = subparsers.add_parser('unpair', help='Supprimer le pairing')

    # Commande config
    parser_config = subparsers.add_parser('config', help='Gérer la configuration')
    parser_config.add_argument('--set', help='Définir une config (clé=valeur)')
    parser_config.add_argument('--show', help='Afficher une config')

    # Commande status
    parser_status = subparsers.add_parser('status', help='Afficher le statut')

    # Commande run
    parser_run = subparsers.add_parser('run', help='Démarrer le client')

    # Commande test-audio
    parser_test = subparsers.add_parser('test-audio', help='Tester la capture/playback audio')

    args = parser.parse_args()

    # Dispatcher les commandes
    if args.command == 'pair':
        sys.exit(cmd_pair(args))

    elif args.command == 'unpair':
        sys.exit(cmd_unpair(args))

    elif args.command == 'config':
        sys.exit(cmd_config(args))

    elif args.command == 'status':
        sys.exit(cmd_status(args))

    elif args.command == 'run':
        sys.exit(asyncio.run(cmd_run(args)))

    elif args.command == 'test-audio':
        sys.exit(asyncio.run(cmd_test_audio(args)))

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == '__main__':
    main()

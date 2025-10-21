"""
Setup script pour le client audio Jarvis (Raspberry Pi)
"""
from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="jarvis-audio-client",
    version="1.2.0",  # Nouvelles fonctionnalités majeures
    author="Jarvis Team",
    description="Client audio pour Raspberry Pi - Système Jarvis",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/yourusername/jarvis-audio-client",
    packages=find_packages(),
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "License :: OSI Approved :: MIT License",
        "Operating System :: POSIX :: Linux",
    ],
    python_requires=">=3.9",
    install_requires=[
        "pyaudio>=0.2.14",
        "websockets>=12.0",
        "numpy>=1.26.2",
        "pydantic>=2.5.0",
        "requests>=2.31.0",
        # Nouvelles dépendances v1.1.0
        "webrtcvad>=2.0.10",
        "opuslib>=3.0.1",
    ],
    extras_require={
        "porcupine": ["pvporcupine>=3.0.0"],
        "full": [
            "pvporcupine>=3.0.0",
            "webrtcvad>=2.0.10",
            "opuslib>=3.0.1",
        ],
    },
    entry_points={
        "console_scripts": [
            "jarvis-client=client_raspberry.cli:main",
        ],
    },
)

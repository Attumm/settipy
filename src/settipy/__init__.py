"""Public package interface for settipy."""
from importlib.metadata import PackageNotFoundError, version

from . import core
from .core import (
    AES_KEY_SIZE,
    GCM_NONCE_SIZE,
    GCM_TAG_SIZE,
    LEGACY_NONCE,
    Settipy,
    SettipyError,
    decrypt,
    decrypt_with_nonce,
    encrypt,
    encrypt_with_nonce,
    generate_key,
    generate_pass,
    run_cli,
)

settipy = Settipy()
core.settipy = settipy

__all__ = [
    "AES_KEY_SIZE",
    "GCM_NONCE_SIZE",
    "GCM_TAG_SIZE",
    "LEGACY_NONCE",
    "Settipy",
    "SettipyError",
    "decrypt",
    "decrypt_with_nonce",
    "encrypt",
    "encrypt_with_nonce",
    "generate_key",
    "generate_pass",
    "run_cli",
    "settipy",
]

try:
    __version__ = version("settipy")
except PackageNotFoundError:
    __version__ = "0.0.0"

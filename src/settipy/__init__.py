from . import core
from .core import (
    LEGACY_NONCE,
    Settipy,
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
    "LEGACY_NONCE",
    "Settipy",
    "decrypt",
    "decrypt_with_nonce",
    "encrypt",
    "encrypt_with_nonce",
    "generate_key",
    "generate_pass",
    "run_cli",
    "settipy",
]

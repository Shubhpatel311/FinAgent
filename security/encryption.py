"""
encryption.py — Fernet Field-Level Encryption

Provides a FernetEncryptor class to encrypt/decrypt sensitive data
before storing it in the database. 
Opt-in: if ENCRYPTION_KEY is not set, it acts as a passthrough.
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

# Lazy init
_fernet = None
_encryption_enabled = False


def _init_fernet():
    global _fernet, _encryption_enabled
    if _fernet is not None:
        return

    key = os.getenv("ENCRYPTION_KEY")
    if not key:
        logger.info("ENCRYPTION_KEY not set — database encryption disabled")
        _encryption_enabled = False
        _fernet = "disabled"
        return

    try:
        from cryptography.fernet import Fernet
        _fernet = Fernet(key.encode() if isinstance(key, str) else key)
        _encryption_enabled = True
        logger.info("Database encryption enabled")
    except ImportError:
        logger.warning("cryptography package not installed — encryption disabled")
        _encryption_enabled = False
        _fernet = "disabled"
    except ValueError as e:
        logger.error("Invalid ENCRYPTION_KEY: %s — encryption disabled", e)
        _encryption_enabled = False
        _fernet = "disabled"


class FernetEncryptor:
    """
    Handles encryption/decryption of strings.
    If encryption is disabled, returns the string unmodified.
    """

    @staticmethod
    def encrypt(data: str) -> str:
        _init_fernet()
        if not _encryption_enabled or _fernet == "disabled":
            return data
        
        # Add a prefix so we know it's encrypted when decrypting
        encrypted = _fernet.encrypt(data.encode()).decode()
        return f"ENC:{encrypted}"

    @staticmethod
    def decrypt(data: str) -> str:
        _init_fernet()
        if not _encryption_enabled or _fernet == "disabled":
            # If we see the prefix but encryption is disabled, we have a problem
            if data.startswith("ENC:"):
                logger.error("Found encrypted data but ENCRYPTION_KEY is missing/invalid!")
                return "{ \"error\": \"Data is encrypted but decryption key is missing\" }"
            return data
            
        if data.startswith("ENC:"):
            try:
                raw_token = data[4:]
                return _fernet.decrypt(raw_token.encode()).decode()
            except Exception as e:
                logger.error("Failed to decrypt data: %s", e)
                return "{ \"error\": \"Decryption failed (invalid key or corrupted data)\" }"
        
        # Unencrypted data (backwards compatibility)
        return data

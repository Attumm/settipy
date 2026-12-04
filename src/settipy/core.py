"""Core configuration management and split-secret AES-GCM encryption for settipy."""
import getpass
import os
import secrets
import string
import sys
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, TextIO, Tuple, Union, cast

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

AES_KEY_SIZE: int = 32
GCM_NONCE_SIZE: int = 12
GCM_TAG_SIZE: int = 16
LEGACY_NONCE: bytes = bytes.fromhex("64a9433eae7ccceee2fc0eda")


class SettipyError(Exception):
    """Exception raised when settipy configuration parsing or validation fails."""


def _to_bytes(val: Union[bytes, str]) -> bytes:
    if isinstance(val, bytes):
        return val
    return str(val).encode("utf-8")


def _to_nonce_bytes(nonce: Union[bytes, str]) -> bytes:
    raw = nonce if isinstance(nonce, bytes) else bytes.fromhex(nonce)
    if len(raw) != GCM_NONCE_SIZE:
        raise ValueError(f"invalid GCM nonce length {len(raw)} (expected {GCM_NONCE_SIZE} bytes)")
    return raw


def generate_pass(length: int = AES_KEY_SIZE) -> str:
    """Generate a cryptographically secure random alphanumeric key.

    Produces a string of ``length`` characters containing at least one lowercase
    letter, at least one uppercase letter, and at least three digits, following the
    Python ``secrets`` module recipe.

    Args:
        length (int): Desired key length in characters. Must be at least 5.

    Returns:
        str: Cryptographically random alphanumeric key string.

    Raises:
        ValueError: If ``length`` is less than 5.
    """
    if length < 5:
        raise ValueError(f"key length must be at least 5, got {length}")
    alphabet = string.ascii_letters + string.digits
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        if (any(ch.islower() for ch in candidate)
                and any(ch.isupper() for ch in candidate)
                and sum(ch.isdigit() for ch in candidate) >= 3):
            return candidate


generate_key = generate_pass


def encrypt_with_nonce(key: Union[bytes, str], raw: Union[bytes, str], nonce: Union[bytes, str]) -> str:
    """Encrypt plaintext using AES-GCM with an explicit 12-byte nonce without prefixing.

    Args:
        key (Union[bytes, str]): AES key (16, 24, or 32 bytes, or UTF-8 string).
        raw (Union[bytes, str]): Plaintext string or bytes to encrypt.
        nonce (Union[bytes, str]): Explicit 12-byte nonce (raw bytes or 24-char hex string).

    Returns:
        str: Hex-encoded AES-GCM ciphertext and authentication tag.
    """
    key_bytes = _to_bytes(key)
    nonce_bytes = _to_nonce_bytes(nonce)
    aesgcm = AESGCM(key_bytes)
    ct: bytes = aesgcm.encrypt(nonce_bytes, _to_bytes(raw), None)
    return ct.hex()


def encrypt(key: Union[bytes, str], raw: Union[bytes, str], nonce: Optional[Union[bytes, str]] = None) -> str:
    """Encrypt plaintext using AES-GCM with a fresh random 12-byte nonce by default.

    When ``nonce`` is ``None``, generates a fresh 12-byte random nonce and returns
    ``<24-char hex nonce><hex ciphertext+tag>`` (wire-compatible with ``settingo``).
    When ``nonce`` is explicitly provided, encrypts with that nonce without prefixing.

    Args:
        key (Union[bytes, str]): AES key (16, 24, or 32 bytes, or UTF-8 string).
        raw (Union[bytes, str]): Plaintext string or bytes to encrypt.
        nonce (Optional[Union[bytes, str]]): Optional explicit 12-byte nonce override.

    Returns:
        str: Hex-encoded encrypted payload.
    """
    if nonce is not None:
        return encrypt_with_nonce(key, raw, nonce)
    fresh_nonce = secrets.token_bytes(GCM_NONCE_SIZE)
    ct_hex = encrypt_with_nonce(key, raw, fresh_nonce)
    return fresh_nonce.hex() + ct_hex


def decrypt_with_nonce(key: Union[bytes, str], message: str, nonce: Union[bytes, str]) -> bytes:
    """Decrypt a hex-encoded AES-GCM ciphertext and tag using an explicit 12-byte nonce.

    Args:
        key (Union[bytes, str]): AES key (16, 24, or 32 bytes, or UTF-8 string).
        message (str): Hex-encoded AES-GCM ciphertext and authentication tag.
        nonce (Union[bytes, str]): Explicit 12-byte nonce (raw bytes or 24-char hex string).

    Returns:
        bytes: Authenticated and decrypted plaintext bytes.
    """
    key_bytes = _to_bytes(key)
    nonce_bytes = _to_nonce_bytes(nonce)
    enc = bytes.fromhex(message)
    aesgcm = AESGCM(key_bytes)
    plain: bytes = aesgcm.decrypt(nonce_bytes, enc, None)
    return plain


def decrypt(
    key: Union[bytes, str],
    message: str,
    nonce: Optional[Union[bytes, str]] = None,
    fallback_nonce: Optional[Union[bytes, str]] = LEGACY_NONCE,
) -> bytes:
    """Decrypt a hex-encoded AES-GCM payload supporting embedded random nonces.

    When ``nonce`` is explicitly passed, decrypts directly with that nonce.
    Otherwise attempts embedded 12-byte nonce decryption (``<nonce><ciphertext+tag>``)
    first, falling back to ``fallback_nonce`` if provided so legacy static-nonce
    payloads remain readable.

    Args:
        key (Union[bytes, str]): AES key (16, 24, or 32 bytes, or UTF-8 string).
        message (str): Hex-encoded AES-GCM payload.
        nonce (Optional[Union[bytes, str]]): Optional explicit 12-byte nonce override.
        fallback_nonce (Optional[Union[bytes, str]]): Optional fallback nonce for legacy payloads.

    Returns:
        bytes: Authenticated and decrypted plaintext bytes.

    Raises:
        InvalidTag: If authentication fails or the payload is too short.
    """
    if nonce is not None:
        return decrypt_with_nonce(key, message, nonce)

    key_bytes = _to_bytes(key)
    raw = bytes.fromhex(message)
    aesgcm = AESGCM(key_bytes)

    if len(raw) >= GCM_NONCE_SIZE + GCM_TAG_SIZE:
        embedded_nonce = raw[:GCM_NONCE_SIZE]
        ct = raw[GCM_NONCE_SIZE:]
        try:
            plain_embedded: bytes = aesgcm.decrypt(embedded_nonce, ct, None)
            return plain_embedded
        except InvalidTag:
            if fallback_nonce is None:
                raise

    if fallback_nonce is not None and len(raw) >= GCM_TAG_SIZE:
        plain_fallback: bytes = aesgcm.decrypt(_to_nonce_bytes(fallback_nonce), raw, None)
        return plain_fallback

    raise InvalidTag("encrypted payload too short to contain nonce and GCM tag")


# pylint: disable=too-many-instance-attributes
class Settipy:
    """Unified configuration manager across CLI flags, environment variables, and defaults.

    Resolves settings with priority order:
    1. Command-line arguments (``-flag val``, ``--flag val``, ``-flag=val``, ``--flag=val``)
    2. Environment variables (``os.environ``)
    3. Registered default values
    """

    def __init__(self) -> None:
        """Initialize an unparsed Settipy configuration registry."""
        self.parsed: bool = False
        self.print_at_startup: bool = False
        self.data_type: Optional[Dict[str, str]] = {}
        self.messages: Optional[Dict[str, str]] = {}
        self.data_set: Optional[Set[str]] = set()
        self.truthy: Optional[Set[str]] = {"y", "yes", "true", ""}
        self.casters: Optional[Dict[str, Callable[[str, str], Any]]] = {
            "str": self._to_str,
            "int": self._to_int,
            "bool": self._truthiness,
            "list": self._to_list,
            "dict": self._to_dict,
            "dict_list": self._to_dict_list,
        }
        self.list_sep: Optional[Dict[str, str]] = {}
        self.dict_seps: Optional[Dict[str, Tuple[str, str]]] = {}
        self.dict_list_seps: Optional[Dict[str, Tuple[str, str, str]]] = {}
        self.should_be_set: Optional[Dict[str, Any]] = {}
        self.conditional_should: Optional[Dict[str, Set[str]]] = {}
        self.options: Optional[Dict[str, List[Any]]] = {}
        self.password_fields: Optional[Dict[str, bool]] = {}

        self.test_mode: bool = False

        # Retained after parse()
        self.data: Dict[str, Any] = {}
        self.encrypted: Dict[str, Optional[Tuple[bytes, str]]] = {}
        self.nonce: bytes = LEGACY_NONCE

    def __getitem__(self, key: str) -> Any:
        """Return the resolved configuration value for ``key``.

        Args:
            key (str): Registered setting flag name.

        Returns:
            Any: Resolved setting value.
        """
        return self.data[key]

    def _to_str(self, v: str, _flag: str) -> str:
        return str(v)

    def _to_int(self, v: str, _flag: str) -> int:
        return int(v)

    def _to_list(self, v: str, flag: str) -> List[str]:
        if self.list_sep is None:
            raise SettipyError("Settipy metadata has already been cleaned.")
        return v.split(self.list_sep[flag])

    def _to_dict(self, v: str, flag: str) -> Dict[str, str]:
        if self.dict_seps is None:
            raise SettipyError("Settipy metadata has already been cleaned.")
        item_sep, key_sep = self.dict_seps[flag]
        result: Dict[str, str] = {}
        for item in v.split(item_sep):
            key, value = item.split(key_sep)
            result[key] = value
        return result

    def _to_dict_list(self, v: str, flag: str) -> Dict[str, List[str]]:
        if self.dict_list_seps is None:
            raise SettipyError("Settipy metadata has already been cleaned.")
        item_sep, key_sep, sep = self.dict_list_seps[flag]
        result: Dict[str, List[str]] = {}
        for item in v.split(item_sep):
            key, values = item.split(key_sep)
            result[key] = values.split(sep)
        return result

    def _truthiness(self, v: str, _flag: str) -> bool:
        if self.truthy is None:
            raise SettipyError("Settipy metadata has already been cleaned.")
        return str(v).lower() in self.truthy

    def _cast(self, v: str, flag: str) -> Any:
        if self.data_type is None or self.casters is None:
            raise SettipyError("Settipy metadata has already been cleaned.")
        type_ = self.data_type[flag]
        return self.casters[type_](v, flag)

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def _set(
        self,
        flag_name: str,
        default: Any,
        message: str,
        type_: str,
        should: bool,
        should_if: Iterable[str],
        options: Iterable[Any],
        password: bool,
        encrypted: bool,
    ) -> None:
        if self.data_type is None or self.messages is None or self.should_be_set is None:
            raise TypeError("'NoneType' object does not support item assignment")
        if self.options is None or self.password_fields is None or self.conditional_should is None:
            raise TypeError("'NoneType' object does not support item assignment")

        if not encrypted:
            self.data[flag_name] = default
        self.data_type[flag_name] = "encrypted" if encrypted else type_
        self.messages[flag_name] = message
        if should:
            self.should_be_set[flag_name] = default
        opts = list(options)
        if opts:
            self.options[flag_name] = [x for i, x in enumerate(opts) if x not in opts[:i]]
        if password:
            self.password_fields[flag_name] = True
        prereqs = set(should_if)
        if prereqs:
            self.conditional_should[flag_name] = prereqs
        if encrypted:
            self.encrypted[flag_name] = None

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def set(
        self,
        flag_name: str,
        default: Any,
        message: str,
        type_: str = "str",
        should: bool = False,
        should_if: Iterable[str] = (),
        options: Iterable[Any] = (),
        password: bool = False,
        encrypted: bool = False,
    ) -> None:
        """Register a string (or custom-typed) configuration setting.

        Args:
            flag_name (str): Setting name matched against CLI flags and environment variables.
            default (Any): Fallback value used when neither CLI nor environment sets the flag.
            message (str): Human-readable description shown in ``--help`` and error messages.
            type_ (str): Registered caster type name (defaults to ``"str"``).
            should (bool): Require the setting to be explicitly provided via CLI or environment.
            should_if (Iterable[str]): Prerequisite flags that, when all set, require this flag.
            options (Iterable[Any]): Allowed values for the resolved setting.
            password (bool): Redact this setting from verbose startup output.
            encrypted (bool): Require split-secret AES-GCM ciphertext in env and key on CLI.
        """
        self._set(flag_name, default, message, type_, should, should_if, options, password, encrypted)

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def set_int(
        self,
        flag_name: str,
        default: int,
        message: str,
        should: bool = False,
        should_if: Iterable[str] = (),
        options: Iterable[int] = (),
        password: bool = False,
    ) -> None:
        """Register an integer configuration setting.

        Args:
            flag_name (str): Setting name matched against CLI flags and environment variables.
            default (int): Fallback integer value.
            message (str): Human-readable description shown in ``--help`` and error messages.
            should (bool): Require the setting to be explicitly provided via CLI or environment.
            should_if (Iterable[str]): Prerequisite flags that, when all set, require this flag.
            options (Iterable[int]): Allowed integer values for the resolved setting.
            password (bool): Redact this setting from verbose startup output.
        """
        self._set(flag_name, default, message, "int", should, should_if, options, password, encrypted=False)

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def set_bool(
        self,
        flag_name: str,
        default: bool,
        message: str,
        should: bool = False,
        should_if: Iterable[str] = (),
        options: Iterable[bool] = (),
        password: bool = False,
    ) -> None:
        """Register a boolean configuration setting.

        Args:
            flag_name (str): Setting name matched against CLI flags and environment variables.
            default (bool): Fallback boolean value.
            message (str): Human-readable description shown in ``--help`` and error messages.
            should (bool): Require the setting to be explicitly provided via CLI or environment.
            should_if (Iterable[str]): Prerequisite flags that, when all set, require this flag.
            options (Iterable[bool]): Allowed boolean values for the resolved setting.
            password (bool): Redact this setting from verbose startup output.
        """
        self._set(flag_name, default, message, "bool", should, should_if, options, password, encrypted=False)

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def set_list(
        self,
        flag_name: str,
        default: List[Any],
        message: str,
        sep: str = ",",
        should: bool = False,
        should_if: Iterable[str] = (),
        options: Iterable[Any] = (),
        password: bool = False,
    ) -> None:
        """Register a list configuration setting parsed by splitting on ``sep``.

        Args:
            flag_name (str): Setting name matched against CLI flags and environment variables.
            default (List[Any]): Fallback list value.
            message (str): Human-readable description shown in ``--help`` and error messages.
            sep (str): Element delimiter string (defaults to ``","``).
            should (bool): Require the setting to be explicitly provided via CLI or environment.
            should_if (Iterable[str]): Prerequisite flags that, when all set, require this flag.
            options (Iterable[Any]): Allowed values for the resolved setting.
            password (bool): Redact this setting from verbose startup output.

        Raises:
            TypeError: If called after ``parse()`` has cleaned registration metadata.
        """
        if self.list_sep is None:
            raise TypeError("'NoneType' object does not support item assignment")
        self.list_sep[flag_name] = sep
        self._set(flag_name, default, message, "list", should, should_if, options, password, encrypted=False)

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def set_dict(
        self,
        flag_name: str,
        default: Dict[str, Any],
        message: str,
        key_sep: str = ":",
        item_sep: str = ";",
        should: bool = False,
        should_if: Iterable[str] = (),
        options: Iterable[Any] = (),
        password: bool = False,
    ) -> None:
        """Register a flat dictionary setting parsed using ``item_sep`` and ``key_sep``.

        Args:
            flag_name (str): Setting name matched against CLI flags and environment variables.
            default (Dict[str, Any]): Fallback dictionary value.
            message (str): Human-readable description shown in ``--help`` and error messages.
            key_sep (str): Key-value separator string (defaults to ``":"``).
            item_sep (str): Pair separator string (defaults to ``";"``).
            should (bool): Require the setting to be explicitly provided via CLI or environment.
            should_if (Iterable[str]): Prerequisite flags that, when all set, require this flag.
            options (Iterable[Any]): Allowed values for the resolved setting.
            password (bool): Redact this setting from verbose startup output.

        Raises:
            TypeError: If called after ``parse()`` has cleaned registration metadata.
        """
        if self.dict_seps is None:
            raise TypeError("'NoneType' object does not support item assignment")
        self.dict_seps[flag_name] = (item_sep, key_sep)
        self._set(flag_name, default, message, "dict", should, should_if, options, password, encrypted=False)

    # pylint: disable=too-many-arguments,too-many-positional-arguments
    def set_dict_list(
        self,
        flag_name: str,
        default: Dict[str, List[Any]],
        message: str,
        sep: str = ",",
        key_sep: str = ":",
        item_sep: str = ";",
        should: bool = False,
        should_if: Iterable[str] = (),
        options: Iterable[Any] = (),
        password: bool = False,
    ) -> None:
        """Register a dictionary-of-lists setting parsed with custom delimiters.

        Args:
            flag_name (str): Setting name matched against CLI flags and environment variables.
            default (Dict[str, List[Any]]): Fallback dictionary-of-lists value.
            message (str): Human-readable description shown in ``--help`` and error messages.
            sep (str): List element separator within each key's value (defaults to ``","``).
            key_sep (str): Key-values separator string (defaults to ``":"``).
            item_sep (str): Entry separator string (defaults to ``";"``).
            should (bool): Require the setting to be explicitly provided via CLI or environment.
            should_if (Iterable[str]): Prerequisite flags that, when all set, require this flag.
            options (Iterable[Any]): Allowed values for the resolved setting.
            password (bool): Redact this setting from verbose startup output.

        Raises:
            TypeError: If called after ``parse()`` has cleaned registration metadata.
        """
        if self.dict_list_seps is None:
            raise TypeError("'NoneType' object does not support item assignment")
        self.dict_list_seps[flag_name] = (item_sep, key_sep, sep)
        self._set(flag_name, default, message, "dict_list", should, should_if, options, password, encrypted=False)

    def get(self, k: str) -> Any:
        """Return the resolved value for ``k``.

        Args:
            k (str): Registered setting flag name.

        Returns:
            Any: Resolved setting value.
        """
        return self.data[k]

    def get_int(self, k: str) -> int:
        """Return the resolved integer value for ``k``.

        Args:
            k (str): Registered integer setting flag name.

        Returns:
            int: Resolved integer value.
        """
        return cast(int, self.data[k])

    def get_bool(self, k: str) -> bool:
        """Return the resolved boolean value for ``k``.

        Args:
            k (str): Registered boolean setting flag name.

        Returns:
            bool: Resolved boolean value.
        """
        return cast(bool, self.data[k])

    def get_list(self, k: str) -> List[Any]:
        """Return the resolved list value for ``k``.

        Args:
            k (str): Registered list setting flag name.

        Returns:
            List[Any]: Resolved list value.
        """
        return cast(List[Any], self.data[k])

    def get_dict(self, k: str) -> Dict[str, Any]:
        """Return the resolved dictionary value for ``k``.

        Args:
            k (str): Registered dictionary setting flag name.

        Returns:
            Dict[str, Any]: Resolved dictionary value.
        """
        return cast(Dict[str, Any], self.data[k])

    def get_encrypted(self, k: str) -> str:
        """Decrypt and return the plaintext secret for an encrypted setting ``k``.

        Args:
            k (str): Registered encrypted setting flag name.

        Returns:
            str: Decrypted UTF-8 plaintext secret.

        Raises:
            SettipyError: If the encrypted setting was not resolved via ``parse()``.
        """
        pair = self.encrypted[k]
        if pair is None:
            raise SettipyError(f"Encrypted flag {k!r} has not been parsed.")
        key, message = pair
        result = decrypt(key, message, fallback_nonce=self.nonce)
        return result.decode("utf-8")

    def _get_env_var(self, flag: str) -> Tuple[Optional[str], bool]:
        return os.environ.get(flag), flag in os.environ

    def _parse_cli(self, pos: int) -> str:
        next_pos = pos + 1
        result = sys.argv[next_pos] if len(sys.argv) > next_pos else ""
        if result[:1] == "-":
            result = ""
        return result

    def _get_cli_var(self, flag: str) -> Tuple[Optional[str], bool]:
        single = "-" + flag
        double = "--" + flag
        single_eq = single + "="
        double_eq = double + "="

        found = False
        value: Optional[str] = None
        for idx in range(1, len(sys.argv)):
            arg = sys.argv[idx]
            if arg in (single, double):
                value = self._parse_cli(idx)
                found = True
            elif arg.startswith(double_eq):
                value = arg[len(double_eq):]
                found = True
            elif arg.startswith(single_eq):
                value = arg[len(single_eq):]
                found = True
        return value, found

    def _handle_encrypted(self) -> None:
        if self.data_set is None:
            raise SettipyError("Settipy metadata has already been cleaned.")
        for flag in self.encrypted:
            env_val, env_found = self._get_env_var(flag)
            if not env_found or env_val is None:
                raise ValueError(f"flag: {flag} encrypted setting missing ciphertext in environment variable")
            self.data_set.add(flag)

            cli_val, cli_found = self._get_cli_var(flag)
            if not cli_found or cli_val is None:
                raise ValueError(f"flag: {flag} encrypted setting missing key in CLI flag")
            self.data_set.add(flag)

            self.encrypted[flag] = (cli_val.encode("utf-8"), env_val)

    def _handle_env_vars(self) -> None:
        if self.data_set is None:
            raise SettipyError("Settipy metadata has already been cleaned.")
        for flag in list(self.data.keys()):
            value, found = self._get_env_var(flag)
            if found and value is not None:
                self.data_set.add(flag)
                self.data[flag] = self._cast(value, flag)

    def _handle_cli_vars(self) -> None:
        if self.data_set is None:
            raise SettipyError("Settipy metadata has already been cleaned.")
        for flag in list(self.data.keys()):
            value, found = self._get_cli_var(flag)
            if found and value is not None:
                self.data_set.add(flag)
                self.data[flag] = self._cast(value, flag)

    def _handle_help(self) -> None:
        if "--help" in sys.argv:
            if self.data_type is None or self.messages is None:
                raise SettipyError("Settipy metadata has already been cleaned.")
            print(f"usage of {sys.argv[0]}")
            for flag, default in self.data.items():
                type_, message = self.data_type[flag], self.messages[flag]
                print(f"\t-{flag} {type_} - default: {default}")
                print(f"\t\t{message}")
            sys.exit()

    def _handle_should(self) -> bool:
        success = True
        if not self.should_be_set or self.data_set is None or self.messages is None:
            return success

        for flag in self.should_be_set:
            if flag in self.data_set:
                continue
            success = False
            if not self.test_mode:
                message = self.messages[flag]
                print(f"flag: {flag} {message}: should be set")

        return success

    def _handle_conditional_should(self) -> bool:
        success = True
        if not self.conditional_should or self.data_set is None:
            return success

        for flag, value in self.conditional_should.items():
            if flag in self.data_set:
                continue
            if value.issubset(self.data_set):
                success = False
                if not self.test_mode:
                    print(f"flag: {flag} if one of the following flags are set then this flag must be set {value}")
        return success

    def _handle_options(self) -> bool:
        success = True
        if not self.options:
            return success

        for flag, allowed_options in self.options.items():
            value = self.data[flag]
            if value not in allowed_options:
                success = False
                if not self.test_mode:
                    print(f"flag: {flag} {value}: is not part of allowed options {allowed_options}")
        return success

    def _handle_print(self) -> None:
        if self.password_fields is None:
            return
        verbose_val, verbose_found = self._get_cli_var("settipy-verbose")
        cli_verbose = verbose_found and verbose_val is not None and self._truthiness(verbose_val, "settipy-verbose")
        if self.print_at_startup or cli_verbose:
            print(f"starting {sys.argv[0]} with vars:")
            for flag, value in self.data.items():
                if not self.password_fields.get(flag):
                    print(f"\t-{flag}: {value}")

    def _handle_clean(self) -> None:
        self.data_type = None
        self.messages = None
        self.data_set = None
        self.truthy = None
        self.casters = None
        self.list_sep = None
        self.dict_seps = None
        self.dict_list_seps = None
        self.should_be_set = None
        self.conditional_should = None
        self.options = None
        self.password_fields = None

    def parse(self, verbose: bool = False) -> None:
        """Resolve all registered settings from environment and CLI, then validate.

        Args:
            verbose (bool): Print non-password resolved settings at startup.

        Raises:
            SettipyError: If ``parse()`` was already called, or if validation fails in ``test_mode``.
        """
        if verbose:
            self.print_at_startup = True

        if self.parsed:
            raise SettipyError("There is a saying... If you're parsed you can't be parsed again")

        self._handle_help()
        self._handle_encrypted()
        self._handle_env_vars()
        self._handle_cli_vars()
        self._handle_print()

        should_ok = self._handle_should()
        conditional_ok = self._handle_conditional_should()
        options_ok = self._handle_options()
        if not (should_ok and conditional_ok and options_ok):
            if self.test_mode:
                raise SettipyError("Configuration validation failed.")
            sys.exit(1)

        self._handle_clean()
        self.parsed = True


settipy = Settipy()


# pylint: disable=too-many-arguments,too-many-positional-arguments
def _cli_generate(
    key_str: str,
    nonce_hex: str,
    prog: str,
    stdin: Optional[TextIO],
    stdout: TextIO,
    stderr: TextIO,
) -> int:
    secret_input = stdin.readline().rstrip("\r\n") if stdin is not None else getpass.getpass("Password:")

    if key_str:
        print("key is set using key from input, best practice is to leave field empty", file=stderr)
        gen_key = key_str
    else:
        gen_key = generate_pass(AES_KEY_SIZE)

    nonce: Optional[bytes] = bytes.fromhex(nonce_hex) if nonce_hex else None
    message = encrypt(gen_key, secret_input, nonce=nonce)

    cmd = "python3 -m settipy" if prog.endswith("__main__.py") else f"python3 {prog}"
    print(
        f"\ncli: {gen_key}\nenv: {message}\n\n"
        f"{cmd} -settipy-mode decrypt -settipy-key {gen_key} -settipy-input {message}",
        file=stdout,
    )
    return 0


def _cli_encrypt(key_str: str, input_: str, nonce_hex: str, stdout: TextIO, stderr: TextIO) -> int:
    if not key_str:
        print("flag: settipy-key must be set in encrypt mode", file=stderr)
        return 1
    nonce: Optional[bytes] = bytes.fromhex(nonce_hex) if nonce_hex else None
    print(encrypt(key_str, input_, nonce=nonce), file=stdout)
    return 0


def _cli_decrypt(key_str: str, input_: str, nonce_hex: str, stdout: TextIO, stderr: TextIO) -> int:
    if not key_str or not input_:
        print("flags settipy-key and settipy-input must be set in decrypt mode", file=stderr)
        return 1
    nonce: Optional[bytes] = bytes.fromhex(nonce_hex) if nonce_hex else None
    plaintext = decrypt(key_str, input_, nonce=nonce).decode("utf-8")
    print(plaintext, file=stdout)
    return 0


def run_cli(
    argv: Optional[Sequence[str]] = None,
    stdin: Optional[TextIO] = None,
    stdout: Optional[TextIO] = None,
    stderr: Optional[TextIO] = None,
) -> int:
    """Execute the settipy encryption helper CLI (``generate``, ``encrypt``, ``decrypt``).

    Args:
        argv (Optional[Sequence[str]]): Command-line argument vector override (defaults to ``sys.argv``).
        stdin (Optional[TextIO]): Optional input stream used when reading passwords in tests.
        stdout (Optional[TextIO]): Output stream override (defaults to ``sys.stdout``).
        stderr (Optional[TextIO]): Error stream override (defaults to ``sys.stderr``).

    Returns:
        int: Process exit status code (``0`` on success, ``1`` on invalid arguments).
    """
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    cli = Settipy()
    cli.set(
        "settipy-mode",
        "",
        "Set the mode ('generate', 'encrypt', 'decrypt')",
        options=("", "generate", "encrypt", "decrypt"),
    )
    cli.set("settipy-key", "", "32-byte ASCII key for encrypt/decrypt", password=True)
    cli.set("settipy-input", "", "Plaintext (for encrypt) or hex payload (for decrypt)", password=True)
    cli.set("settipy-nonce", "", "Optional 24-char hex nonce override (leave empty for embedded random nonce)")

    orig_argv = sys.argv
    try:
        if argv is not None:
            sys.argv = list(argv)
        prog = sys.argv[0] if sys.argv else "settipy"
        cli.parse()
    finally:
        if argv is not None:
            sys.argv = orig_argv

    mode = str(cli.get("settipy-mode"))
    key_str = str(cli.get("settipy-key"))
    input_ = str(cli.get("settipy-input"))
    nonce_hex = str(cli.get("settipy-nonce"))

    if mode == "generate":
        return _cli_generate(key_str, nonce_hex, prog, stdin, out, err)
    if mode == "encrypt":
        return _cli_encrypt(key_str, input_, nonce_hex, out, err)
    if mode == "decrypt":
        return _cli_decrypt(key_str, input_, nonce_hex, out, err)

    print("run with mode generate, encrypt or decrypt\n --settipy-mode generate", file=out)
    return 0


if __name__ == "__main__":
    sys.exit(run_cli())

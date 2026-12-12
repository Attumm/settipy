import getpass
import os
import secrets
import string
import sys

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

AES_KEY_SIZE = 32
GCM_NONCE_SIZE = 12
GCM_TAG_SIZE = 16
LEGACY_NONCE = bytes.fromhex("64a9433eae7ccceee2fc0eda")


def _to_bytes(val):
    if isinstance(val, bytes):
        return val
    return str(val).encode("utf-8")


def _to_nonce_bytes(nonce):
    if isinstance(nonce, bytes):
        raw = nonce
    else:
        raw = bytes.fromhex(nonce)
    if len(raw) != GCM_NONCE_SIZE:
        raise ValueError(f"invalid GCM nonce length {len(raw)} (expected {GCM_NONCE_SIZE} bytes)")
    return raw


def generate_pass(length=AES_KEY_SIZE):
    """Generate a cryptographically random alphanumeric key matching settipy/settingo recipe.

    https://docs.python.org/3/library/secrets.html#recipes-and-best-practices
    """
    if length < 5:
        raise ValueError(f"key length must be at least 5, got {length}")
    alphabet = string.ascii_letters + string.digits
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(length))
        if (any(c.islower() for c in password)
                and any(c.isupper() for c in password)
                and sum(c.isdigit() for c in password) >= 3):
            return password


generate_key = generate_pass


def encrypt_with_nonce(key, raw, nonce):
    """Encrypt plaintext using AES-GCM with an explicit 12-byte nonce (no nonce prefix)."""
    key_bytes = _to_bytes(key)
    nonce_bytes = _to_nonce_bytes(nonce)
    aesgcm = AESGCM(key_bytes)
    ct = aesgcm.encrypt(nonce_bytes, _to_bytes(raw), None)
    return ct.hex()


def encrypt(key, raw, nonce=None):
    """Encrypt plaintext using AES-GCM.

    When nonce is None, generates a fresh 12-byte random nonce and returns
    <24-char hex nonce><hex ciphertext+tag> (compatible with settingo.Encrypt).
    When nonce is explicitly provided, encrypts with that nonce without prefixing.
    """
    if nonce is not None:
        return encrypt_with_nonce(key, raw, nonce)
    fresh_nonce = secrets.token_bytes(GCM_NONCE_SIZE)
    ct_hex = encrypt_with_nonce(key, raw, fresh_nonce)
    return fresh_nonce.hex() + ct_hex


def decrypt_with_nonce(key, message, nonce):
    """Decrypt a hex-encoded AES-GCM ciphertext+tag using an explicit 12-byte nonce."""
    key_bytes = _to_bytes(key)
    nonce_bytes = _to_nonce_bytes(nonce)
    enc = bytes.fromhex(message)
    aesgcm = AESGCM(key_bytes)
    return aesgcm.decrypt(nonce_bytes, enc, None)


def decrypt(key, message, nonce=None, fallback_nonce=LEGACY_NONCE):
    """Decrypt a hex-encoded AES-GCM payload.

    When nonce is explicitly passed, decrypts directly with that nonce.
    Otherwise attempts embedded 12-byte random nonce decryption (<nonce><ciphertext+tag>)
    and falls back to fallback_nonce (if provided) for backwards compatibility with
    legacy static-nonce payloads.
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
            return aesgcm.decrypt(embedded_nonce, ct, None)
        except InvalidTag:
            if fallback_nonce is None:
                raise

    if fallback_nonce is not None and len(raw) >= GCM_TAG_SIZE:
        return aesgcm.decrypt(_to_nonce_bytes(fallback_nonce), raw, None)

    raise InvalidTag("encrypted payload too short to contain nonce and GCM tag")


class Settipy:
    """Manage configuration settings across CLI flags, environment variables, and defaults."""

    def __init__(self):
        self.parsed = False
        self.print_at_startup = False
        self.data_type = {}
        self.messages = {}
        self.data_set = set()
        self.truthy = {"y", "yes", "true", ""}
        self.casters = {
            "str": self._to_str,
            "int": self._to_int,
            "bool": self._truthiness,
            "list": self._to_list,
            "dict": self._to_dict,
            "dict_list": self._to_dict_list,
        }
        self.list_sep = {}
        self.dict_seps = {}
        self.dict_list_seps = {}
        self.should_be_set = {}
        self.conditional_should = {}
        self.options = {}
        self.password_fields = {}

        self.test_mode = False

        # Retained after parse()
        self.data = {}
        self.encrypted = {}
        self.nonce = LEGACY_NONCE

    def __getitem__(self, key):
        return self.data[key]

    def _to_str(self, v, flag):
        return str(v)

    def _to_int(self, v, flag):
        return int(v)

    def _to_list(self, v, flag):
        return v.split(self.list_sep[flag])

    def _to_dict(self, v, flag):
        item_sep, key_sep = self.dict_seps[flag]
        result = {}
        for item in v.split(item_sep):
            key, value = item.split(key_sep)
            result[key] = value
        return result

    def _to_dict_list(self, v, flag):
        item_sep, key_sep, sep = self.dict_list_seps[flag]
        result = {}
        for item in v.split(item_sep):
            key, values = item.split(key_sep)
            result[key] = values.split(sep)
        return result

    def _truthiness(self, v, flag):
        return str(v).lower() in self.truthy

    def _cast(self, v, flag):
        type_ = self.data_type[flag]
        return self.casters[type_](v, flag)

    def _set(self, flag_name, default, message, type_, should, should_if, options, password, encrypted):
        if not encrypted:
            self.data[flag_name] = default
        self.data_type[flag_name] = "encrypted" if encrypted else type_
        self.messages[flag_name] = message
        if should:
            self.should_be_set[flag_name] = default
        if options:
            opts = list(options)
            self.options[flag_name] = [x for i, x in enumerate(opts) if x not in opts[:i]]
        if password:
            self.password_fields[flag_name] = True
        if should_if:
            self.conditional_should[flag_name] = set(should_if)
        if encrypted:
            self.encrypted[flag_name] = None

    def set(self, flag_name, default, message, type_="str", should=False, should_if=tuple(), options=tuple(), password=False, encrypted=False):
        self._set(flag_name, default, message, type_, should, should_if, options, password, encrypted)

    def set_int(self, flag_name, default, message, should=False, should_if=tuple(), options=tuple(), password=False):
        self._set(flag_name, default, message, "int", should, should_if, options, password, encrypted=False)

    def set_bool(self, flag_name, default, message, should=False, should_if=tuple(), options=tuple(), password=False):
        self._set(flag_name, default, message, "bool", should, should_if, options, password, encrypted=False)

    def set_list(self, flag_name, default, message, sep=",", should=False, should_if=tuple(), options=tuple(), password=False):
        self.list_sep[flag_name] = sep
        self._set(flag_name, default, message, "list", should, should_if, options, password, encrypted=False)

    def set_dict(self, flag_name, default, message, key_sep=":", item_sep=";", should=False, should_if=tuple(), options=tuple(), password=False):
        self.dict_seps[flag_name] = item_sep, key_sep
        self._set(flag_name, default, message, "dict", should, should_if, options, password, encrypted=False)

    def set_dict_list(self, flag_name, default, message, sep=",", key_sep=":", item_sep=";", should=False, should_if=tuple(), options=tuple(), password=False):
        self.dict_list_seps[flag_name] = item_sep, key_sep, sep
        self._set(flag_name, default, message, "dict_list", should, should_if, options, password, encrypted=False)

    def get(self, k):
        return self.data[k]

    def get_int(self, k: str) -> int:
        return self.data[k]

    def get_bool(self, k: str) -> bool:
        return self.data[k]

    def get_list(self, k: str) -> list:
        return self.data[k]

    def get_dict(self, k: str) -> dict:
        return self.data[k]

    def get_encrypted(self, k: str) -> str:
        key, message = self.encrypted[k]
        result = decrypt(key, message, fallback_nonce=self.nonce)
        return result.decode("utf-8")

    def _get_env_var(self, flag):
        return os.environ.get(flag), flag in os.environ

    def _parse_cli(self, pos):
        pos += 1
        result = sys.argv[pos] if len(sys.argv) > pos else ""
        if result[:1] == "-":
            result = ""
        return result

    def _get_cli_var(self, flag):
        single = "-" + flag
        double = "--" + flag
        single_eq = single + "="
        double_eq = double + "="

        found = False
        value = None
        for idx in range(1, len(sys.argv)):
            arg = sys.argv[idx]
            if arg == single or arg == double:
                value = self._parse_cli(idx)
                found = True
            elif arg.startswith(double_eq):
                value = arg[len(double_eq):]
                found = True
            elif arg.startswith(single_eq):
                value = arg[len(single_eq):]
                found = True
        return value, found

    def _handle_encrypted(self):
        for flag in self.encrypted.keys():
            env_val, env_found = self._get_env_var(flag)
            if not env_found:
                raise ValueError(f"flag: {flag} encrypted setting missing ciphertext in environment variable")
            self.data_set.add(flag)

            cli_val, cli_found = self._get_cli_var(flag)
            if not cli_found:
                raise ValueError(f"flag: {flag} encrypted setting missing key in CLI flag")
            self.data_set.add(flag)

            self.encrypted[flag] = cli_val.encode("utf-8"), env_val

    def _handle_env_vars(self):
        for flag in self.data.keys():
            value, found = self._get_env_var(flag)
            if found:
                self.data_set.add(flag)
                self.data[flag] = self._cast(value, flag)

    def _handle_cli_vars(self):
        for flag in self.data.keys():
            value, found = self._get_cli_var(flag)
            if found:
                self.data_set.add(flag)
                self.data[flag] = self._cast(value, flag)

    def _handle_help(self):
        if "--help" in sys.argv:
            print(f"usage of {sys.argv[0]}")
            for flag, default in self.data.items():
                type_, message = self.data_type[flag], self.messages[flag]
                print(f"\t-{flag} {type_} - default: {default}")
                print(f"\t\t{message}")
            sys.exit()

    def _handle_should(self):
        """Ensure all flags marked should=True were explicitly provided via env or CLI."""
        success = True
        if not self.should_be_set:
            return success

        for flag in self.should_be_set:
            if flag in self.data_set:
                continue
            success = False
            if not self.test_mode:
                message = self.messages[flag]
                print(f"flag: {flag} {message}: should be set")

        return success

    def _handle_conditional_should(self):
        """Ensure flags with should_if prerequisites are set whenever all prerequisites are set."""
        success = True
        if not self.conditional_should:
            return success

        for flag, value in self.conditional_should.items():
            if flag in self.data_set:
                continue
            if value.issubset(self.data_set):
                success = False
                if not self.test_mode:
                    print(f"flag: {flag} if one of the following flags are set then this flag must be set {value}")
        return success

    def _handle_options(self):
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

    def _handle_print(self):
        verbose_val, verbose_found = self._get_cli_var("settipy-verbose")
        cli_verbose = verbose_found and self._truthiness(verbose_val, "settipy-verbose")
        if self.print_at_startup or cli_verbose:
            print("starting {} with vars:".format(sys.argv[0]))
            for flag, value in self.data.items():
                if not self.password_fields.get(flag):
                    print(f"\t-{flag}: {value}")

    def _handle_clean(self):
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
        if verbose:
            self.print_at_startup = True

        if self.parsed:
            raise Exception("There is a saying... If you're parsed you can't be parsed again")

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
                raise Exception
            sys.exit(1)

        self._handle_clean()
        self.parsed = True


settipy = Settipy()


def _cli_generate(key_str, nonce_hex, prog, stdin, stdout, stderr):
    if stdin is not None:
        pswd = stdin.readline().rstrip("\r\n")
    else:
        pswd = getpass.getpass("Password:")

    if key_str:
        print("key is set using key from input, best practice is to leave field empty", file=stderr)
        gen_key = key_str
    else:
        gen_key = generate_pass(AES_KEY_SIZE)

    nonce = bytes.fromhex(nonce_hex) if nonce_hex else None
    message = encrypt(gen_key, pswd, nonce=nonce)

    cmd = "python3 -m settipy" if prog.endswith("__main__.py") else f"python3 {prog}"
    print(
        f"\ncli: {gen_key}\nenv: {message}\n\n"
        f"{cmd} -settipy-mode decrypt -settipy-key {gen_key} -settipy-input {message}",
        file=stdout,
    )
    return 0


def _cli_encrypt(key_str, input_, nonce_hex, stdout, stderr):
    if not key_str:
        print("flag: settipy-key must be set in encrypt mode", file=stderr)
        return 1
    nonce = bytes.fromhex(nonce_hex) if nonce_hex else None
    print(encrypt(key_str, input_, nonce=nonce), file=stdout)
    return 0


def _cli_decrypt(key_str, input_, nonce_hex, stdout, stderr):
    if not key_str or not input_:
        print("flags settipy-key and settipy-input must be set in decrypt mode", file=stderr)
        return 1
    nonce = bytes.fromhex(nonce_hex) if nonce_hex else None
    plaintext = decrypt(key_str, input_, nonce=nonce).decode("utf-8")
    print(plaintext, file=stdout)
    return 0


def run_cli(argv=None, stdin=None, stdout=None, stderr=None):
    out = stdout if stdout is not None else sys.stdout
    err = stderr if stderr is not None else sys.stderr
    cli = Settipy()
    cli.set("settipy-mode", "", "Set the mode ('generate', 'encrypt', 'decrypt')", options=("", "generate", "encrypt", "decrypt"))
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

    mode = cli.get("settipy-mode")
    key_str = cli.get("settipy-key")
    input_ = cli.get("settipy-input")
    nonce_hex = cli.get("settipy-nonce")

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

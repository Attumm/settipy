import io
import os
import sys

import unittest
from unittest import mock

import importlib

from cryptography.exceptions import InvalidTag

import settipy


class TestFeatures(unittest.TestCase):
    """
    Took over the testing style from the official argparse.
    https://github.com/python/cpython/blob/main/Lib/test/test_argparse.py#L182
    """

    def setUp(self):
        importlib.reload(settipy)

    def tearDown(self):
        pass

    def test_happy_path_default(self):
        setpy = settipy.settipy

        expected = "default value for foobar"
        setpy.set(
            flag_name="FOOBAR",
            default=expected,
            message="explain why something is foobar"
        )
        setpy.parse()
        self.assertEqual(expected, setpy.get("FOOBAR"))

    def test_happy_path_get_pythonic(self):
        setpy = settipy.settipy

        expected = "default value for foobar"
        setpy.set(
            flag_name="FOOBAR",
            default=expected,
            message="explain why something is foobar"
        )
        setpy.parse()
        self.assertEqual(expected, setpy["FOOBAR"])

    def test_happy_path_env(self):
        setpy = settipy.settipy

        expected = "value set in env"
        patched_environ = {"FOOBAR": expected}

        with mock.patch.dict(os.environ, patched_environ, clear=True):
            setpy.set(
                flag_name="FOOBAR",
                default="default value for foobar",
                message="explain why something is foobar"
            )
            setpy.parse()
            self.assertEqual(expected, setpy.get("FOOBAR"))

    def test_happy_path_cli(self):
        setpy = settipy.settipy

        expected = "value_set_with_cli"

        patched_argv = ["./foo.py", "--FOOBAR", expected]
        with mock.patch.object(sys, "argv", patched_argv):
            setpy.set(
                flag_name="FOOBAR",
                default="default value for foobar",
                message="explain why something is foobar"
            )
            setpy.parse()
            self.assertEqual(expected, setpy.get("FOOBAR"))

    def test_happy_path_order_of_precedence_cli(self):
        setpy = settipy.settipy

        expected = "value_set_with_cli"
        not_expected = "value_set_with_env"
        patched_argv = ["./foo.py", "--FOOBAR", expected]
        patched_environ = {"FOOBAR": not_expected}

        with mock.patch.dict(os.environ, patched_environ, clear=True):
            with mock.patch.object(sys, "argv", patched_argv):
                setpy.set(
                    flag_name="FOOBAR",
                    default="default value for foobar",
                    message="explain why something is foobar"
                )
                setpy.parse()
                self.assertEqual(expected, setpy.get("FOOBAR"))

    def test_happy_path_order_of_precedence_switched_mocking(self):
        setpy = settipy.settipy

        expected = "value_set_with_cli"
        not_expected = "value_set_with_env"
        patched_argv = ["./foo.py", "--FOOBAR", expected]
        patched_environ = {"FOOBAR": not_expected}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set(
                    flag_name="FOOBAR",
                    default="default value for foobar",
                    message="explain why something is foobar"
                )
                setpy.parse()
                self.assertEqual(expected, setpy.get("FOOBAR"))

    def test_var_not_set(self):
        setpy = settipy.settipy

        cli_value = "value_set_with_cli"
        env_value = "value_set_with_env"
        patched_argv = ["./foo.py", "--FOOBAR", cli_value]
        patched_environ = {"FOOBAR": env_value}

        flag_name = "DOENST_EXIT"

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set(
                    flag_name="FOOBAR",
                    default="default value for foobar",
                    message="explain why something is foobar"
                )
                setpy.parse()

                with self.assertRaises(KeyError):
                    setpy.get(flag_name)

    def test_var_should_be_set_and_is_env(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "value_set_with_cli"
        env_value = "value_set_with_env"
        flag_name = "FOOBAR"
        patched_argv = ["./foo.py", "--something", cli_value]
        patched_environ = {flag_name: env_value}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set(
                    flag_name=flag_name,
                    default="default value for foobar",
                    message="explain why something is foobar",
                    should=True
                )
                setpy.parse()
                self.assertEqual(env_value, setpy.get(flag_name))

    def test_var_should_be_set(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "value_set_with_cli"
        env_value = "value_set_with_env"
        patched_argv = ["./foo.py", "--FOOBAR", cli_value]
        patched_environ = {"FOOBAR": env_value}

        flag_name = "DOENST_EXIT"
        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set(
                    flag_name=flag_name,
                    default="default value for foobar",
                    message="explain why something is foobar",
                    should=True
                )

                with self.assertRaises(Exception):
                    setpy.parse()

    def test_var_should_be_of_options(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "value_set_env"
        env_value = "value_set_with_env"
        patched_argv = ["./foo.py", "--FOOBAR", cli_value]
        patched_environ = {"FOOBAR": env_value}

        flag_name = "FOOBAR"
        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set(
                    flag_name=flag_name,
                    default="default value for foobar",
                    message="explain why something is foobar",
                    options=["foo", "bar"],
                )

                with self.assertRaises(Exception):
                    setpy.parse()

    def test_happy_path_multiple(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "cli-set"
        env_value = "env-set"
        patched_argv = ["./foo.py", "-a", cli_value]
        patched_environ = {"b": env_value}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set("b", "default b", "msg b")
                setpy.set("c", "default c", "msg c")
                setpy.set("d", "default d", "msg d")
                setpy.set("e", "default e", "msg e")
                setpy.parse()

                self.assertEqual(cli_value, setpy["a"])
                self.assertEqual(env_value, setpy["b"])
                self.assertEqual("default c", setpy["c"])
                self.assertEqual("default d", setpy["d"])
                self.assertEqual("default e", setpy["e"])

    def test_happy_path_multiple_should(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "cli-set"
        env_value = "env-set"
        patched_argv = ["./foo.py", "-a", cli_value]
        patched_environ = {"b": env_value}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set("b", "default b", "msg b", should=True)
                setpy.set("c", "default c", "msg c")
                setpy.set("d", "default d", "msg d")
                setpy.set("e", "default e", "msg e")
                setpy.parse()

                self.assertEqual(cli_value, setpy["a"])
                self.assertEqual(env_value, setpy["b"])
                self.assertEqual("default c", setpy["c"])
                self.assertEqual("default d", setpy["d"])
                self.assertEqual("default e", setpy["e"])

    def test_happy_path_multiple_should_if(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "cli-set"
        env_value = "env-set"
        patched_argv = ["./foo.py", "-a", cli_value]
        patched_environ = {"b": env_value}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set("b", "default b", "msg b", should_if=["a"])
                setpy.set("c", "default c", "msg c")
                setpy.set("d", "default d", "msg d")
                setpy.set("e", "default e", "msg e")
                setpy.parse()

                self.assertEqual(cli_value, setpy["a"])
                self.assertEqual(env_value, setpy["b"])
                self.assertEqual("default c", setpy["c"])
                self.assertEqual("default d", setpy["d"])
                self.assertEqual("default e", setpy["e"])

    def test_multiple_should_if(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "cli-set"
        env_value = "env-set"
        patched_argv = ["./foo.py", "-a", cli_value]
        patched_environ = {"b": env_value}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set("b", "default b", "msg b")
                setpy.set("c", "default c", "msg c", should_if=["b"])
                setpy.set("d", "default d", "msg d")
                setpy.set("e", "default e", "msg e")

                with self.assertRaises(Exception):
                    setpy.parse()

    def test_happy_path_multiple_should_if_fixed(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "cli-set"
        env_value = "env-set"
        env_value_2 = "also-env-set"
        patched_argv = ["./foo.py", "-a", cli_value]
        patched_environ = {"b": env_value, "c": env_value_2}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set("b", "default b", "msg b", should_if=["a"])
                setpy.set("c", "default c", "msg c", should_if=["b"])
                setpy.set("d", "default d", "msg d")
                setpy.set("e", "default e", "msg e")
                setpy.parse()

                self.assertEqual(cli_value, setpy["a"])
                self.assertEqual(env_value, setpy["b"])
                self.assertEqual(env_value_2, setpy["c"])
                self.assertEqual("default d", setpy["d"])
                self.assertEqual("default e", setpy["e"])

    def test_multiple_should_if_multiple(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "cli-set"
        env_value = "env-set"
        env_value_2 = "also-env-set"
        patched_argv = ["./foo.py", "-a", cli_value]
        patched_environ = {"b": env_value, "c": env_value_2}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set("b", "default b", "msg b", should_if=["a"])
                setpy.set("c", "default c", "msg c", should_if=["b"])
                setpy.set("d", "default d", "msg d", should_if=["a", "b", "c"])
                setpy.set("e", "default e", "msg e")
                with self.assertRaises(Exception):
                    setpy.parse()

    def test_happy_path_multiple_should_if_multiple_fixed(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        cli_value = "cli-set"
        cli_value_2 = "also-cli-set"
        cli_value_3 = "also-cli-set-too"
        env_value = "env-set"
        patched_argv = ["./foo.py", "-a", cli_value, "--c", cli_value_2, "-d",  cli_value_3]
        patched_environ = {"b": env_value}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set("b", "default b", "msg b", should_if=["a"])
                setpy.set("c", "default c", "msg c", should_if=["b"])
                setpy.set("d", "default d", "msg d", should_if=["a", "b", "c"])
                setpy.set("e", "default e", "msg e")
                setpy.parse()

                self.assertEqual(cli_value, setpy["a"])
                self.assertEqual(env_value, setpy["b"])
                self.assertEqual(cli_value_2, setpy["c"])
                self.assertEqual(cli_value_3, setpy["d"])
                self.assertEqual("default e", setpy["e"])


class TestTypes(unittest.TestCase):
    """
    Took over the testing style from the official argparse.
    https://github.com/python/cpython/blob/main/Lib/test/test_argparse.py#L182
    """

    def setUp(self):
        importlib.reload(settipy)

    def tearDown(self):
        pass

    def test_happy_path_all_cli(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        expected_str = "foobar"
        expected_int = 42
        expected_bool = True
        expected_list = ["a", "b", "c"]
        expected_dict = {"foo": "bar", "foo1": "bar1"}
        expected_dict_list = {
            "foo": ["bar"],
            "foo1": ["bar1", "bar2"]
        }

        cli_str = "foobar"
        cli_int = "42"
        cli_bool = "y"
        cli_list = "a,b,c"
        cli_dict = "foo:bar;foo1:bar1"
        cli_dict_list = "foo:bar;foo1:bar1,bar2"
        patched_argv = [
            "./foo.py",
            "-a", cli_str,
            "-b", cli_int,
            "-c", cli_bool,
            "-d", cli_list,
            "-e", cli_dict,
            "-f", cli_dict_list,
        ]
        patched_environ = {}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set_int("b", 2, "msg b")
                setpy.set_bool("c", False, "msg c")
                setpy.set_list("d", [], "msg d")
                setpy.set_dict("e", {}, "msg e")
                setpy.set_dict_list("f", {}, "msg f")
                setpy.parse()

                self.assertEqual(expected_str, setpy["a"])
                self.assertEqual(expected_int, setpy["b"])
                self.assertEqual(expected_bool, setpy["c"])

                # Assert list
                self.assertCountEqual(expected_list, setpy["d"])
                self.assertListEqual(expected_list, setpy["d"])

                # Assert Dict
                self.assertDictEqual(expected_dict, setpy["e"])
                self.assertDictEqual(expected_dict_list, setpy["f"])

    def test_happy_path_all_env(self):
        setpy = settipy.settipy
        setpy.test_mode = True

        expected_str = "foobar"
        expected_int = 42
        expected_bool = True
        expected_list = ["a", "b", "c"]
        expected_dict = {"foo": "bar", "foo1": "bar1"}
        expected_dict_list = {
            "foo": ["bar"],
            "foo1": ["bar1", "bar2"]
        }

        env_str = "foobar"
        env_int = "42"
        env_bool = "y"
        env_list = "a,b,c"
        env_dict = "foo:bar;foo1:bar1"
        env_dict_list = "foo:bar;foo1:bar1,bar2"
        patched_argv = [
            "./foo.py"
        ]
        patched_environ = {
            "a": env_str,
            "b": env_int,
            "c": env_bool,
            "d": env_list,
            "e": env_dict,
            "f": env_dict_list,
        }

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("a", "default a", "msg a")
                setpy.set_int("b", 2, "msg b")
                setpy.set_bool("c", False, "msg c")
                setpy.set_list("d", [], "msg d")
                setpy.set_dict("e", {}, "msg e")
                setpy.set_dict_list("f", {}, "msg f")
                setpy.parse()

                self.assertEqual(expected_str, setpy["a"])
                self.assertEqual(expected_int, setpy["b"])
                self.assertEqual(expected_bool, setpy["c"])

                # Assert list
                self.assertCountEqual(expected_list, setpy["d"])
                self.assertListEqual(expected_list, setpy["d"])

                # Assert Dict
                self.assertDictEqual(expected_dict, setpy["e"])
                self.assertDictEqual(expected_dict_list, setpy["f"])


class TestEncrypted(unittest.TestCase):

    def setUp(self):
        importlib.reload(settipy)

    def tearDown(self):
        pass

    def test_happy_path_encrypted(self):
        setpy = settipy.settipy

        expected = "super_secret"

        """
        $ python3 settipy.py --settipy-mode generate
        Password:

        cli: ObBlV94VqxPkyuVkoh5axrb37yjsGOUD
        env: 2c08897afc32cdd8429d49f377a556b810a4a332325bd5656464fa1c

        """

        patched_argv = ["./foo.py", "--FOOBAR", "ObBlV94VqxPkyuVkoh5axrb37yjsGOUD"]
        patched_environ = {"FOOBAR": "2c08897afc32cdd8429d49f377a556b810a4a332325bd5656464fa1c"}

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set(
                    flag_name="FOOBAR",
                    default="default value for foobar",
                    message="explain why something is foobar",
                    encrypted=True,
                )
                setpy.parse()
                self.assertEqual(expected, setpy.get_encrypted("FOOBAR"))

    def test_random_nonce_unique_per_encryption_and_roundtrip(self):
        key = settipy.generate_key()
        self.assertEqual(32, len(key))

        secret = "correct-horse-battery-staple"
        payload1 = settipy.encrypt(key, secret)
        payload2 = settipy.encrypt(key, secret)
        self.assertNotEqual(payload1, payload2)
        self.assertGreaterEqual(len(bytes.fromhex(payload1)), 28)

        self.assertEqual(secret, settipy.decrypt(key, payload1).decode("utf-8"))
        self.assertEqual(secret, settipy.decrypt(key, payload2).decode("utf-8"))

        setpy = settipy.settipy
        patched_argv = ["./foo.py", f"--DBPASS={key}"]
        patched_environ = {"DBPASS": payload1}
        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                setpy.set("DBPASS", "fallback", "db secret", encrypted=True)
                setpy.parse()
                self.assertEqual(secret, setpy.get_encrypted("DBPASS"))

    def test_explicit_nonce_and_short_legacy_payload_and_tamper(self):
        key = settipy.generate_key()
        custom_nonce = os.urandom(12)
        ct = settipy.encrypt(key, "hi", nonce=custom_nonce)
        self.assertEqual(b"hi", settipy.decrypt(key, ct, nonce=custom_nonce))

        # Short (<12 char) payload encrypted with legacy static nonce still decrypts
        legacy_short = settipy.encrypt_with_nonce(key, "short", settipy.LEGACY_NONCE)
        self.assertEqual(b"short", settipy.decrypt(key, legacy_short))

        # Tampered payload fails authentication
        payload = settipy.encrypt(key, "top-secret")
        flipped = ("0" if payload[-1] != "0" else "1")
        tampered = payload[:-1] + flipped
        with self.assertRaises(InvalidTag):
            settipy.decrypt(key, tampered)

    def test_cli_generate_encrypt_decrypt_modes(self):
        # Generate mode with random key
        gen_out = io.StringIO()
        gen_err = io.StringIO()
        rc = settipy.run_cli(
            argv=["settipy", "--settipy-mode=generate"],
            stdin=io.StringIO("my-cli-secret\n"),
            stdout=gen_out,
            stderr=gen_err,
        )
        self.assertEqual(0, rc)
        lines = [line.strip() for line in gen_out.getvalue().splitlines() if line.strip()]
        cli_key = next(line.split("cli: ", 1)[1] for line in lines if line.startswith("cli: "))
        env_payload = next(line.split("env: ", 1)[1] for line in lines if line.startswith("env: "))

        dec_out = io.StringIO()
        rc = settipy.run_cli(
            argv=["settipy", "-settipy-mode", "decrypt", "-settipy-key", cli_key, "-settipy-input", env_payload],
            stdout=dec_out,
            stderr=io.StringIO(),
        )
        self.assertEqual(0, rc)
        self.assertEqual("my-cli-secret", dec_out.getvalue().strip())

        # Generate mode with explicit key (regression test for custom key branch)
        custom_key = settipy.generate_key()
        custom_out = io.StringIO()
        custom_err = io.StringIO()
        rc = settipy.run_cli(
            argv=["settipy", "--settipy-mode=generate", f"--settipy-key={custom_key}"],
            stdin=io.StringIO("custom-key-secret\n"),
            stdout=custom_out,
            stderr=custom_err,
        )
        self.assertEqual(0, rc)
        self.assertIn("best practice", custom_err.getvalue())
        custom_lines = [line.strip() for line in custom_out.getvalue().splitlines() if line.strip()]
        custom_payload = next(line.split("env: ", 1)[1] for line in custom_lines if line.startswith("env: "))
        self.assertEqual("custom-key-secret", settipy.decrypt(custom_key, custom_payload).decode("utf-8"))


class TestQuirksAndPolish(unittest.TestCase):

    def setUp(self):
        importlib.reload(settipy)

    def test_verbose_prints_resolved_values_without_debug_noise_or_secrets(self):
        setpy = settipy.settipy
        patched_argv = ["./foo.py", "--CLI_VAR=from_cli", "--settipy-verbose"]
        patched_environ = {"ENV_VAR": "from_env", "SECRET_PW": "s3cr3t"}
        buf = io.StringIO()

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                with mock.patch("sys.stdout", buf):
                    setpy.set("CLI_VAR", "default_cli", "cli var")
                    setpy.set("ENV_VAR", "default_env", "env var")
                    setpy.set("DEF_VAR", "default_only", "def var")
                    setpy.set("SECRET_PW", "default_pw", "pw var", password=True)
                    setpy.parse()

        output = buf.getvalue()
        self.assertNotIn("False True", output)
        self.assertNotIn("True False", output)
        self.assertIn("starting ./foo.py with vars:", output)
        self.assertIn("\t-CLI_VAR: from_cli", output)
        self.assertIn("\t-ENV_VAR: from_env", output)
        self.assertIn("\t-DEF_VAR: default_only", output)
        self.assertNotIn("SECRET_PW", output)
        self.assertNotIn("s3cr3t", output)

    def test_validation_does_not_short_circuit_and_shows_allowed_options(self):
        setpy = settipy.settipy
        patched_argv = ["./foo.py", "--TRIGGER=1", "--MODE=invalid"]
        patched_environ = {}
        buf = io.StringIO()

        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, patched_environ, clear=True):
                with mock.patch("sys.stdout", buf):
                    setpy.set("REQUIRED_VAR", "", "must provide", should=True)
                    setpy.set("TRIGGER", "", "trigger flag")
                    setpy.set("DEPENDENT_VAR", "", "needed with trigger", should_if=["TRIGGER"])
                    setpy.set("MODE", "dev", "deploy mode", options=["dev", "staging", "prod"])

                    with self.assertRaises(SystemExit) as ctx:
                        setpy.parse()
                    self.assertEqual(1, ctx.exception.code)

        output = buf.getvalue()
        self.assertIn("flag: REQUIRED_VAR must provide: should be set", output)
        self.assertIn("flag: DEPENDENT_VAR if one of the following flags are set then this flag must be set", output)
        self.assertIn("flag: MODE invalid: is not part of allowed options ['dev', 'staging', 'prod']", output)

    def test_cli_equals_syntax_all_types(self):
        setpy = settipy.settipy
        patched_argv = [
            "./foo.py",
            "-str_flag=hello=world",
            "--int_flag=-42",
            "--bool_false=false",
            "-bool_true=YES",
            "--bool_bare",
            "-list_flag=x,y,z",
            "--dict_flag=k1:v1;k2:v2",
        ]
        with mock.patch.object(sys, "argv", patched_argv):
            with mock.patch.dict(os.environ, {}, clear=True):
                setpy.set("str_flag", "def", "msg")
                setpy.set_int("int_flag", 0, "msg")
                setpy.set_bool("bool_false", True, "msg")
                setpy.set_bool("bool_true", False, "msg")
                setpy.set_bool("bool_bare", False, "msg")
                setpy.set_list("list_flag", [], "msg")
                setpy.set_dict("dict_flag", {}, "msg")
                setpy.parse()

                self.assertEqual("hello=world", setpy["str_flag"])
                self.assertEqual(-42, setpy["int_flag"])
                self.assertFalse(setpy["bool_false"])
                self.assertTrue(setpy["bool_true"])
                self.assertTrue(setpy["bool_bare"])
                self.assertEqual(["x", "y", "z"], setpy["list_flag"])
                self.assertEqual({"k1": "v1", "k2": "v2"}, setpy["dict_flag"])


if __name__ == '__main__':
    unittest.main()

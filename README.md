# settipy

[![PyPI](https://img.shields.io/pypi/v/settipy.svg)](https://pypi.org/project/settipy/)
[![CI](https://github.com/Attumm/settipy/actions/workflows/ci.yml/badge.svg)](https://github.com/Attumm/settipy/actions/workflows/ci.yml)
[![Documentation](https://img.shields.io/badge/docs-sphinx-blue.svg)](https://attumm.github.io/settipy/)
[![Downloads](https://static.pepy.tech/badge/settipy/month)](https://pepy.tech/project/settipy)

## _settings should be simple, and with settipy it is._

settings parses command line and environment variables on one line.
And makes it available throughout the code base. Making using settings in your project as boring and unimportant as it should be.
settings vars is as simple as:
```python
settipy.set("FOO", "default value", "help text")
```
getting vars out has the same level of complexity as setting the value.
```python
settipy["FOO"]
```


## Features
Settipy offers a range of convenient features to help manage configuration settings, such as environment variables and command-line arguments. Here are some of the main features provided by Settipy:

* Unified access to environment variables and command-line arguments: Settipy allows you to access and manage both environment variables and command-line arguments through a single, consistent interface, making it easier to work with these configuration settings.

* Default values and descriptions: Settipy allows you to define default values and descriptions for configuration settings, ensuring that your application always has a fallback value and making it easier for other developers to understand the purpose of each setting.

* Encrypted storage: Settipy provides a secure method for storing sensitive information such as passwords, using a secret splitting technique that divides the data into two separate parts. This method ensures that an attacker would need access to both the process arguments and environment variables to reconstruct the full password, reducing the risk of unauthorized access.

* Flexible parsing: Settipy can be used to parse a wide range of data types, including integers, booleans, lists, dicts, and strings. This makes it suitable for various use cases and simplifies the process of working with different types of configuration settings.

* Easy integration: Settipy is designed to be easy to integrate into your existing projects. Simply import the library and start using it to manage your configuration settings without any complex setup.

* Platform independence: Settipy is compatible with both Unix and Windows systems, ensuring that your configuration settings can be managed consistently across different platforms.


## Example
example of how to use. More can be found in the [example_project](https://github.com/Attumm/settipy/blob/main/example.py)
```python
from settipy import settipy

settipy.set("FOO", "default value", "handy help text")

settipy.parse()

print("foo = ", settipy["FOO"])
```
The above code will produce a program that can be used as follows.
Get handy help text set in the above example on the same line.
This can get very handy when the project grows and is used in different environments
```sh
$ python example.py --help
usage of example.py
	-FOO str - default: default value
		handy help text
```

When no value is given, default value is used
```sh
$ python example.py
foo = default value
```

Running the binary with command line input
```sh
$ python example.py -FOO bar
foo = bar
```
Running the binary with environment variable
```sh
$ FOO=ok python example.py
foo = ok
```

## Order of preference
variables are set with preference
variables on the command line will have highest preference.
This because while testing you might want to override environment
The priority order is as follows
1. Command line input
2. Environment variables
3. Default values

## Types
settipy supports different types. It's possible to use the method "get".
But to be more clear to the reader of the code you can add the type e.g "get_bool".
```python
# string
settipy.set("FOO", "default", "help text")
settipy["FOO"]

# integer
settipy.set_int("FOO_INT", 42, "help text")
settipy["FOO_INT"]

# boolean
settipy.set_bool("FOO_BOOL", True, "help text")
settipy["FOO_BOOL"]

# list
settipy.set_list("FOO_LIST", [1, 2, 3], "help text", sep=".")
settipy["FOO_LIST"]

dic = {
    "foo": ["bar"],
    "foo1": ["bar1", "bar2"],
}
settipy.set_dict_list("foodict", dic, "dict with lists", item_sep=";", key_sep=":", sep=",")
settipy["foodict"]
```

## Var Should be set
settipy supports required settings via `should=True`.
```python
settipy.set("foshure", True, "handy message", should=True)
```

```sh
$ python3 example.py --hamlet_too
flag: foshure handy message: should be set
```

## Verbose mode
Print the variables that are set before your program runs, this can help with debugging or in production.
It's possible to hide variables with setting `password=True`.
Either run the program with `--settipy-verbose` as cli argument or `settipy.parse(verbose=True)`.

## Encryption of passwords

Why use Settipy's encryption feature?

While dedicated security solutions such as Vault provide more comprehensive protection, they can be time-consuming or too complex for simple apps. This can lead to situations where security is neglected or postponed.
Settipy's encryption offers a significantly more secure method of storing sensitive information compared to storing it in plaintext. In some scenarios, this secret splitting technique can provide an adequate level of security, making it a practical and accessible choice for developers.
By dividing a password or other sensitive data into two separate parts, Settipy ensures that an attacker would need access to both the process arguments and environment variables to reconstruct the full password. This approach effectively reduces the risk of unauthorized access and presents a user-friendly solution for securing sensitive data in your application.

* No plaintext storage: Sensitive information is divided into separate parts, ensuring that no plaintext version of the data is stored in any file or memory location.
* Enhanced security: Storing parts of sensitive data in different locations makes it more difficult for attackers to access the full password or sensitive data, as they would need to compromise both the environment variables and command-line arguments.
* Simple and Fast to implement


Run the following command to get a prompt for your password.
```sh
python3 -m settipy --settipy-mode generate
Password:

cli: wNn30Cp3tJPNVvm4OsNYUr42BjY0pRSm
env: 64a9433eae7ccceee2fc0edaa55aae783460f836f8d43c507e9190defc612a930fda9cfd4d

python3 -m settipy -settipy-mode decrypt -settipy-key wNn30Cp3tJPNVvm4OsNYUr42BjY0pRSm -settipy-input 64a9433eae7ccceee2fc0edaa55aae783460f836f8d43c507e9190defc612a930fda9cfd4d
```

Store the env value in your environment
```sh
export DBPASS=64a9433eae7ccceee2fc0edaa55aae783460f836f8d43c507e9190defc612a930fda9cfd4d
```

Run your application
```sh
python main.py --DBPASS=wNn30Cp3tJPNVvm4OsNYUr42BjY0pRSm
```

Example of main below
```python
from settipy import settipy

settipy.set(
    flag_name="DBPASS",
    default="test pass",
    message="secret for the database",
    encrypted=True,
)

settipy.parse()

password = settipy.get_encrypted("DBPASS")
```

## Install
```sh
$ pip install settipy
```

## License

MIT

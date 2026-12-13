from settipy import Settipy, decrypt, encrypt, generate_key

cfg = Settipy()
cfg.set("HOST", "localhost", "server host")
cfg.set_int("PORT", 8080, "server port")
cfg.set_bool("DEBUG", False, "debug mode")
cfg.parse()

assert cfg["HOST"] == "localhost"
assert cfg.get_int("PORT") == 8080
assert cfg.get_bool("DEBUG") is False

key = generate_key()
payload = encrypt(key, "secret-value")
assert decrypt(key, payload).decode("utf-8") == "secret-value"

print("passed assert test")

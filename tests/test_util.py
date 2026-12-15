from src.clash_aggregator.util import fingerprint
def test_fingerprint_ignores_name():
    a = {"name": "HK 01", "type": "ss", "server": "example.com", "port": 443, "cipher": "aes-128-gcm", "password": "x"}
    b = dict(a, name="Hong Kong")
    assert fingerprint(a) == fingerprint(b)

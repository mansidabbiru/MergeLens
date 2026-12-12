# Examples for app/analysis/security/rules/python.yaml. Semgrep checks every annotation:
# a "ruleid" comment means the next line must match that rule; an "ok" one, that it must not.
# This file is never run or imported; it only has to parse.
import hashlib
import os
import pickle
import random
import secrets
import sqlite3
import subprocess
import tempfile

import httpx
import requests
import yaml
from flask import Flask

conn = sqlite3.connect("shop.db")
customer = input()
order_id = input()

# --- mergelens.sql-built-from-string ---
# ruleid: mergelens.sql-built-from-string
conn.execute(f"SELECT * FROM orders WHERE customer = '{customer}'")
# ruleid: mergelens.sql-built-from-string
conn.execute("SELECT * FROM orders WHERE id = %s" % order_id)
# ruleid: mergelens.sql-built-from-string
conn.execute("SELECT * FROM orders WHERE id = {}".format(order_id))
# ruleid: mergelens.sql-built-from-string
conn.execute("SELECT * FROM orders WHERE id = " + order_id)


def orders_for(customer: str) -> list:
    query = f"SELECT id, total FROM orders WHERE customer = '{customer}'"
    # ruleid: mergelens.sql-built-from-string
    return conn.execute(query).fetchall()


# ok: mergelens.sql-built-from-string
conn.execute("SELECT * FROM orders WHERE customer = ?", (customer,))
# ok: mergelens.sql-built-from-string
conn.execute("SELECT COUNT(*) FROM orders")

# --- mergelens.subprocess-shell-true ---
# ruleid: mergelens.subprocess-shell-true
subprocess.run(f"echo {customer} > out.txt", shell=True, check=True)
# ruleid: mergelens.subprocess-shell-true
subprocess.Popen("ls " + customer, shell=True)
# ok: mergelens.subprocess-shell-true
subprocess.run(["echo", customer], check=True)
# ok: mergelens.subprocess-shell-true
subprocess.run(["ls"], shell=False)

# --- mergelens.os-system ---
# ruleid: mergelens.os-system
os.system("rm -rf /tmp/" + customer)
# ruleid: mergelens.os-system
os.popen(f"cat {customer}")
# ok: mergelens.os-system
os.system("clear")

# --- mergelens.eval-exec ---
expression = input()
# ruleid: mergelens.eval-exec
eval(expression, {"total": 10})
# ruleid: mergelens.eval-exec
exec(expression)
# ok: mergelens.eval-exec
eval("1 + 2")

# --- mergelens.pickle-load ---
# ruleid: mergelens.pickle-load
pickle.loads(input().encode())
with open("data.pkl", "rb") as f:
    # ruleid: mergelens.pickle-load
    pickle.load(f)
# ok: mergelens.pickle-load
pickle.dumps({"a": 1})

# --- mergelens.yaml-unsafe-load ---
text = input()
# ruleid: mergelens.yaml-unsafe-load
yaml.load(text)
# ruleid: mergelens.yaml-unsafe-load
yaml.load(text, Loader=yaml.Loader)
# ruleid: mergelens.yaml-unsafe-load
yaml.unsafe_load(text)
# ok: mergelens.yaml-unsafe-load
yaml.load(text, Loader=yaml.SafeLoader)
# ok: mergelens.yaml-unsafe-load
yaml.safe_load(text)

# --- mergelens.tls-verify-disabled ---
# ruleid: mergelens.tls-verify-disabled
requests.get("https://api.example.com", verify=False)
# ruleid: mergelens.tls-verify-disabled
client = httpx.Client(verify=False)
# ok: mergelens.tls-verify-disabled
requests.get("https://api.example.com", timeout=10)
# ok: mergelens.tls-verify-disabled
httpx.Client(verify="/etc/ssl/ca.pem")

# --- mergelens.hardcoded-secret ---
# ruleid: mergelens.hardcoded-secret
ADMIN_API_TOKEN = "demo-admin-token-4f9c2b7e1a"
# ruleid: mergelens.hardcoded-secret
db_password = "S3cr3tP@ssw0rd!"
# ruleid: mergelens.hardcoded-secret
requests.post("https://api.example.com", api_key="sk_live_51Habc123def456")
# ok: mergelens.hardcoded-secret
API_TOKEN = os.environ["API_TOKEN"]
# ok: mergelens.hardcoded-secret
password = ""
# ok: mergelens.hardcoded-secret
SECRET_KEY = "your-secret-key-here"
# ok: mergelens.hardcoded-secret
token_label = "Your access token"

# --- mergelens.weak-hash ---
data = b"hello"
# ruleid: mergelens.weak-hash
hashlib.md5(data)
# ruleid: mergelens.weak-hash
hashlib.sha1(data).hexdigest()
# ok: mergelens.weak-hash
hashlib.md5(data, usedforsecurity=False)
# ok: mergelens.weak-hash
hashlib.sha256(data)

# --- mergelens.insecure-random-secret ---
# ruleid: mergelens.insecure-random-secret
reset_token = str(random.randint(100000, 999999))
# ruleid: mergelens.insecure-random-secret
otp = "".join(random.choice("0123456789") for _ in range(6))
# ok: mergelens.insecure-random-secret
reset_token = secrets.token_urlsafe(32)
# ok: mergelens.insecure-random-secret
shuffled = random.sample([1, 2, 3], 3)

# --- mergelens.debug-enabled ---
app = Flask(__name__)
# ruleid: mergelens.debug-enabled
app.run(debug=True)
# ruleid: mergelens.debug-enabled
DEBUG = True
# ok: mergelens.debug-enabled
app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
# ok: mergelens.debug-enabled
DEBUG = False

# --- mergelens.tempfile-mktemp ---
# ruleid: mergelens.tempfile-mktemp
path = tempfile.mktemp()
# ok: mergelens.tempfile-mktemp
fd, path = tempfile.mkstemp()

# --- mergelens.swallowed-exception ---
# ruleid: mergelens.swallowed-exception
try:
    int(customer)
except Exception:
    pass

# ruleid: mergelens.swallowed-exception
try:
    int(customer)
except:  # noqa: E722
    pass

# ok: mergelens.swallowed-exception
try:
    int(customer)
except ValueError:
    print("not a number")

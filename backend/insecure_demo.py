# created to test insecure code practices - to be deleted later - for SAST testing

import hashlib, os, subprocess, requests, yaml, json

# Hardcoded secret (Semgrep / CodeQL)
API_KEY = "sk_test_1234567890"

# Weak hash (Bandit B303, Semgrep, CodeQL)
def weak_hash(pwd: str) -> str:
    return hashlib.md5(pwd.encode()).hexdigest()

# Command injection risk (Bandit B602/B603, Semgrep, CodeQL)
def run_ls(arg):
    # assume arg comes from user input
    cmd = f"ls {arg}"
    return subprocess.check_output(cmd, shell=True)  # nosec

# Insecure HTTP (Semgrep rule: requests-verify)
def fetch(url):
    return requests.get(url, verify=False).text

# YAML unsafe load (Bandit B506, Semgrep)
def read_yaml(text):
    return yaml.load(text, Loader=yaml.Loader)  # not SafeLoader!

# SQL injection-ish string format (Semgrep / CodeQL)
def sql(user):
    q = "SELECT * FROM users WHERE name = '%s'" % user
    return q

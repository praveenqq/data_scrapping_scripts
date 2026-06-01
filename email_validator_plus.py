#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
email_validator_plus.py
A pragmatic email validation & deliverability checker.

Requirements:
  pip install email-validator dnspython
"""

import os
import re
import ssl
import csv
import time
import json
import socket
import random
import string
import smtplib
from dataclasses import dataclass, asdict, field
from typing import List, Tuple, Optional

from email_validator import validate_email, EmailNotValidError
import dns.resolver

# ------------------------------ Config ------------------------------

DEFAULT_HELO = os.environ.get("EV_HELO", "validator.example.com")
DEFAULT_MAIL_FROM = os.environ.get("EV_MAIL_FROM", "validator@example.com")
SMTP_TIMEOUT = float(os.environ.get("EV_SMTP_TIMEOUT", "12.0"))
SMTP_TRIES = int(os.environ.get("EV_SMTP_TRIES", "1"))      # per MX host
CATCHALL_TRIES = int(os.environ.get("EV_CATCHALL_TRIES", "1"))
SLEEP_BETWEEN_TRIES = float(os.environ.get("EV_SLEEP", "0.8"))

# Best effort STARTTLS (True recommended)
TRY_STARTTLS = os.environ.get("EV_STARTTLS", "1") == "1"

# Minimal curated lists (extend via env files if you want)
ROLE_LOCALPARTS = set(x.strip() for x in """
admin administrator abuse accountant accounts alerts all alumni
billing careers ceo cfo chro cio ciso cmo coo contact contracts
corp corporate career careers commerce compliance connect
customers customerservice dean dev devops dns dpo hr hello help
info jobs legal marketing media news newsletter no-reply noreply
office ops payments postmaster press privacy procurement
reception recruitment report root sales security support sysadmin
team webmaster
""".split())

FREE_PROVIDERS = set(x.strip() for x in """
gmail.com yahoo.com outlook.com hotmail.com live.com aol.com icloud.com
proton.me protonmail.com gmx.com zoho.com yandex.com mail.com
""".split())

DISPOSABLE_SNIPPET = set(x.strip() for x in """
mailinator.com yopmail.com guerrillamail.com 10minutemail.com
tempmail.email temp-mail.org trashmail.com getnada.com throwawaymail.com
""".split())

for env, target in [("EV_FREE_FILE", FREE_PROVIDERS), ("EV_DISPOSABLE_FILE", DISPOSABLE_SNIPPET)]:
    path = os.environ.get(env)
    if path and os.path.exists(path):
        with open(path) as f:
            for line in f:
                d = line.strip().lower()
                if d and not d.startswith("#"):
                    target.add(d)

# ------------------------------ Data classes ------------------------------

@dataclass
class SMTPResult:
    reachable: bool = False
    mx_host: Optional[str] = None
    code: Optional[int] = None
    message: Optional[str] = None
    accepts_rcpt: Optional[bool] = None
    catch_all: Optional[bool] = None
    tried_starttls: bool = False

@dataclass
class EmailReport:
    input: str = ""
    normalized: Optional[str] = None
    local: Optional[str] = None
    domain: Optional[str] = None
    syntax_valid: bool = False
    mx_hosts: List[str] = field(default_factory=list)
    mx_present: bool = False
    spf_present: bool = False
    dmarc_present: bool = False
    is_role_account: bool = False
    is_free_provider: bool = False
    is_disposable: bool = False
    smtp: SMTPResult = field(default_factory=SMTPResult)
    status: str = "unknown"     # valid | invalid | catch_all | accept_all | unknown
    reason: str = ""
    score: int = 0

# ------------------------------ Utils ------------------------------

def _random_localpart(n: int = 12) -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "validcheck_" + "".join(random.choice(alphabet) for _ in range(n))

def _sleep_jitter(base: float = 0.25, spread: float = 0.4):
    time.sleep(base + random.random() * spread)

def resolve_mx(domain: str) -> List[Tuple[int, str]]:
    try:
        answers = dns.resolver.resolve(domain, "MX", lifetime=8.0)
        mx = []
        for rdata in answers:
            mx.append((int(rdata.preference), str(rdata.exchange).rstrip(".")))
        mx.sort(key=lambda x: x[0])
        return mx
    except Exception:
        return []

def txt_records(domain: str) -> List[str]:
    try:
        answers = dns.resolver.resolve(domain, "TXT", lifetime=6.0)
        out = []
        for r in answers:
            # Handle both modern dnspython and older forms
            try:
                parts = [b.decode("utf-8", "ignore") for b in getattr(r, "strings", [])]
                out.append("".join(parts) if parts else str(r.to_text()).strip('"'))
            except Exception:
                out.append(str(r.to_text()).strip('"'))
        return out
    except Exception:
        return []

def has_spf(domain: str) -> bool:
    return any("v=spf1" in t.lower() for t in txt_records(domain))

def has_dmarc(domain: str) -> bool:
    try:
        records = txt_records("_dmarc." + domain)
        return any("v=dmarc1" in t.lower() for t in records)
    except Exception:
        return False

def smtp_rcpt_probe(mx_host: str, from_addr: str, to_addr: str,
                    timeout: float = SMTP_TIMEOUT, try_starttls: bool = True):
    """
    Returns: (code, message, reachable, used_starttls)
    reachable=True means socket/smtp connected & EHLO succeeded
    """
    used_starttls = False
    try:
        server = smtplib.SMTP(timeout=timeout)
        server.connect(mx_host, 25)
        server.ehlo_or_helo_if_needed()
        if try_starttls:
            try:
                context = ssl.create_default_context()
                server.starttls(context=context)
                server.ehlo()
                used_starttls = True
            except smtplib.SMTPException:
                pass  # STARTTLS not supported or blocked

        server.mail(from_addr or "")
        code, msg = server.rcpt(to_addr)
        try:
            server.quit()
        except Exception:
            pass
        return code, (msg.decode("utf-8", "ignore") if isinstance(msg, (bytes, bytearray)) else str(msg)), True, used_starttls
    except (socket.timeout, smtplib.SMTPServerDisconnected, smtplib.SMTPConnectError,
            smtplib.SMTPHeloError, ConnectionRefusedError, OSError) as e:
        return None, str(e), False, used_starttls

def detect_catch_all(mx_host: str, domain: str, from_addr: str,
                     timeout: float = SMTP_TIMEOUT, try_starttls: bool = True) -> Optional[bool]:
    probe = f"{_random_localpart()}@{domain}"
    code, msg, reachable, _ = smtp_rcpt_probe(mx_host, from_addr, probe, timeout=timeout, try_starttls=try_starttls)
    if not reachable or code is None:
        return None  # unknown
    if 200 <= code < 300:
        return True
    if 500 <= code < 600:
        return False
    return None

# ------------------------------ Core validator ------------------------------

def validate_address(email: str, deep: bool = True,
                     helo: str = DEFAULT_HELO, mail_from: str = DEFAULT_MAIL_FROM) -> EmailReport:
    rep = EmailReport(input=email)
    email = email.strip()

    # 1) Syntax & normalization
    try:
        v = validate_email(email, allow_smtputf8=True)
        rep.syntax_valid = True
        rep.normalized = v.normalized
        rep.local = v.local_part
        rep.domain = v.domain
    except EmailNotValidError as e:
        rep.status = "invalid"
        rep.reason = f"syntax: {e}"
        rep.score = 0
        return rep

    domain = (rep.domain or "").lower()

    # 2) basic flags
    rep.is_role_account = (rep.local or "").lower() in ROLE_LOCALPARTS
    rep.is_free_provider = domain in FREE_PROVIDERS
    rep.is_disposable = (domain in DISPOSABLE_SNIPPET) or any(d in domain for d in DISPOSABLE_SNIPPET)

    # 3) DNS
    mx = resolve_mx(domain)
    rep.mx_hosts = [host for _, host in mx]
    rep.mx_present = len(mx) > 0
    rep.spf_present = has_spf(domain)
    rep.dmarc_present = has_dmarc(domain)

    if not rep.mx_present:
        rep.status = "invalid"
        rep.reason = "no MX records"
        rep.score = 5 if rep.syntax_valid else 0
        return rep

    # 4) SMTP handshake & RCPT
    if deep:
        last_code = None
        last_msg = None

        for _, host in mx:
            for _ in range(SMTP_TRIES):
                code, msg, reachable, used_tls = smtp_rcpt_probe(host, mail_from, rep.normalized, timeout=SMTP_TIMEOUT, try_starttls=TRY_STARTTLS)
                last_code, last_msg = code, msg
                if reachable:
                    rep.smtp.reachable = True
                    rep.smtp.mx_host = host
                    rep.smtp.code = code
                    rep.smtp.message = msg
                    rep.smtp.tried_starttls = used_tls
                    rep.smtp.accepts_rcpt = True if (code is not None and 200 <= code < 300) else False
                    break
                _sleep_jitter()
            if rep.smtp.reachable:
                break

        # Catch-all probe only if server was reachable & RCPT accepted/2xx
        if rep.smtp.reachable and rep.smtp.code is not None and 200 <= rep.smtp.code < 300:
            for _ in range(CATCHALL_TRIES):
                ca = detect_catch_all(rep.smtp.mx_host, domain, mail_from, timeout=SMTP_TIMEOUT, try_starttls=TRY_STARTTLS)
                if ca is not None:
                    rep.smtp.catch_all = ca
                    break
                _sleep_jitter()

        # 5) Status derivation
        if not rep.smtp.reachable:
            rep.status = "unknown"
            rep.reason = f"SMTP unreachable: {last_msg or 'no response'}"
        else:
            code = rep.smtp.code or 0
            if 200 <= code < 300:
                if rep.smtp.catch_all is True:
                    rep.status = "catch_all"
                    rep.reason = "server accepts random recipients"
                else:
                    rep.status = "valid"
                    rep.reason = "RCPT accepted"
            elif 500 <= code < 600:
                rep.status = "invalid"
                rep.reason = f"RCPT rejected ({code})"
            else:
                rep.status = "unknown"
                rep.reason = f"ambiguous RCPT response ({code})"
    else:
        rep.status = "unknown"
        rep.reason = "deep check disabled"

    # 6) Scoring (simple heuristic)
    score = 100
    if not rep.syntax_valid: score -= 80
    if not rep.mx_present: score -= 60
    if rep.status == "invalid": score -= 60
    if rep.status == "unknown": score -= 25
    if rep.smtp.catch_all: score -= 20
    if rep.is_disposable: score -= 35
    if rep.is_free_provider: score -= 10
    if rep.is_role_account: score -= 10
    if not rep.spf_present: score -= 5
    if not rep.dmarc_present: score -= 5
    rep.score = max(0, min(100, score))

    return rep

# ------------------------------ CLI ------------------------------

def _print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))

def run_cli():
    import argparse
    ap = argparse.ArgumentParser(description="Email validator (DNS/MX/SMTP/catch-all).")
    ap.add_argument("input", nargs="*", help="Emails or a path to a file with one email per line.")
    ap.add_argument("--file", "-f", help="Read emails from file (one per line).")
    ap.add_argument("--json", action="store_true", help="Output JSON.")
    ap.add_argument("--csv", metavar="PATH", help="Write CSV to PATH.")
    ap.add_argument("--no-deep", action="store_true", help="Disable SMTP probes (DNS & syntax only).")
    args = ap.parse_args()

    emails: List[str] = []
    if args.file:
        with open(args.file) as fh:
            for line in fh:
                line = line.strip()
                if line:
                    emails.append(line)
    for x in args.input:
        if os.path.exists(x):
            with open(x) as fh:
                for line in fh:
                    line = line.strip()
                    if line:
                        emails.append(line)
        else:
            emails.append(x)

    results = []
    for e in emails:
        _sleep_jitter(0.2, 0.6)
        rep = validate_address(e, deep=(not args.no_deep))
        results.append(rep)

    if args.json and not args.csv:
        _print_json([asdict(r) for r in results])
    elif args.csv:
        cols = [
            "input","normalized","local","domain","syntax_valid",
            "mx_present","mx_hosts","spf_present","dmarc_present",
            "is_role_account","is_free_provider","is_disposable",
            "status","reason","score",
            "smtp.reachable","smtp.mx_host","smtp.code","smtp.message",
            "smtp.accepts_rcpt","smtp.catch_all","smtp.tried_starttls"
        ]
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            for r in results:
                smtp = r.smtp
                row = [
                    r.input, r.normalized, r.local, r.domain, r.syntax_valid,
                    r.mx_present, ";".join(r.mx_hosts or []), r.spf_present, r.dmarc_present,
                    r.is_role_account, r.is_free_provider, r.is_disposable,
                    r.status, r.reason, r.score,
                    smtp.reachable, smtp.mx_host, smtp.code, (smtp.message or "").replace("\n"," "),
                    smtp.accepts_rcpt, smtp.catch_all, smtp.tried_starttls
                ]
                w.writerow(row)
        print(f"Wrote {len(results)} rows to {args.csv}")
    else:
        for r in results:
            print(f"\n{r.input} → {r.status.upper()} [{r.score}]")
            print(f"  reason: {r.reason}")
            print(f"  domain: {r.domain} | mx_present={r.mx_present} | mx={', '.join(r.mx_hosts or [])}")
            print(f"  flags: role={r.is_role_account} free={r.is_free_provider} disposable={r.is_disposable}")
            print(f"  auth: SPF={r.spf_present} DMARC={r.dmarc_present}")
            if r.smtp and r.smtp.mx_host:
                print(f"  smtp: host={r.smtp.mx_host} code={r.smtp.code} rcpt_ok={r.smtp.accepts_rcpt} catch_all={r.smtp.catch_all} tls={r.smtp.tried_starttls}")

if __name__ == "__main__":
    run_cli()

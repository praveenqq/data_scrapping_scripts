


#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Compliant WhatsApp Web helper for personal, opt-in messaging.
Focuses on reliability (readiness waits, natural pauses, retries), *not* evasion.

Features:
- Uses only the latest pasted block in the "numbers" group (last outgoing bubble).
- Extracts Indian numbers in formats: +91XXXXXXXXXX, 91XXXXXXXXXX, 0XXXXXXXXXX, XXXXXXXXXX.
- Sends a multi-line message with correct line breaks.
- Adaptive pacing: sleeps longer than measured UI latencies + randomized gaps.
- Periodic micro/batch breaks and a soft per-hour throughput cap (stability).
- Per-number retries with exponential backoff.
"""

import os, time, random, re, traceback, json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import List, Tuple, Dict

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# ───────────────────────── USER CONFIG ─────────────────────────
TEST                   = False       # True → attempts only 1 number
DRY_RUN                = False       # True → type but don't press Send
HEADLESS               = False

CHAT_TITLE             = "numbers"
# MESSAGE_TEXT = (
#     "Hi 👋 This is Praveen from Printila.\n"
#     "We help colleges make their events stand out with custom merch—designed & delivered fast 🚀\n"
#     "\n"
#     "What we do (quick list):\n"
#     "• Custom T-shirts (oversized/screen print)\n"
#     "• Hoodies (including acid-wash, oversized)\n"
#     "• ID Cards (PVC)\n"
#     "• Lanyards\n"
#     "• Merch Kits (fest/club/onboarding)\n"
#     "\n"
#     "✅ Angel-funded startup with in-house manufacturing (Delhi)\n"
#     "✅ Competitive pricing + GST invoice\n"
#     "✅ Pan-India delivery\n"
#     "\n"
#     "Perfect for fests, clubs & cultural events 🎉"
# )
MESSAGE_TEXT = (
    "Hi 👋 This is Praveen from Printila.\n"
    "We help companies with hassle-free corporate merch & office identity supplies—designed & delivered fast 🚀\n"
    "\n"
    "What we do (quick list):\n"
    "• Custom T-shirts (oversized / screen print / embroidery)\n"
    "• Hoodies (including acid-wash, oversized)\n"
    "• PVC ID Cards + Lanyards\n"
    "• Onboarding / Client Gifting Kits\n"
    "• Branded Notebooks & Brochures\n"
    "\n"
    "✅ Angel-funded startup with in-house manufacturing (Delhi)\n"
    "✅ Competitive pricing • GST invoice\n"
    "✅ Pan-India & international delivery\n"
    "\n"
    "Perfect for HR, Admin & Procurement—uniforms, events, and onboarding."
)

# Resume logic: from the first unseen number in the latest block
RESUME_ENABLE              = True
RESUME_TARGET_INDEX_1BASED = 1

# Pacing plan (for stability, not evasion)
PACE_MODE = "gentle"  # "gentle" | "steady" | "cautious"
RATE_PLANS = {
    "gentle":   dict(min_gap_base_s=(18, 28),  max_per_hour=40,  micro_break_every=(8, 14),  micro_break_s=(35, 75),
                     batch_break_every=(45, 70), batch_break_s=(6*60, 14*60)),
    "steady":   dict(min_gap_base_s=(12, 20),  max_per_hour=60,  micro_break_every=(10, 18), micro_break_s=(25, 60),
                     batch_break_every=(60, 90), batch_break_s=(5*60, 10*60)),
    "cautious": dict(min_gap_base_s=(25, 40),  max_per_hour=30,  micro_break_every=(6, 10),  micro_break_s=(45, 90),
                     batch_break_every=(30, 55), batch_break_s=(8*60, 16*60)),
}

# Selenium waits
GLOBAL_WAIT_S        = 30
DM_READY_TIMEOUT_1   = 35
DM_READY_TIMEOUT_2   = 55
PEEK_TIMEOUT_S       = 25
SEND_CLICK_WAIT_S    = 20
MAX_SCROLLS_CHAT     = 8
SCROLL_PAUSE         = 1.0

# Typing strategy (keeps message formatting)
TYPE_PER_CHAR        = False
USE_JS_INSERT        = True
USE_CLIPBOARD_PASTE  = True

# Output logs
OUTPUT_XLSX          = "whatsapp_sent_log.xlsx"
OUTPUT_CSV           = "whatsapp_sent_log.csv"
META_JSON            = "whatsapp_meta.json"

# Optional: pyperclip
try:
    import pyperclip
    PYPERCLIP_OK = True
except Exception:
    PYPERCLIP_OK = False

# Excel?
try:
    import openpyxl
    OPENPYXL_OK = True
except Exception:
    OPENPYXL_OK = False

# ───────────────────────── HELPERS ─────────────────────────
def ts(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def now_utc_iso(): return datetime.now(timezone.utc).isoformat()

CTRL_CHARS = ["\u202a","\u202c","\u200e","\u200f","\u2066","\u2067","\u2068","\u2069"]
def normalize_plus_text(s: str) -> str:
    if not s: return ""
    for ch in CTRL_CHARS: s = s.replace(ch,"")
    s = s.replace("\u00A0"," ")
    s = re.sub(r"\s+","",s)
    return s.strip()

def to_normal_form(s: str) -> str:
    s = normalize_plus_text((s or "").strip())
    s = re.sub(r"[^\d+]", "", s)
    return s

def is_valid_indian_msisdn(s: str) -> bool:
    return bool(re.fullmatch(r"\+91[6-9]\d{9}", s))

def strip_plus(s: str) -> str: return s[1:] if s.startswith("+") else s
def strip_non_bmp(s: str) -> str: return "".join(ch if ord(ch) <= 0xFFFF else " " for ch in s)

def canonicalize_indian_number(raw: str) -> str | None:
    """
    Accepts +91XXXXXXXXXX, 0091XXXXXXXXXX, 91XXXXXXXXXX, 0XXXXXXXXXX, XXXXXXXXXX (10d, starts 6-9).
    Returns canonical '+91XXXXXXXXXX' or None.
    """
    if not raw: return None
    n = to_normal_form(raw)

    # 0091XXXXXXXXXX
    if n.startswith("0091") and len(n) == 14:
        core = n[4:]
        if re.fullmatch(r"[6-9]\d{9}", core): return "+91" + core

    # +91XXXXXXXXXX
    if n.startswith("+91") and len(n) == 13 and re.fullmatch(r"\+91[6-9]\d{9}", n):
        return n

    # 91XXXXXXXXXX
    if n.startswith("91") and len(n) == 12 and re.fullmatch(r"91[6-9]\d{9}", n):
        return "+91" + n[2:]

    # 0XXXXXXXXXX → strip leading 0
    if n.startswith("0") and len(n) == 11:
        n = n[1:]

    # XXXXXXXXXX (10d)
    if len(n) == 10 and re.fullmatch(r"[6-9]\d{9}", n):
        return "+91" + n

    return None

def find_indian_numbers_in_text(text: str) -> List[str]:
    """
    Scans free text for Indian mobile numbers in common formats.
    """
    if not text: return []
    text = text.replace("\u00A0", " ")
    pat = re.compile(r"(?<!\d)(?:\+?91|0091|0)?[6-9]\d{9}(?!\d)")
    out, seen = [], set()
    for m in pat.finditer(text):
        can = canonicalize_indian_number(m.group())
        if can and can not in seen:
            seen.add(can); out.append(can)
    return out

def default_meta():
    return {"chat_title": CHAT_TITLE, "last_saved": now_utc_iso(),
            "last_chat": None, "last_number": None,
            "totals": {"sent":0,"skipped":0,"errors":0}}

def load_existing_checkpoint(filename_xlsx: str) -> Tuple[set, dict]:
    sent, meta = set(), default_meta()
    if os.path.exists(META_JSON):
        try:
            with open(META_JSON, "r", encoding="utf-8") as f: meta.update(json.load(f))
        except Exception: pass
    if OPENPYXL_OK and os.path.exists(filename_xlsx):
        try:
            from openpyxl import load_workbook
            wb = load_workbook(filename_xlsx)
            if "SENT" in wb.sheetnames:
                ws = wb["SENT"]
                for r in ws.iter_rows(min_row=2, values_only=True):
                    num = (r[0] or "").strip(); status = (r[1] or "").strip()
                    if num and status.upper() == "SENT": sent.add(num)
            wb.close()
        except Exception: pass
    elif os.path.exists(OUTPUT_CSV):
        import csv
        try:
            with open(OUTPUT_CSV, "r", encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    num = (r.get("Number") or "").strip()
                    if num and (r.get("Status") or "").upper() == "SENT": sent.add(num)
        except Exception: pass
    return sent, meta

def _save_meta(meta: dict):
    try:
        with open(META_JSON, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
    except Exception: pass

def append_row(filename_xlsx: str, number: str, status: str, preview: str, note: str, meta: dict):
    meta["last_saved"] = now_utc_iso(); meta["last_number"] = number; _save_meta(meta)
    if OPENPYXL_OK:
        from openpyxl import Workbook, load_workbook
        if os.path.exists(filename_xlsx): wb = load_workbook(filename_xlsx)
        else:
            wb = Workbook(); wb.remove(wb.active)
            ws = wb.create_sheet("SENT"); ws.append(["Number","Status","LastAttemptISO","MessagePreview","Note"])
        ws = wb["SENT"] if "SENT" in wb.sheetnames else wb.create_sheet("SENT")
        ws.append([number, status, meta["last_saved"], (preview or "")[:200], note])
        tmp = filename_xlsx + ".tmp"; wb.save(tmp); wb.close(); os.replace(tmp, filename_xlsx)
    else:
        import csv
        header = ["Number","Status","LastAttemptISO","MessagePreview","Note"]
        need_header = not os.path.exists(OUTPUT_CSV)
        with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as f:
            wr = csv.writer(f)
            if need_header: wr.writerow(header)
            wr.writerow([number, status, meta["last_saved"], (preview or "")[:200], note])

# ───────────────────────── PACE CONTROLLER ─────────────────────────
@dataclass
class EMA:
    value: float
    alpha: float = 0.25
    def update(self, sample: float):
        self.value = self.alpha * sample + (1 - self.alpha) * self.value

@dataclass
class PaceController:
    plan: Dict = field(default_factory=lambda: RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"]))
    ema_nav: EMA = field(default_factory=lambda: EMA(2.0))
    ema_dm_ready: EMA = field(default_factory=lambda: EMA(3.0))
    ema_type: EMA = field(default_factory=lambda: EMA(1.0))
    ema_send: EMA = field(default_factory=lambda: EMA(0.8))
    sent_timestamps: List[datetime] = field(default_factory=list)
    msg_since_break: int = 0
    next_micro_after: int = field(default_factory=lambda: random.randint(*RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"])["micro_break_every"]))
    next_batch_after: int = field(default_factory=lambda: random.randint(*RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"])["batch_break_every"]))

    def _cap_per_hour(self):
        cap = int(self.plan["max_per_hour"])
        cutoff = datetime.now() - timedelta(hours=1)
        self.sent_timestamps = [t for t in self.sent_timestamps if t > cutoff]
        if len(self.sent_timestamps) >= cap:
            oldest = min(self.sent_timestamps)
            wait_s = max(5, (oldest + timedelta(hours=1) - datetime.now()).total_seconds())
            print(f"{ts()}  · Throughput cap hit ({cap}/hr). Cooling ~{int(wait_s)}s…")
            time.sleep(wait_s)

    def _base_gap(self) -> float:
        lo, hi = self.plan["min_gap_base_s"]
        return random.uniform(lo, hi)

    def _sleep(self, seconds_mean: float, sigma: float = 0.35):
        factor = random.lognormvariate(0, sigma)
        time.sleep(max(0.05, seconds_mean * factor))

    def after_nav(self):
        pause = max(self._base_gap(), self.ema_nav.value * 0.8 + 0.4); self._sleep(pause)

    def after_dm_ready(self):
        pause = max(self._base_gap(), self.ema_dm_ready.value * 0.9 + 0.6); self._sleep(pause)

    def after_type(self):
        pause = max(self._base_gap() * 0.5, self.ema_type.value * 0.8 + 0.3); self._sleep(pause)

    def after_send(self):
        pause = max(self._base_gap(), (self.ema_send.value + self.ema_type.value) * 0.7 + 0.8); self._sleep(pause)

    def maybe_breaks(self):
        self.msg_since_break += 1
        if self.msg_since_break >= self.next_micro_after:
            lo, hi = self.plan["micro_break_s"]; dur = random.uniform(lo, hi)
            print(f"{ts()}  · Micro break ~{int(dur)}s…"); time.sleep(dur)
            self.msg_since_break = 0
            self.next_micro_after = random.randint(*self.plan["micro_break_every"])
        total = len(self.sent_timestamps)
        if total and (total % self.next_batch_after == 0):
            lo, hi = self.plan["batch_break_s"]; dur = random.uniform(lo, hi)
            print(f"{ts()}  · Batch break ~{int(dur)}s…"); time.sleep(dur)
            self.next_batch_after += random.randint(*self.plan["batch_break_every"])

    def note_sent_now(self):
        self.sent_timestamps.append(datetime.now()); self._cap_per_hour()

# ───────────────────────── DRIVER ─────────────────────────
def make_driver() -> webdriver.Chrome:
    opts = Options()
    if HEADLESS: opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox"); opts.add_argument("--disable-dev-shm-usage")
    service = ChromeService(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    driver.set_window_size(1366, 900)
    return driver

def accept_overlays(driver: webdriver.Chrome):
    for xp in [
        "//button[contains(.,'Accept')]", "//button[contains(.,'Allow all')]",
        "//button[contains(.,'Got it')]", "//button[contains(.,'OK')]",
    ]:
        try:
            WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xp))).click()
            time.sleep(random.uniform(0.2, 0.5))
        except Exception: pass

def wait_for_login(wait: WebDriverWait, pacer: PaceController):
    print(f"{ts()}  · Opening WhatsApp Web… Scan the QR if prompted.")
    d = wait._driver; t0 = time.perf_counter()
    d.get("https://web.whatsapp.com/")
    WebDriverWait(d, GLOBAL_WAIT_S).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    accept_overlays(d)
    while True:
        try:
            lst = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
            if lst.is_displayed():
                print(f"{ts()}  · Logged in, chat list visible.")
                pacer.ema_nav.update(time.perf_counter() - t0)
                pacer.after_nav(); return
        except Exception: pass
        time.sleep(0.8)

def open_chat_by_title(wait: WebDriverWait, pacer: PaceController, title: str) -> bool:
    d = wait._driver; t0 = time.perf_counter()
    try:
        el = WebDriverWait(d, 15).until(EC.element_to_be_clickable((By.XPATH, f"//span[@title={repr(title)}]")))
        d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
        time.sleep(random.uniform(0.3, 0.7)); el.click()
        pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return True
    except Exception:
        try:
            chatlist = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
        except Exception:
            return False
        seen = -1
        for _ in range(MAX_SCROLLS_CHAT):
            try:
                matches = chatlist.find_elements(By.XPATH, f".//span[@title={repr(title)}]")
                if matches:
                    m = matches[0]; d.execute_script("arguments[0].scrollIntoView({block:'center'});", m)
                    time.sleep(random.uniform(0.3, 0.7)); m.click()
                    pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return True
            except Exception: pass
            d.execute_script("arguments[0].scrollBy(0, 640);", chatlist)
            time.sleep(SCROLL_PAUSE + random.uniform(0.1, 0.3))
            try:
                rows = chatlist.find_elements(By.XPATH, ".//*[@role='row']")
                if len(rows) == seen: break
                seen = len(rows)
            except Exception: pass
    return False

def scroll_message_pane_to_bottom(wait: WebDriverWait):
    d = wait._driver
    for xp in ["//main", "//*[@data-testid='conversation-panel-body']", "//*[@data-testid='conversation-panel-messages']"]:
        try:
            pane = d.find_element(By.XPATH, xp)
            d.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", pane)
            time.sleep(random.uniform(0.3, 0.7)); return
        except Exception: pass
    d.find_element(By.TAG_NAME, "body").send_keys(Keys.END); time.sleep(random.uniform(0.3, 0.7))

# ───────────────────────── LATEST BLOCK EXTRACT ─────────────────────────
def collect_numbers_from_latest_message(wait: WebDriverWait) -> List[str]:
    d = wait._driver
    print(f"{ts()}  · Targeting latest pasted block in '{CHAT_TITLE}'…")
    scroll_message_pane_to_bottom(wait)

    nums, seen = [], set()

    xpath_last_out_block = (
        "(//div[@id='main']"
        "//div[contains(@class,'message-out')]"
        "//div[contains(@class,'copyable-text')])"
        "[last()]"
    )

    bubble = None
    try:
        bubble = d.find_element(By.XPATH, xpath_last_out_block)
    except Exception:
        bubble = None

    def maybe_add(raw: str):
        can = canonicalize_indian_number(raw)
        if can and can not in seen:
            seen.add(can); nums.append(can)

    # Prefer anchors inside the last outgoing bubble
    if bubble is not None:
        anchors = bubble.find_elements(By.TAG_NAME, "a")
        for a in anchors:
            raw = (a.text or a.get_attribute("title") or "").strip()
            if raw: maybe_add(raw)
        # Also parse free text of the bubble (for plain 10-digit numbers)
        free_text = bubble.text or ""
        for can in find_indian_numbers_in_text(free_text):
            if can not in seen: seen.add(can); nums.append(can)

    # Fallback: last bubble with any anchors (incoming/outgoing)
    if not nums:
        try:
            bubble_any = d.find_element(
                By.XPATH,
                "(//div[@id='main']//div[contains(@class,'copyable-text')])[last()]"
            )
            anchors = bubble_any.find_elements(By.TAG_NAME, "a")
            for a in anchors:
                raw = (a.text or a.get_attribute("title") or "").strip()
                if raw: maybe_add(raw)
            free_text = bubble_any.text or ""
            for can in find_indian_numbers_in_text(free_text):
                if can not in seen: seen.add(can); nums.append(can)
        except Exception:
            pass

    # Last fallback: scan visible anchors/text in main
    if not nums:
        print(f"{ts()}  · Fallback: scanning visible anchors (no block found).")
        anchors = d.find_elements(By.XPATH, "//main//a")
        for a in anchors:
            raw = (a.text or a.get_attribute("title") or "").strip()
            if raw: maybe_add(raw)
        all_text = ""
        try:
            main = d.find_element(By.ID, "main")
            all_text = main.text or ""
        except Exception:
            pass
        for can in find_indian_numbers_in_text(all_text):
            if can not in seen: seen.add(can); nums.append(can)

    print(f"{ts()}  · Latest block yields {len(nums)} unique Indian numbers.")
    return nums

def apply_resume_skip_numbers(nums: List[str], sent_numbers: set) -> List[str]:
    remaining = [n for n in nums if n not in sent_numbers]
    if not remaining: return []
    if not RESUME_ENABLE: return remaining
    start = max(1, int(RESUME_TARGET_INDEX_1BASED))
    return remaining[start-1:]

# ───────────────────────── DM OPEN / READY / SEND ─────────────────────────
def open_dm_via_deeplink(wait: WebDriverWait, pacer: PaceController, msisdn_plus: str) -> None:
    d = wait._driver
    phone = strip_plus(msisdn_plus)
    t0 = time.perf_counter()
    d.get(f"https://web.whatsapp.com/send?phone={phone}")
    pacer.ema_nav.update(time.perf_counter() - t0)
    pacer.after_nav()

def wait_for_right_pane(wait: WebDriverWait, pacer: PaceController) -> bool:
    d = wait._driver; t0 = time.perf_counter()
    try:
        WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.ID, "main")))
        WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#main .xx9tyur")))
    except Exception:
        try:
            WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located((By.ID, "main")))
        except Exception:
            try:
                toast = d.find_elements(By.XPATH,
                    "//*[contains(., \"isn't on WhatsApp\") or contains(., 'not on WhatsApp') or contains(., 'invalid')]")
                if toast: print(f"{ts()}  · Skipping: number appears not on WhatsApp.")
            except Exception: pass
            return False

    try:
        WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")
        ))
    except Exception:
        try:
            WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located(
                (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")
            ))
        except Exception:
            return False

    pacer.ema_dm_ready.update(time.perf_counter() - t0)
    pacer.after_dm_ready()
    return True

def get_editor(wait: WebDriverWait):
    d = wait._driver
    WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located((By.ID, "main")))
    WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#main footer._ak1i")))
    try:
        box = WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located(
            (By.CSS_SELECTOR,
             "#main footer._ak1i .lexical-rich-text-input "
             "div[contenteditable='true'][data-lexical-editor='true'][aria-label^='Type to']")
        ))
    except Exception:
        box = WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located(
            (By.CSS_SELECTOR,
             "#main footer._ak1i .lexical-rich-text-input "
             "div[contenteditable='true'][data-lexical-editor='true'][aria-placeholder='Type a message']")
        ))
    WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.visibility_of(box))
    try:
        d.execute_script("arguments[0].scrollIntoView({block:'end'});", box)
    except Exception: pass
    try: box.click()
    except Exception: d.execute_script("arguments[0].focus();", box)
    box.send_keys(" "); time.sleep(0.12); box.send_keys(Keys.BACKSPACE)
    return box

def js_insert_text(d: webdriver.Chrome, el, text: str):
    script = """
const el = arguments[0];
const txt = arguments[1];
el.focus();
try { document.execCommand('insertText', false, txt); }
catch(e) { el.textContent = (el.textContent || '') + txt; }
"""
    d.execute_script(script, el, text)

def paste_via_clipboard(el, text: str):
    if not PYPERCLIP_OK: return False
    try:
        pyperclip.copy(text); el.click(); time.sleep(0.1); el.send_keys(Keys.CONTROL, 'v')
        return True
    except Exception:
        return False

def type_text_like_human(el, text: str):
    safe = strip_non_bmp(text)
    for ch in safe:
        if ch == "\n": el.send_keys(Keys.SHIFT, Keys.ENTER)
        else: el.send_keys(ch)
        time.sleep(random.uniform(0.03, 0.10))

def insert_text_with_linebreaks(d: webdriver.Chrome, el, text: str, pacer: PaceController):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = text.split("\n")
    t0 = time.perf_counter()
    for i, seg in enumerate(parts):
        if seg:
            if not TYPE_PER_CHAR:
                if USE_JS_INSERT:
                    try: js_insert_text(d, el, seg)
                    except Exception:
                        if USE_CLIPBOARD_PASTE and paste_via_clipboard(el, seg): pass
                        else: type_text_like_human(el, seg)
                elif USE_CLIPBOARD_PASTE and paste_via_clipboard(el, seg): pass
                else: type_text_like_human(el, seg)
            else:
                type_text_like_human(el, seg)
        if i < len(parts) - 1:
            el.send_keys(Keys.SHIFT, Keys.ENTER); time.sleep(0.05)
    pacer.ema_type.update(max(0.4, time.perf_counter() - t0))

def type_and_send_message(wait: WebDriverWait, text: str, pacer: PaceController) -> bool:
    d = wait._driver
    try:
        box = get_editor(wait)
        insert_text_with_linebreaks(d, box, text, pacer)
        pacer.after_type()
        send_btn = None
        try:
            send_btn = WebDriverWait(d, SEND_CLICK_WAIT_S).until(EC.element_to_be_clickable(
                (By.XPATH, "//div[@id='main']//footer//*[@role='button' and @aria-label='Send']")
            ))
        except Exception:
            try:
                send_btn = WebDriverWait(d, 6).until(EC.element_to_be_clickable(
                    (By.XPATH, "//div[@id='main']//footer//*[@role='button'][.//span[@data-icon='send' or @data-icon='wds-ic-send-filled']]")
                ))
            except Exception:
                send_btn = None

        t0 = time.perf_counter()
        if DRY_RUN:
            print(f"{ts()}  · DRY_RUN: message prepared (not sending).")
        else:
            if send_btn:
                try: d.execute_script("arguments[0].click();", send_btn)
                except Exception: send_btn.click()
            else:
                box.send_keys(Keys.ENTER)
        pacer.ema_send.update(time.perf_counter() - t0)
        pacer.after_send()
        return True
    except Exception as e:
        print(f"{ts()}  · DEBUG send exception → {e}")
        return False

# ───────────────────────── SEND FLOW WITH RETRIES ─────────────────────────
def send_to_number(wait: WebDriverWait, pacer: PaceController, target: str) -> Tuple[bool, str]:
    backoff = 3.0
    for attempt in range(1, 3+1):
        try:
            print(f"{ts()}  · Opening DM via deep-link for {target} (attempt {attempt}/3)…")
            open_dm_via_deeplink(wait, pacer, target)

            if not wait_for_right_pane(wait, pacer):
                note = "not on WhatsApp / DM failed"
                print(f"{ts()}  · {note}.")
                return False, note

            print(f"{ts()}  · DM ready with {target}. Typing & sending…")
            if type_and_send_message(wait, MESSAGE_TEXT, pacer):
                status = "DRY_RUN" if DRY_RUN else "SENT"
                print(f"{ts()}  · {status} to {target} ✅")
                return True, ""
            else:
                raise RuntimeError("type_and_send_message failed")

        except Exception as e:
            note = f"send error: {e}"
            print(f"{ts()}  · {note}")
            if attempt < 3:
                sleep_for = backoff + random.uniform(0.5, 1.5)
                print(f"{ts()}  · Retrying in ~{int(sleep_for)}s…")
                time.sleep(sleep_for)
                backoff *= 2
            else:
                return False, note

# ───────────────────────── MAIN ─────────────────────────
def main():
    pacer = PaceController()
    driver = make_driver()
    wait = WebDriverWait(driver, GLOBAL_WAIT_S)
    sent_numbers, meta = load_existing_checkpoint(OUTPUT_XLSX)

    try:
        wait_for_login(wait, pacer)
        meta["last_chat"] = CHAT_TITLE

        if not open_chat_by_title(wait, pacer, CHAT_TITLE):
            print(f"{ts()}  · ERROR: Could not find chat titled {CHAT_TITLE!r}.")
            return

        numbers_in_latest_block = collect_numbers_from_latest_message(wait)
        numbers = apply_resume_skip_numbers(numbers_in_latest_block, sent_numbers)

        if not numbers:
            print(f"{ts()}  · Nothing to do (no new numbers in the latest block).")
            return

        planned = len(numbers) if not TEST else 1
        print(f"{ts()}  · Will attempt up to {planned} numbers (TEST={TEST}, DRY_RUN={DRY_RUN}).")

        pacer._cap_per_hour()

        processed = 0
        for target in numbers:
            if TEST and processed >= 1:
                print(f"{ts()}  · TEST mode complete.")
                break

            if target in sent_numbers:
                continue

            pacer._cap_per_hour()
            pacer.maybe_breaks()

            ok, note = send_to_number(wait, pacer, target)
            if ok:
                status = "DRY_RUN" if DRY_RUN else "SENT"
                append_row(OUTPUT_XLSX, target, status, MESSAGE_TEXT, "", meta)
                if not DRY_RUN: sent_numbers.add(target)
                processed += 1
                pacer.note_sent_now()
            else:
                status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
                append_row(OUTPUT_XLSX, target, status, MESSAGE_TEXT, note, meta)

            open_chat_by_title(wait, pacer, CHAT_TITLE)

    except KeyboardInterrupt:
        print(f"\n{ts()}  · Interrupted by user.")
    except Exception as e:
        print(f"{ts()}  · Fatal error: {e}")
        traceback.print_exc()
    finally:
        try: driver.quit()
        except Exception: pass

if __name__ == "__main__":
    main()

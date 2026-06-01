# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# """
# WhatsApp Web – Excel-column (B) → blocks of 35 → post in 'numbers' → DM each

# WHAT'S NEW (2025-09-22):
# - Added RESUME_FROM_MSISDN: put the last-sent number here (any spacing ok).
#   • If non-empty → we locate it in Excel and start from there (by default AFTER it).
#   • If empty       → start from the very beginning.
# - Also supports the older index-based resume (RESUME_ENABLE + RESUME_TARGET_INDEX_1BASED)
#   as a fallback when RESUME_FROM_MSISDN is empty.

# Notes
# - Reads ONLY column B ('phone_hint') from the first worksheet (or EXCEL_SHEET_NAME).
# - Uses the first EXCEL_MAX_ROWS rows, skipping header & blanks.
# - Pastes the block EXACTLY AS IN SHEET (raw lines) to the 'numbers' chat.
# - Parses the latest bubble, canonicalizes to +91XXXXXXXXXX, then DM-sends MESSAGE_TEXT.
# """

# import os, time, random, re, traceback, json
# from dataclasses import dataclass, field
# from datetime import datetime, timedelta, timezone
# from typing import List, Tuple, Dict, Iterable

# from selenium import webdriver
# from selenium.webdriver.common.by import By
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.chrome.service import Service as ChromeService
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from webdriver_manager.chrome import ChromeDriverManager

# # ───────── USER CONFIG ─────────
# EXCEL_PATH                  = "/home/ghtyghty/Documents/automation/whatsapp/Zero's Arena_ Announcements.xlsx"  # your local .xlsx
# EXCEL_SHEET_NAME            = None     # None → first sheet
# EXCEL_COLUMN_INDEX_1BASED   = 2        # B column = 2
# EXCEL_START_ROW             = 2        # skip header
# EXCEL_MAX_ROWS              = None      # take first 354 entries from column B

# BATCH_SIZE                  = 35       # paste 35 numbers per post
# CHAT_TITLE                  = "numbers"

# TEST                        = False
# DRY_RUN                     = False
# HEADLESS                    = False

# # New: resume-by-number (leave empty to start from beginning)
# RESUME_FROM_MSISDN          = ""   # e.g., "+91 85730 00303" ; "" => start from top
# RESUME_START_AFTER_MATCH    = True                # True: start AFTER the matched number; False: include it again

# # Legacy index-based resume (used only if RESUME_FROM_MSISDN is empty)
# RESUME_ENABLE               = True
# RESUME_TARGET_INDEX_1BASED  = 1

# MESSAGE_TEXT = (
#     "Hi 👋 This is Praveen from Printila.\n"
#     "We help companies with hassle-free corporate merch & office identity supplies 🚀\n"
#      "\n"
#     "What we do:\n"
#     "• Custom T-shirts\n"
#     "• Hoodies \n"
#     "• PVC ID Cards + Lanyards\n"
#     "• Onboarding / Client Gifting Kits\n"
#     "• Branded Notebooks & Brochures\n"
#     "\n"
#     # "✅ Angel-funded startup with in-house manufacturing\n"
#     "✅ Competitive pricing • GST invoice\n"
#     "✅ Pan-India & international delivery\n"
#     "\n"
#     "Perfect for HR, Admin & Procurement—uniforms, events, and onboarding.\n"
#      "https://www.printila.in/\n"
# )

# PACE_MODE = "gentle"
# RATE_PLANS = {
#     "gentle":   dict(min_gap_base_s=(18, 28),  max_per_hour=40,  micro_break_every=(8, 14),  micro_break_s=(35, 75),
#                      batch_break_every=(45, 70), batch_break_s=(6*60, 14*60)),
#     "steady":   dict(min_gap_base_s=(12, 20),  max_per_hour=60,  micro_break_every=(10, 18), micro_break_s=(25, 60),
#                      batch_break_every=(60, 90), batch_break_s=(5*60, 10*60)),
#     "cautious": dict(min_gap_base_s=(25, 40),  max_per_hour=30,  micro_break_every=(6, 10),  micro_break_s=(45, 90),
#                      batch_break_every=(30, 55), batch_break_s=(8*60, 16*60)),
# }

# GLOBAL_WAIT_S        = 30
# DM_READY_TIMEOUT_1   = 35
# DM_READY_TIMEOUT_2   = 55
# PEEK_TIMEOUT_S       = 25
# SEND_CLICK_WAIT_S    = 20
# MAX_SCROLLS_CHAT     = 8
# SCROLL_PAUSE         = 1.0

# TYPE_PER_CHAR        = False
# USE_JS_INSERT        = True
# USE_CLIPBOARD_PASTE  = True

# OUTPUT_XLSX          = "whatsapp_sent_log.xlsx"
# OUTPUT_CSV           = "whatsapp_sent_log.csv"
# META_JSON            = "whatsapp_meta.json"

# # ───────── Optional deps ─────────
# try:
#     import pyperclip
#     PYPERCLIP_OK = True
# except Exception:
#     PYPERCLIP_OK = False

# try:
#     import openpyxl
#     OPENPYXL_OK = True
# except Exception:
#     OPENPYXL_OK = False

# # ───────── Utilities ─────────
# def ts(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
# def now_utc_iso(): return datetime.now(timezone.utc).isoformat()
# CTRL_CHARS = ["\u202a","\u202c","\u200e","\u200f","\u2066","\u2067","\u2068","\u2069"]

# def normalize_plus_text(s: str) -> str:
#     if not s: return ""
#     for ch in CTRL_CHARS: s = s.replace(ch,"")
#     s = s.replace("\u00A0"," ")
#     s = re.sub(r"\s+","",s)
#     return s.strip()

# def to_normal_form(s: str) -> str:
#     s = normalize_plus_text((s or "").strip())
#     s = re.sub(r"[^\d+]", "", s)
#     return s

# def is_valid_indian_msisdn(s: str) -> bool:
#     return bool(re.fullmatch(r"\+91[6-9]\d{9}", s))

# def strip_plus(s: str) -> str: return s[1:] if s.startswith("+") else s
# def strip_non_bmp(s: str) -> str: return "".join(ch if ord(ch) <= 0xFFFF else " " for ch in s)

# def canonicalize_indian_number(raw: str) -> str | None:
#     n = to_normal_form(raw or "")
#     if n.startswith("0091") and len(n) == 14 and re.fullmatch(r"0091[6-9]\d{9}", n): return "+91" + n[4:]
#     if n.startswith("+91") and len(n) == 13 and re.fullmatch(r"\+91[6-9]\d{9}", n): return n
#     if n.startswith("91")  and len(n) == 12 and re.fullmatch(r"91[6-9]\d{9}", n):  return "+91" + n[2:]
#     if n.startswith("0") and len(n) == 11: n = n[1:]
#     if len(n) == 10 and re.fullmatch(r"[6-9]\d{9}", n): return "+91" + n
#     return None

# def find_indian_numbers_in_text(text: str) -> List[str]:
#     if not text: return []
#     text = text.replace("\u00A0", " ")
#     pat = re.compile(r"(?<!\d)(?:\+?91|0091|0)?[6-9]\d{9}(?!\d)")
#     out, seen = [], set()
#     for m in pat.finditer(text):
#         can = canonicalize_indian_number(m.group())
#         if can and can not in seen:
#             seen.add(can); out.append(can)
#     return out

# def default_meta():
#     return {"chat_title": CHAT_TITLE, "last_saved": now_utc_iso(),
#             "last_chat": None, "last_number": None,
#             "totals": {"sent":0,"skipped":0,"errors":0}}

# def load_existing_checkpoint(filename_xlsx: str) -> Tuple[set, dict]:
#     sent, meta = set(), default_meta()
#     if os.path.exists(META_JSON):
#         try:
#             with open(META_JSON, "r", encoding="utf-8") as f: meta.update(json.load(f))
#         except Exception: pass
#     if OPENPYXL_OK and os.path.exists(filename_xlsx):
#         try:
#             from openpyxl import load_workbook
#             wb = load_workbook(filename_xlsx)
#             if "SENT" in wb.sheetnames:
#                 ws = wb["SENT"]
#                 for r in ws.iter_rows(min_row=2, values_only=True):
#                     num = (r[0] or "").strip(); status = (r[1] or "").strip()
#                     if num and status.upper() == "SENT": sent.add(num)
#             wb.close()
#         except Exception: pass
#     elif os.path.exists(OUTPUT_CSV):
#         import csv
#         try:
#             with open(OUTPUT_CSV, "r", encoding="utf-8", newline="") as f:
#                 for r in csv.DictReader(f):
#                     num = (r.get("Number") or "").strip()
#                     if num and (r.get("Status") or "").upper() == "SENT": sent.add(num)
#         except Exception: pass
#     return sent, meta

# def _save_meta(meta: dict):
#     try:
#         with open(META_JSON, "w", encoding="utf-8") as f:
#             json.dump(meta, f, ensure_ascii=False, indent=2)
#     except Exception: pass

# def append_row(filename_xlsx: str, number: str, status: str, preview: str, note: str, meta: dict):
#     meta["last_saved"] = now_utc_iso(); meta["last_number"] = number; _save_meta(meta)
#     if OPENPYXL_OK:
#         from openpyxl import Workbook, load_workbook
#         if os.path.exists(filename_xlsx): wb = load_workbook(filename_xlsx)
#         else:
#             wb = Workbook(); wb.remove(wb.active)
#             ws = wb.create_sheet("SENT"); ws.append(["Number","Status","LastAttemptISO","MessagePreview","Note"])
#         ws = wb["SENT"] if "SENT" in wb.sheetnames else wb.create_sheet("SENT")
#         ws.append([number, status, meta["last_saved"], (preview or "")[:200], note])
#         tmp = filename_xlsx + ".tmp"; wb.save(tmp); wb.close(); os.replace(tmp, filename_xlsx)
#     else:
#         import csv
#         header = ["Number","Status","LastAttemptISO","MessagePreview","Note"]
#         need_header = not os.path.exists(OUTPUT_CSV)
#         with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as f:
#             wr = csv.writer(f)
#             if need_header: wr.writerow(header)
#             wr.writerow([number, status, meta["last_saved"], (preview or "")[:200], note])

# # ───────── Pace ─────────
# @dataclass
# class EMA:
#     value: float
#     alpha: float = 0.25
#     def update(self, sample: float):
#         self.value = self.alpha * sample + (1 - self.alpha) * self.value

# @dataclass
# class PaceController:
#     plan: Dict = field(default_factory=lambda: RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"]))
#     ema_nav: EMA = field(default_factory=lambda: EMA(2.0))
#     ema_dm_ready: EMA = field(default_factory=lambda: EMA(3.0))
#     ema_type: EMA = field(default_factory=lambda: EMA(1.0))
#     ema_send: EMA = field(default_factory=lambda: EMA(0.8))
#     sent_timestamps: List[datetime] = field(default_factory=list)
#     msg_since_break: int = 0
#     next_micro_after: int = field(default_factory=lambda: random.randint(*RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"])["micro_break_every"]))
#     next_batch_after: int = field(default_factory=lambda: random.randint(*RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"])["batch_break_every"]))
#     def _cap_per_hour(self):
#         cap = int(self.plan["max_per_hour"])
#         cutoff = datetime.now() - timedelta(hours=1)
#         self.sent_timestamps = [t for t in self.sent_timestamps if t > cutoff]
#         if len(self.sent_timestamps) >= cap:
#             oldest = min(self.sent_timestamps)
#             wait_s = max(5, (oldest + timedelta(hours=1) - datetime.now()).total_seconds())
#             print(f"{ts()}  · Throughput cap hit ({cap}/hr). Cooling ~{int(wait_s)}s…")
#             time.sleep(wait_s)
#     def _base_gap(self) -> float:
#         lo, hi = self.plan["min_gap_base_s"]; return random.uniform(lo, hi)
#     def _sleep(self, seconds_mean: float, sigma: float = 0.35):
#         factor = random.lognormvariate(0, sigma); time.sleep(max(0.05, seconds_mean * factor))
#     def after_nav(self): self._sleep(max(self._base_gap(), self.ema_nav.value * 0.8 + 0.4))
#     def after_dm_ready(self): self._sleep(max(self._base_gap(), self.ema_dm_ready.value * 0.9 + 0.6))
#     def after_type(self): self._sleep(max(self._base_gap()*0.5, self.ema_type.value * 0.8 + 0.3))
#     def after_send(self): self._sleep(max(self._base_gap(), (self.ema_send.value + self.ema_type.value) * 0.7 + 0.8))
#     def maybe_breaks(self):
#         self.msg_since_break += 1
#         if self.msg_since_break >= self.next_micro_after:
#             lo, hi = self.plan["micro_break_s"]; dur = random.uniform(lo, hi)
#             print(f"{ts()}  · Micro break ~{int(dur)}s…"); time.sleep(dur)
#             self.msg_since_break = 0; self.next_micro_after = random.randint(*self.plan["micro_break_every"])
#         total = len(self.sent_timestamps)
#         if total and (total % self.next_batch_after == 0):
#             lo, hi = self.plan["batch_break_s"]; dur = random.uniform(lo, hi)
#             print(f"{ts()}  · Batch break ~{int(dur)}s…"); time.sleep(dur)
#             self.next_batch_after += random.randint(*self.plan["batch_break_every"])
#     def note_sent_now(self):
#         self.sent_timestamps.append(datetime.now()); self._cap_per_hour()

# # ───────── Selenium plumbing ─────────
# def make_driver() -> webdriver.Chrome:
#     opts = Options()
#     if HEADLESS: opts.add_argument("--headless=new")
#     opts.add_argument("--no-sandbox"); opts.add_argument("--disable-dev-shm-usage")
#     service = ChromeService(ChromeDriverManager().install())
#     driver = webdriver.Chrome(service=service, options=opts)
#     driver.set_window_size(1366, 900)
#     return driver

# def accept_overlays(driver: webdriver.Chrome):
#     for xp in ["//button[contains(.,'Accept')]", "//button[contains(.,'Allow all')]", "//button[contains(.,'Got it')]", "//button[contains(.,'OK')]"]:
#         try:
#             WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xp))).click()
#             time.sleep(random.uniform(0.2, 0.5))
#         except Exception: pass

# def wait_for_login(wait: WebDriverWait, pacer: PaceController):
#     print(f"{ts()}  · Opening WhatsApp Web… Scan the QR if prompted.")
#     d = wait._driver; t0 = time.perf_counter()
#     d.get("https://web.whatsapp.com/")
#     WebDriverWait(d, GLOBAL_WAIT_S).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
#     accept_overlays(d)
#     while True:
#         try:
#             lst = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
#             if lst.is_displayed():
#                 print(f"{ts()}  · Logged in, chat list visible.")
#                 pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return
#         except Exception: pass
#         time.sleep(0.8)

# def open_chat_by_title(wait: WebDriverWait, pacer: PaceController, title: str) -> bool:
#     d = wait._driver; t0 = time.perf_counter()
#     try:
#         el = WebDriverWait(d, 15).until(EC.element_to_be_clickable((By.XPATH, f"//span[@title={repr(title)}]")))
#         d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
#         time.sleep(random.uniform(0.3, 0.7)); el.click()
#         pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return True
#     except Exception:
#         try:
#             chatlist = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
#         except Exception:
#             return False
#         seen = -1
#         for _ in range(MAX_SCROLLS_CHAT):
#             try:
#                 matches = chatlist.find_elements(By.XPATH, f".//span[@title={repr(title)}]")
#                 if matches:
#                     m = matches[0]; d.execute_script("arguments[0].scrollIntoView({block:'center'});", m)
#                     time.sleep(random.uniform(0.3, 0.7)); m.click()
#                     pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return True
#             except Exception: pass
#             d.execute_script("arguments[0].scrollBy(0, 640);", chatlist)
#             time.sleep(SCROLL_PAUSE + random.uniform(0.1, 0.3))
#             try:
#                 rows = chatlist.find_elements(By.XPATH, ".//*[@role='row']")
#                 if len(rows) == seen: break
#                 seen = len(rows)
#             except Exception: pass
#     return False

# def scroll_message_pane_to_bottom(wait: WebDriverWait):
#     d = wait._driver
#     for xp in ["//main", "//*[@data-testid='conversation-panel-body']", "//*[@data-testid='conversation-panel-messages']"]:
#         try:
#             pane = d.find_element(By.XPATH, xp)
#             d.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", pane)
#             time.sleep(random.uniform(0.3, 0.7)); return
#         except Exception: pass
#     d.find_element(By.TAG_NAME, "body").send_keys(Keys.END); time.sleep(random.uniform(0.3, 0.7))

# # ───────── Excel ingestion (column B only) ─────────
# def read_numbers_from_excel_column(path: str,
#                                    sheet_name: str | None,
#                                    col_index_1b: int,
#                                    start_row: int,
#                                    max_rows: int | None) -> List[Dict[str, str]]:
#     if not OPENPYXL_OK:
#         raise RuntimeError("openpyxl is required to read Excel files. pip install openpyxl")
#     if not os.path.exists(path):
#         raise FileNotFoundError(f"Excel not found: {path}")
#     from openpyxl import load_workbook
#     wb = load_workbook(path, data_only=True, read_only=True)
#     ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

#     out, seen = [], set()
#     count = 0
#     it = ws.iter_rows(min_row=start_row, max_row=ws.max_row,
#                       min_col=col_index_1b, max_col=col_index_1b, values_only=True)
#     rowno = start_row - 1
#     for val_tuple in it:
#         rowno += 1
#         (val,) = val_tuple
#         if val is None:
#             continue
#         raw = str(val).strip()
#         cans = find_indian_numbers_in_text(raw) or ([canonicalize_indian_number(raw)] if canonicalize_indian_number(raw) else [])
#         if not cans:
#             continue
#         can = cans[0]
#         if can in seen:
#             continue
#         seen.add(can)
#         out.append({"raw": raw, "canon": can, "row_1b": rowno})
#         count += 1
#         if max_rows and count >= max_rows:
#             break
#     wb.close()
#     return out

# def chunked_items(items: List[Dict[str,str]], n: int) -> Iterable[List[Dict[str,str]]]:
#     buf = []
#     for x in items:
#         buf.append(x)
#         if len(buf) == n:
#             yield buf; buf = []
#     if buf: yield buf

# # ───────── Compose/send text helpers ─────────
# def get_editor(wait: WebDriverWait):
#     d = wait._driver
#     WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located((By.ID, "main")))
#     WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#main footer._ak1i")))
#     try:
#         box = WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR,
#              "#main footer._ak1i .lexical-rich-text-input "
#              "div[contenteditable='true'][data-lexical-editor='true'][aria-label^='Type to']")
#         ))
#     except Exception:
#         box = WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR,
#              "#main footer._ak1i .lexical-rich-text-input "
#              "div[contenteditable='true'][data-lexical-editor='true'][aria-placeholder='Type a message']")
#         ))
#     WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.visibility_of(box))
#     try: d.execute_script("arguments[0].scrollIntoView({block:'end'});", box)
#     except Exception: pass
#     try: box.click()
#     except Exception: d.execute_script("arguments[0].focus();", box)
#     box.send_keys(" "); time.sleep(0.12); box.send_keys(Keys.BACKSPACE)
#     return box

# def js_insert_text(d: webdriver.Chrome, el, text: str):
#     script = """
# const el = arguments[0];
# const txt = arguments[1];
# el.focus();
# try { document.execCommand('insertText', false, txt); }
# catch(e) { el.textContent = (el.textContent || '') + txt; }
# """
#     d.execute_script(script, el, text)

# def paste_via_clipboard(el, text: str):
#     if not PYPERCLIP_OK: return False
#     try:
#         pyperclip.copy(text); el.click(); time.sleep(0.1); el.send_keys(Keys.CONTROL, 'v')
#         return True
#     except Exception:
#         return False

# def type_text_like_human(el, text: str):
#     safe = strip_non_bmp(text)
#     for ch in safe:
#         if ch == "\n": el.send_keys(Keys.SHIFT, Keys.ENTER)
#         else: el.send_keys(ch)
#         time.sleep(random.uniform(0.03, 0.10))

# def insert_text_with_linebreaks(d: webdriver.Chrome, el, text: str, pacer: PaceController):
#     text = text.replace("\r\n", "\n").replace("\r", "\n")
#     parts = text.split("\n")
#     t0 = time.perf_counter()
#     for i, seg in enumerate(parts):
#         if seg:
#             if USE_JS_INSERT:
#                 try: js_insert_text(d, el, seg)
#                 except Exception:
#                     if paste_via_clipboard(el, seg): pass
#                     else: type_text_like_human(el, seg)
#             elif paste_via_clipboard(el, seg): pass
#             else: type_text_like_human(el, seg)
#         if i < len(parts) - 1:
#             el.send_keys(Keys.SHIFT, Keys.ENTER); time.sleep(0.05)
#     pacer.ema_type.update(max(0.4, time.perf_counter() - t0))

# def type_and_send_message(wait: WebDriverWait, text: str, pacer: PaceController) -> bool:
#     d = wait._driver
#     try:
#         box = get_editor(wait)
#         insert_text_with_linebreaks(d, box, text, pacer)
#         pacer.after_type()
#         try:
#             send_btn = WebDriverWait(d, SEND_CLICK_WAIT_S).until(EC.element_to_be_clickable(
#                 (By.XPATH, "//div[@id='main']//footer//*[@role='button' and @aria-label='Send']")
#             ))
#         except Exception:
#             send_btn = None
#         t0 = time.perf_counter()
#         if DRY_RUN:
#             print(f"{ts()}  · DRY_RUN: message prepared (not sending).")
#         else:
#             if send_btn:
#                 try: d.execute_script("arguments[0].click();", send_btn)
#                 except Exception: send_btn.click()
#             else:
#                 box.send_keys(Keys.ENTER)
#         pacer.ema_send.update(time.perf_counter() - t0)
#         pacer.after_send()
#         return True
#     except Exception as e:
#         print(f"{ts()}  · DEBUG send exception → {e}")
#         return False

# # ───────── Collect from latest bubble ─────────
# def collect_numbers_from_latest_message(wait: WebDriverWait) -> List[str]:
#     d = wait._driver
#     print(f"{ts()}  · Targeting latest pasted block in '{CHAT_TITLE}'…")
#     scroll_message_pane_to_bottom(wait)
#     nums, seen = [], set()
#     xpath_last_out_block = ("(//div[@id='main']//div[contains(@class,'message-out')]//div[contains(@class,'copyable-text')])[last()]")
#     bubble = None
#     try: bubble = d.find_element(By.XPATH, xpath_last_out_block)
#     except Exception: bubble = None
#     def maybe_add(raw: str):
#         can = canonicalize_indian_number(raw)
#         if can and can not in seen:
#             seen.add(can); nums.append(can)
#     if bubble is not None:
#         anchors = bubble.find_elements(By.TAG_NAME, "a")
#         for a in anchors:
#             raw = (a.text or a.get_attribute("title") or "").strip()
#             if raw: maybe_add(raw)
#         free_text = bubble.text or ""
#         for can in find_indian_numbers_in_text(free_text):
#             if can not in seen: seen.add(can); nums.append(can)
#     if not nums:
#         print(f"{ts()}  · Fallback: scanning visible anchors.")
#         anchors = d.find_elements(By.XPATH, "//main//a")
#         for a in anchors:
#             raw = (a.text or a.get_attribute("title") or "").strip()
#             if raw: maybe_add(raw)
#     print(f"{ts()}  · Latest block yields {len(nums)} numbers.")
#     return nums

# # ───────── DM open/send ─────────
# def open_dm_via_deeplink(wait: WebDriverWait, pacer: PaceController, msisdn_plus: str) -> None:
#     d = wait._driver; phone = strip_plus(msisdn_plus); t0 = time.perf_counter()
#     d.get(f"https://web.whatsapp.com/send?phone={phone}")
#     pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav()

# def wait_for_right_pane(wait: WebDriverWait, pacer: PaceController) -> bool:
#     d = wait._driver; t0 = time.perf_counter()
#     try:
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.ID, "main")))
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#main .xx9tyur")))
#     except Exception:
#         try:
#             WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located((By.ID, "main")))
#         except Exception:
#             try:
#                 toast = d.find_elements(By.XPATH,
#                     "//*[contains(., \"isn't on WhatsApp\") or contains(., 'not on WhatsApp') or contains(., 'invalid')]")
#                 if toast: print(f"{ts()}  · Skipping: number appears not on WhatsApp.")
#             except Exception: pass
#             return False
#     try:
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")
#         ))
#     except Exception:
#         try:
#             WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located(
#                 (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")
#             ))
#         except Exception:
#             return False
#     pacer.ema_dm_ready.update(time.perf_counter() - t0); pacer.after_dm_ready(); return True

# def type_and_send_pitch_to_dm(wait: WebDriverWait, pacer: PaceController) -> bool:
#     return type_and_send_message(wait, MESSAGE_TEXT, pacer)

# def send_to_number(wait: WebDriverWait, pacer: PaceController, target: str) -> Tuple[bool, str]:
#     backoff = 3.0
#     for attempt in range(1, 3+1):
#         try:
#             print(f"{ts()}  · Opening DM via deep-link for {target} (attempt {attempt}/3)…")
#             open_dm_via_deeplink(wait, pacer, target)
#             if not wait_for_right_pane(wait, pacer):
#                 note = "not on WhatsApp / DM failed"; print(f"{ts()}  · {note}."); return False, note
#             print(f"{ts()}  · DM ready with {target}. Typing & sending…")
#             if type_and_send_pitch_to_dm(wait, pacer):
#                 status = "DRY_RUN" if DRY_RUN else "SENT"
#                 print(f"{ts()}  · {status} to {target} ✅"); return True, ""
#             else:
#                 raise RuntimeError("type_and_send_message failed")
#         except Exception as e:
#             note = f"send error: {e}"
#             print(f"{ts()}  · {note}")
#             if attempt < 3:
#                 sleep_for = backoff + random.uniform(0.5, 1.5)
#                 print(f"{ts()}  · Retrying in ~{int(sleep_for)}s…"); time.sleep(sleep_for); backoff *= 2
#             else:
#                 return False, note

# # ───────── Main flow ─────────
# def main():
#     if not OPENPYXL_OK:
#         raise RuntimeError("openpyxl is required. pip install openpyxl")

#     pacer = PaceController()
#     driver = make_driver()
#     wait = WebDriverWait(driver, GLOBAL_WAIT_S)
#     sent_numbers, meta = load_existing_checkpoint(OUTPUT_XLSX)

#     try:
#         # Read Excel column B (unique canonicalized list, preserving first occurrence order)
#         excel_items_all = read_numbers_from_excel_column(
#             EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, EXCEL_MAX_ROWS
#         )
#         print(f"{ts()}  · Excel column B yielded {len(excel_items_all)} unique rows (≤{EXCEL_MAX_ROWS}).")

#         # Compute start index using RESUME_FROM_MSISDN (preferred)
#         start_index = 0
#         if RESUME_FROM_MSISDN.strip():
#             resume_can = canonicalize_indian_number(RESUME_FROM_MSISDN)
#             if not resume_can:
#                 print(f"{ts()}  · WARNING: Could not canonicalize RESUME_FROM_MSISDN={RESUME_FROM_MSISDN!r}. Starting from top.")
#             else:
#                 idx = next((i for i, it in enumerate(excel_items_all) if it["canon"] == resume_can), -1)
#                 if idx >= 0:
#                     excel_row = excel_items_all[idx]["row_1b"]
#                     start_index = idx + (1 if RESUME_START_AFTER_MATCH else 0)
#                     pos_desc = "after" if RESUME_START_AFTER_MATCH else "at"
#                     print(f"{ts()}  · Resume matched {resume_can} at Excel row {excel_row}, unique-index {idx}. Starting {pos_desc} this item (start_index={start_index}).")
#                 else:
#                     print(f"{ts()}  · WARNING: Resume number {resume_can} not found in Excel selection. Starting from top.")
#         else:
#             # Legacy index-based resume
#             if RESUME_ENABLE:
#                 start_index = max(0, int(RESUME_TARGET_INDEX_1BASED) - 1)
#                 if start_index >= len(excel_items_all):
#                     print(f"{ts()}  · WARNING: RESUME_TARGET_INDEX_1BASED out of range. Starting from top.")
#                     start_index = 0

#         # Slice from start_index, then filter out already-sent
#         excel_slice = excel_items_all[start_index:]
#         excel_items = [it for it in excel_slice if it["canon"] not in sent_numbers]

#         if not excel_items:
#             print(f"{ts()}  · Nothing to do: no unsent numbers from the chosen start point."); return

#         wait_for_login(wait, pacer); meta["last_chat"] = CHAT_TITLE
#         if not open_chat_by_title(wait, pacer, CHAT_TITLE):
#             print(f"{ts()}  · ERROR: Could not find chat titled {CHAT_TITLE!r}."); return

#         total_planned = len(excel_items) if not TEST else min(1, len(excel_items))
#         print(f"{ts()}  · Will process {total_planned} numbers in blocks of {BATCH_SIZE} starting at unique-index {start_index}.")

#         processed_total = 0
#         for block in chunked_items(excel_items, BATCH_SIZE):
#             if TEST and processed_total >= 1:
#                 print(f"{ts()}  · TEST mode complete."); break

#             # 1) Post this block RAW (as-in-sheet) to 'numbers'
#             raw_lines = [it["raw"] for it in block]
#             block_text = "\n".join(raw_lines)
#             print(f"{ts()}  · Posting a block of {len(block)} numbers to '{CHAT_TITLE}'…")
#             if not open_chat_by_title(wait, pacer, CHAT_TITLE):
#                 print(f"{ts()}  · ERROR: cannot reopen '{CHAT_TITLE}'."); break
#             ok_post = type_and_send_message(wait, block_text, pacer)
#             if not ok_post:
#                 print(f"{ts()}  · ERROR: failed to post block to '{CHAT_TITLE}'."); continue
#             time.sleep(1.2)  # allow auto-linkify

#             # 2) Parse latest bubble → canonical list
#             bubble_numbers = collect_numbers_from_latest_message(wait)
#             if not bubble_numbers:
#                 print(f"{ts()}  · WARNING: latest bubble yielded 0 numbers. Continuing…"); continue

#             # 3) DM each number (skip already SENT just in case)
#             for target in bubble_numbers:
#                 if TEST and processed_total >= 1:
#                     print(f"{ts()}  · TEST mode complete."); break
#                 if target in sent_numbers:
#                     continue

#                 pacer._cap_per_hour(); pacer.maybe_breaks()
#                 ok, note = send_to_number(wait, pacer, target)
#                 if ok:
#                     status = "DRY_RUN" if DRY_RUN else "SENT"
#                     append_row(OUTPUT_XLSX, target, status, MESSAGE_TEXT, "", meta)
#                     if not DRY_RUN: sent_numbers.add(target)
#                     processed_total += 1; pacer.note_sent_now()
#                 else:
#                     status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
#                     append_row(OUTPUT_XLSX, target, status, MESSAGE_TEXT, note, meta)

#             # 4) Return to 'numbers' for next block
#             open_chat_by_title(wait, pacer, CHAT_TITLE)

#         print(f"{ts()}  · Done. Processed {processed_total} numbers (source cap {EXCEL_MAX_ROWS}).")
#     except KeyboardInterrupt:
#         print(f"\n{ts()}  · Interrupted by user.")
#     except Exception as e:
#         print(f"{ts()}  · Fatal error: {e}"); traceback.print_exc()
#     finally:
#         try: driver.quit()
#         except Exception: pass

# if __name__ == "__main__":
#     main()





# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# """
# WhatsApp Web – Excel-column (B) → blocks of 35 → post in 'numbers' → DM each

# WHAT'S NEW (2025-09-27):
# - Background/no-popup mode:
#   • If CHROME_DEBUG_ADDRESS is set (e.g., 127.0.0.1:9222), the script attaches
#     to that running Chrome and creates a new *minimized* window for all work.
#   • Keeps your foreground tabs (e.g., GoDaddy Titan) undisturbed.

# WHAT'S NEW (2025-09-22):
# - Added RESUME_FROM_MSISDN: put the last-sent number here (any spacing ok).
#   • If non-empty → we locate it in Excel and start from there (by default AFTER it).
#   • If empty       → start from the very beginning.
# - Also supports the older index-based resume (RESUME_ENABLE + RESUME_TARGET_INDEX_1BASED)
#   as a fallback when RESUME_FROM_MSISDN is empty.

# Notes
# - Reads ONLY column B ('phone_hint') from the first worksheet (or EXCEL_SHEET_NAME).
# - Uses the first EXCEL_MAX_ROWS rows, skipping header & blanks.
# - Pastes the block EXACTLY AS IN SHEET (raw lines) to the 'numbers' chat.
# - Parses the latest bubble, canonicalizes to +91XXXXXXXXXX, then DM-sends MESSAGE_TEXT.
# """

# import os, time, random, re, traceback, json
# from dataclasses import dataclass, field
# from datetime import datetime, timedelta, timezone
# from typing import List, Tuple, Dict, Iterable

# from selenium import webdriver
# from selenium.webdriver.common.by import By
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.chrome.service import Service as ChromeService
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from webdriver_manager.chrome import ChromeDriverManager

# # ───────── USER CONFIG ─────────
# EXCEL_PATH                  = "/home/ghtyghty/Documents/automation/whatsapp/Zero's Arena_ Announcements.xlsx"  # your local .xlsx
# EXCEL_SHEET_NAME            = None     # None → first sheet
# EXCEL_COLUMN_INDEX_1BASED   = 2        # B column = 2
# EXCEL_START_ROW             = 2        # skip header
# EXCEL_MAX_ROWS              = None      # take first 354 entries from column B

# BATCH_SIZE                  = 35       # paste 35 numbers per post
# CHAT_TITLE                  = "numbers"

# TEST                        = False
# DRY_RUN                     = False
# HEADLESS                    = False

# # Background/no-popup mode (attach to existing Chrome if CHROME_DEBUG_ADDRESS is set)
# ATTACH_TO_EXISTING = bool(os.getenv("CHROME_DEBUG_ADDRESS"))  # e.g., export CHROME_DEBUG_ADDRESS=127.0.0.1:9222
# BACKGROUND_NO_POP  = True        # keep automation invisible/minimized when attaching
# OPEN_AS_NEW_WINDOW = True        # True=new minimized window (best); False=background tab in current window

# # New: resume-by-number (leave empty to start from beginning)
# RESUME_FROM_MSISDN          = "+91 74283 90905"   # e.g., "+91 85730 00303" ; "" => start from top
# RESUME_START_AFTER_MATCH    = True                # True: start AFTER the matched number; False: include it again

# # Legacy index-based resume (used only if RESUME_FROM_MSISDN is empty)
# RESUME_ENABLE               = True
# RESUME_TARGET_INDEX_1BASED  = 1

# MESSAGE_TEXT = (
#     "Hi 👋 This is Praveen from Printila.\n"
#     "We help companies with hassle-free corporate merch & office identity supplies 🚀\n"
#      "\n"
#     "What we do:\n"
#     "• Custom T-shirts\n"
#     "• Hoodies \n"
#     "• PVC ID Cards + Lanyards\n"
#     "• Onboarding / Client Gifting Kits\n"
#     "• Branded Notebooks & Brochures\n"
#     "\n"
#     "✅ Competitive pricing • GST invoice\n"
#     "✅ Pan-India & international delivery\n"
#     "\n"
#     "Perfect for HR, Admin & Procurement—uniforms, events, and onboarding.\n"
#      "https://www.printila.in/\n"
# )

# PACE_MODE = "gentle"
# RATE_PLANS = {
#     "gentle":   dict(min_gap_base_s=(18, 28),  max_per_hour=40,  micro_break_every=(8, 14),  micro_break_s=(35, 75),
#                      batch_break_every=(45, 70), batch_break_s=(6*60, 14*60)),
#     "steady":   dict(min_gap_base_s=(12, 20),  max_per_hour=60,  micro_break_every=(10, 18), micro_break_s=(25, 60),
#                      batch_break_every=(60, 90), batch_break_s=(5*60, 10*60)),
#     "cautious": dict(min_gap_base_s=(25, 40),  max_per_hour=30,  micro_break_every=(6, 10),  micro_break_s=(45, 90),
#                      batch_break_every=(30, 55), batch_break_s=(8*60, 16*60)),
# }

# GLOBAL_WAIT_S        = 30
# DM_READY_TIMEOUT_1   = 35
# DM_READY_TIMEOUT_2   = 55
# PEEK_TIMEOUT_S       = 25
# SEND_CLICK_WAIT_S    = 20
# MAX_SCROLLS_CHAT     = 8
# SCROLL_PAUSE         = 1.0

# TYPE_PER_CHAR        = False
# USE_JS_INSERT        = True
# USE_CLIPBOARD_PASTE  = True

# OUTPUT_XLSX          = "whatsapp_sent_log.xlsx"
# OUTPUT_CSV           = "whatsapp_sent_log.csv"
# META_JSON            = "whatsapp_meta.json"

# # ───────── Optional deps ─────────
# try:
#     import pyperclip
#     PYPERCLIP_OK = True
# except Exception:
#     PYPERCLIP_OK = False

# try:
#     import openpyxl
#     OPENPYXL_OK = True
# except Exception:
#     OPENPYXL_OK = False

# # ───────── Utilities ─────────
# def ts(): return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
# def now_utc_iso(): return datetime.now(timezone.utc).isoformat()
# CTRL_CHARS = ["\u202a","\u202c","\u200e","\u200f","\u2066","\u2067","\u2068","\u2069"]

# def normalize_plus_text(s: str) -> str:
#     if not s: return ""
#     for ch in CTRL_CHARS: s = s.replace(ch,"")
#     s = s.replace("\u00A0"," ")
#     s = re.sub(r"\s+","",s)
#     return s.strip()

# def to_normal_form(s: str) -> str:
#     s = normalize_plus_text((s or "").strip())
#     s = re.sub(r"[^\d+]", "", s)
#     return s

# def is_valid_indian_msisdn(s: str) -> bool:
#     return bool(re.fullmatch(r"\+91[6-9]\d{9}", s))

# def strip_plus(s: str) -> str: return s[1:] if s.startswith("+") else s
# def strip_non_bmp(s: str) -> str: return "".join(ch if ord(ch) <= 0xFFFF else " " for ch in s)

# def canonicalize_indian_number(raw: str) -> str | None:
#     n = to_normal_form(raw or "")
#     if n.startswith("0091") and len(n) == 14 and re.fullmatch(r"0091[6-9]\d{9}", n): return "+91" + n[4:]
#     if n.startswith("+91") and len(n) == 13 and re.fullmatch(r"\+91[6-9]\d{9}", n): return n
#     if n.startswith("91")  and len(n) == 12 and re.fullmatch(r"91[6-9]\d{9}", n):  return "+91" + n[2:]
#     if n.startswith("0") and len(n) == 11: n = n[1:]
#     if len(n) == 10 and re.fullmatch(r"[6-9]\d{9}", n): return "+91" + n
#     return None

# def find_indian_numbers_in_text(text: str) -> List[str]:
#     if not text: return []
#     text = text.replace("\u00A0", " ")
#     pat = re.compile(r"(?<!\d)(?:\+?91|0091|0)?[6-9]\d{9}(?!\d)")
#     out, seen = [], set()
#     for m in pat.finditer(text):
#         can = canonicalize_indian_number(m.group())
#         if can and can not in seen:
#             seen.add(can); out.append(can)
#     return out

# def default_meta():
#     return {"chat_title": CHAT_TITLE, "last_saved": now_utc_iso(),
#             "last_chat": None, "last_number": None,
#             "totals": {"sent":0,"skipped":0,"errors":0}}

# def load_existing_checkpoint(filename_xlsx: str) -> Tuple[set, dict]:
#     sent, meta = set(), default_meta()
#     if os.path.exists(META_JSON):
#         try:
#             with open(META_JSON, "r", encoding="utf-8") as f: meta.update(json.load(f))
#         except Exception: pass
#     if OPENPYXL_OK and os.path.exists(filename_xlsx):
#         try:
#             from openpyxl import load_workbook
#             wb = load_workbook(filename_xlsx)
#             if "SENT" in wb.sheetnames:
#                 ws = wb["SENT"]
#                 for r in ws.iter_rows(min_row=2, values_only=True):
#                     num = (r[0] or "").strip(); status = (r[1] or "").strip()
#                     if num and status.upper() == "SENT": sent.add(num)
#             wb.close()
#         except Exception: pass
#     elif os.path.exists(OUTPUT_CSV):
#         import csv
#         try:
#             with open(OUTPUT_CSV, "r", encoding="utf-8", newline="") as f:
#                 for r in csv.DictReader(f):
#                     num = (r.get("Number") or "").strip()
#                     if num and (r.get("Status") or "").upper() == "SENT": sent.add(num)
#         except Exception: pass
#     return sent, meta

# def _save_meta(meta: dict):
#     try:
#         with open(META_JSON, "w", encoding="utf-8") as f:
#             json.dump(meta, f, ensure_ascii=False, indent=2)
#     except Exception: pass

# def append_row(filename_xlsx: str, number: str, status: str, preview: str, note: str, meta: dict):
#     meta["last_saved"] = now_utc_iso(); meta["last_number"] = number; _save_meta(meta)
#     if OPENPYXL_OK:
#         from openpyxl import Workbook, load_workbook
#         if os.path.exists(filename_xlsx): wb = load_workbook(filename_xlsx)
#         else:
#             wb = Workbook(); wb.remove(wb.active)
#             ws = wb.create_sheet("SENT"); ws.append(["Number","Status","LastAttemptISO","MessagePreview","Note"])
#         ws = wb["SENT"] if "SENT" in wb.sheetnames else wb.create_sheet("SENT")
#         ws.append([number, status, meta["last_saved"], (preview or "")[:200], note])
#         tmp = filename_xlsx + ".tmp"; wb.save(tmp); wb.close(); os.replace(tmp, filename_xlsx)
#     else:
#         import csv
#         header = ["Number","Status","LastAttemptISO","MessagePreview","Note"]
#         need_header = not os.path.exists(OUTPUT_CSV)
#         with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as f:
#             wr = csv.writer(f)
#             if need_header: wr.writerow(header)
#             wr.writerow([number, status, meta["last_saved"], (preview or "")[:200], note])

# # ───────── Pace ─────────
# @dataclass
# class EMA:
#     value: float
#     alpha: float = 0.25
#     def update(self, sample: float):
#         self.value = self.alpha * sample + (1 - self.alpha) * self.value

# @dataclass
# class PaceController:
#     plan: Dict = field(default_factory=lambda: RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"]))
#     ema_nav: EMA = field(default_factory=lambda: EMA(2.0))
#     ema_dm_ready: EMA = field(default_factory=lambda: EMA(3.0))
#     ema_type: EMA = field(default_factory=lambda: EMA(1.0))
#     ema_send: EMA = field(default_factory=lambda: EMA(0.8))
#     sent_timestamps: List[datetime] = field(default_factory=list)
#     msg_since_break: int = 0
#     next_micro_after: int = field(default_factory=lambda: random.randint(*RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"])["micro_break_every"]))
#     next_batch_after: int = field(default_factory=lambda: random.randint(*RATE_PLANS.get(PACE_MODE, RATE_PLANS["gentle"])["batch_break_every"]))
#     def _cap_per_hour(self):
#         cap = int(self.plan["max_per_hour"])
#         cutoff = datetime.now() - timedelta(hours=1)
#         self.sent_timestamps = [t for t in self.sent_timestamps if t > cutoff]
#         if len(self.sent_timestamps) >= cap:
#             oldest = min(self.sent_timestamps)
#             wait_s = max(5, (oldest + timedelta(hours=1) - datetime.now()).total_seconds())
#             print(f"{ts()}  · Throughput cap hit ({cap}/hr). Cooling ~{int(wait_s)}s…")
#             time.sleep(wait_s)
#     def _base_gap(self) -> float:
#         lo, hi = self.plan["min_gap_base_s"]; return random.uniform(lo, hi)
#     def _sleep(self, seconds_mean: float, sigma: float = 0.35):
#         factor = random.lognormvariate(0, sigma); time.sleep(max(0.05, seconds_mean * factor))
#     def after_nav(self): self._sleep(max(self._base_gap(), self.ema_nav.value * 0.8 + 0.4))
#     def after_dm_ready(self): self._sleep(max(self._base_gap(), self.ema_dm_ready.value * 0.9 + 0.6))
#     def after_type(self): self._sleep(max(self._base_gap()*0.5, self.ema_type.value * 0.8 + 0.3))
#     def after_send(self): self._sleep(max(self._base_gap(), (self.ema_send.value + self.ema_type.value) * 0.7 + 0.8))
#     def maybe_breaks(self):
#         self.msg_since_break += 1
#         if self.msg_since_break >= self.next_micro_after:
#             lo, hi = self.plan["micro_break_s"]; dur = random.uniform(lo, hi)
#             print(f"{ts()}  · Micro break ~{int(dur)}s…"); time.sleep(dur)
#             self.msg_since_break = 0; self.next_micro_after = random.randint(*self.plan["micro_break_every"])
#         total = len(self.sent_timestamps)
#         if total and (total % self.next_batch_after == 0):
#             lo, hi = self.plan["batch_break_s"]; dur = random.uniform(lo, hi)
#             print(f"{ts()}  · Batch break ~{int(dur)}s…"); time.sleep(dur)
#             self.next_batch_after += random.randint(*self.plan["batch_break_every"])
#     def note_sent_now(self):
#         self.sent_timestamps.append(datetime.now()); self._cap_per_hour()

# # ───────── Selenium plumbing ─────────
# def make_driver() -> webdriver.Chrome:
#     opts = Options()
#     if ATTACH_TO_EXISTING:
#         # attach to your already-running chrome --remote-debugging-port=9222
#         opts.add_experimental_option("debuggerAddress", os.getenv("CHROME_DEBUG_ADDRESS"))
#     elif HEADLESS:
#         opts.add_argument("--headless=new")

#     opts.add_argument("--no-sandbox")
#     opts.add_argument("--disable-dev-shm-usage")

#     service = ChromeService(ChromeDriverManager().install())
#     d = webdriver.Chrome(service=service, options=opts)

#     # don't resize an attached/minimized window; it can un-minimize/pop
#     if not ATTACH_TO_EXISTING and not HEADLESS:
#         d.set_window_size(1366, 900)
#     return d

# def open_silent_target(driver: webdriver.Chrome) -> str:
#     """
#     Create a new background target (tab/window) and minimize it so automation never steals focus.
#     Returns the Selenium window handle of the created target.
#     """
#     pre = set(driver.window_handles)
#     params = {"url": "about:blank", "background": True}
#     if OPEN_AS_NEW_WINDOW:
#         params["newWindow"] = True

#     res = driver.execute_cdp_cmd("Target.createTarget", params)
#     tid = res["targetId"]

#     if BACKGROUND_NO_POP:
#         try:
#             win = driver.execute_cdp_cmd("Browser.getWindowForTarget", {"targetId": tid})
#             driver.execute_cdp_cmd("Browser.setWindowBounds", {
#                 "windowId": win["windowId"],
#                 "bounds": {"windowState": "minimized"}
#             })
#         except Exception as e:
#             print(f"{ts()}  · WARN: couldn't minimize early: {e}")

#     handle = None
#     for _ in range(50):
#         new = set(driver.window_handles) - pre
#         if new:
#             handle = new.pop()
#             break
#         time.sleep(0.1)
#     if not handle:
#         raise RuntimeError("Cannot obtain handle for background target")

#     driver.switch_to.window(handle)
#     return handle

# def accept_overlays(driver: webdriver.Chrome):
#     for xp in ["//button[contains(.,'Accept')]", "//button[contains(.,'Allow all')]", "//button[contains(.,'Got it')]", "//button[contains(.,'OK')]"]:
#         try:
#             WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xp))).click()
#             time.sleep(random.uniform(0.2, 0.5))
#         except Exception: pass

# def wait_for_login(wait: WebDriverWait, pacer: PaceController):
#     print(f"{ts()}  · Opening WhatsApp Web… Scan the QR if prompted.")
#     d = wait._driver; t0 = time.perf_counter()
#     d.get("https://web.whatsapp.com/")
#     WebDriverWait(d, GLOBAL_WAIT_S).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
#     accept_overlays(d)
#     while True:
#         try:
#             lst = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
#             if lst.is_displayed():
#                 print(f"{ts()}  · Logged in, chat list visible.")
#                 pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return
#         except Exception: pass
#         time.sleep(0.8)

# def open_chat_by_title(wait: WebDriverWait, pacer: PaceController, title: str) -> bool:
#     d = wait._driver; t0 = time.perf_counter()
#     try:
#         el = WebDriverWait(d, 15).until(EC.element_to_be_clickable((By.XPATH, f"//span[@title={repr(title)}]")))
#         d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
#         time.sleep(random.uniform(0.3, 0.7)); el.click()
#         pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return True
#     except Exception:
#         try:
#             chatlist = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
#         except Exception:
#             return False
#         seen = -1
#         for _ in range(MAX_SCROLLS_CHAT):
#             try:
#                 matches = chatlist.find_elements(By.XPATH, f".//span[@title={repr(title)}]")
#                 if matches:
#                     m = matches[0]; d.execute_script("arguments[0].scrollIntoView({block:'center'});", m)
#                     time.sleep(random.uniform(0.3, 0.7)); m.click()
#                     pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return True
#             except Exception: pass
#             d.execute_script("arguments[0].scrollBy(0, 640);", chatlist)
#             time.sleep(SCROLL_PAUSE + random.uniform(0.1, 0.3))
#             try:
#                 rows = chatlist.find_elements(By.XPATH, ".//*[@role='row']")
#                 if len(rows) == seen: break
#                 seen = len(rows)
#             except Exception: pass
#     return False

# def scroll_message_pane_to_bottom(wait: WebDriverWait):
#     d = wait._driver
#     for xp in ["//main", "//*[@data-testid='conversation-panel-body']", "//*[@data-testid='conversation-panel-messages']"]:
#         try:
#             pane = d.find_element(By.XPATH, xp)
#             d.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", pane)
#             time.sleep(random.uniform(0.3, 0.7)); return
#         except Exception: pass
#     d.find_element(By.TAG_NAME, "body").send_keys(Keys.END); time.sleep(random.uniform(0.3, 0.7))

# # ───────── Excel ingestion (column B only) ─────────
# def read_numbers_from_excel_column(path: str,
#                                    sheet_name: str | None,
#                                    col_index_1b: int,
#                                    start_row: int,
#                                    max_rows: int | None) -> List[Dict[str, str]]:
#     if not OPENPYXL_OK:
#         raise RuntimeError("openpyxl is required to read Excel files. pip install openpyxl")
#     if not os.path.exists(path):
#         raise FileNotFoundError(f"Excel not found: {path}")
#     from openpyxl import load_workbook
#     wb = load_workbook(path, data_only=True, read_only=True)
#     ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

#     out, seen = [], set()
#     count = 0
#     it = ws.iter_rows(min_row=start_row, max_row=ws.max_row,
#                       min_col=col_index_1b, max_col=col_index_1b, values_only=True)
#     rowno = start_row - 1
#     for val_tuple in it:
#         rowno += 1
#         (val,) = val_tuple
#         if val is None:
#             continue
#         raw = str(val).strip()
#         cans = find_indian_numbers_in_text(raw) or ([canonicalize_indian_number(raw)] if canonicalize_indian_number(raw) else [])
#         if not cans:
#             continue
#         can = cans[0]
#         if can in seen:
#             continue
#         seen.add(can)
#         out.append({"raw": raw, "canon": can, "row_1b": rowno})
#         count += 1
#         if max_rows and count >= max_rows:
#             break
#     wb.close()
#     return out

# def chunked_items(items: List[Dict[str,str]], n: int) -> Iterable[List[Dict[str,str]]]:
#     buf = []
#     for x in items:
#         buf.append(x)
#         if len(buf) == n:
#             yield buf; buf = []
#     if buf: yield buf

# # ───────── Compose/send text helpers ─────────
# def get_editor(wait: WebDriverWait):
#     d = wait._driver
#     WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located((By.ID, "main")))
#     WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#main footer._ak1i")))
#     try:
#         box = WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR,
#              "#main footer._ak1i .lexical-rich-text-input "
#              "div[contenteditable='true'][data-lexical-editor='true'][aria-label^='Type to']")
#         ))
#     except Exception:
#         box = WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR,
#              "#main footer._ak1i .lexical-rich-text-input "
#              "div[contenteditable='true'][data-lexical-editor='true'][aria-placeholder='Type a message']")
#         ))
#     WebDriverWait(d, PEEK_TIMEOUT_S).until(EC.visibility_of(box))
#     try: d.execute_script("arguments[0].scrollIntoView({block:'end'});", box)
#     except Exception: pass
#     try: box.click()
#     except Exception: d.execute_script("arguments[0].focus();", box)
#     box.send_keys(" "); time.sleep(0.12); box.send_keys(Keys.BACKSPACE)
#     return box

# def js_insert_text(d: webdriver.Chrome, el, text: str):
#     script = """
# const el = arguments[0];
# const txt = arguments[1];
# el.focus();
# try { document.execCommand('insertText', false, txt); }
# catch(e) { el.textContent = (el.textContent || '') + txt; }
# """
#     d.execute_script(script, el, text)

# def paste_via_clipboard(el, text: str):
#     if not PYPERCLIP_OK: return False
#     try:
#         pyperclip.copy(text); el.click(); time.sleep(0.1); el.send_keys(Keys.CONTROL, 'v')
#         return True
#     except Exception:
#         return False

# def type_text_like_human(el, text: str):
#     safe = strip_non_bmp(text)
#     for ch in safe:
#         if ch == "\n": el.send_keys(Keys.SHIFT, Keys.ENTER)
#         else: el.send_keys(ch)
#         time.sleep(random.uniform(0.03, 0.10))

# def insert_text_with_linebreaks(d: webdriver.Chrome, el, text: str, pacer: PaceController):
#     text = text.replace("\r\n", "\n").replace("\r", "\n")
#     parts = text.split("\n")
#     t0 = time.perf_counter()
#     for i, seg in enumerate(parts):
#         if seg:
#             if USE_JS_INSERT:
#                 try: js_insert_text(d, el, seg)
#                 except Exception:
#                     if paste_via_clipboard(el, seg): pass
#                     else: type_text_like_human(el, seg)
#             elif paste_via_clipboard(el, seg): pass
#             else: type_text_like_human(el, seg)
#         if i < len(parts) - 1:
#             el.send_keys(Keys.SHIFT, Keys.ENTER); time.sleep(0.05)
#     pacer.ema_type.update(max(0.4, time.perf_counter() - t0))

# def type_and_send_message(wait: WebDriverWait, text: str, pacer: PaceController) -> bool:
#     d = wait._driver
#     try:
#         box = get_editor(wait)
#         insert_text_with_linebreaks(d, box, text, pacer)
#         pacer.after_type()
#         try:
#             send_btn = WebDriverWait(d, SEND_CLICK_WAIT_S).until(EC.element_to_be_clickable(
#                 (By.XPATH, "//div[@id='main']//footer//*[@role='button' and @aria-label='Send']")
#             ))
#         except Exception:
#             send_btn = None
#         t0 = time.perf_counter()
#         if DRY_RUN:
#             print(f"{ts()}  · DRY_RUN: message prepared (not sending).")
#         else:
#             if send_btn:
#                 try: d.execute_script("arguments[0].click();", send_btn)
#                 except Exception: send_btn.click()
#             else:
#                 box.send_keys(Keys.ENTER)
#         pacer.ema_send.update(time.perf_counter() - t0)
#         pacer.after_send()
#         return True
#     except Exception as e:
#         print(f"{ts()}  · DEBUG send exception → {e}")
#         return False

# # ───────── Collect from latest bubble ─────────
# def collect_numbers_from_latest_message(wait: WebDriverWait) -> List[str]:
#     d = wait._driver
#     print(f"{ts()}  · Targeting latest pasted block in '{CHAT_TITLE}'…")
#     scroll_message_pane_to_bottom(wait)
#     nums, seen = [], set()
#     xpath_last_out_block = ("(//div[@id='main']//div[contains(@class,'message-out')]//div[contains(@class,'copyable-text')])[last()]")
#     bubble = None
#     try: bubble = d.find_element(By.XPATH, xpath_last_out_block)
#     except Exception: bubble = None
#     def maybe_add(raw: str):
#         can = canonicalize_indian_number(raw)
#         if can and can not in seen:
#             seen.add(can); nums.append(can)
#     if bubble is not None:
#         anchors = bubble.find_elements(By.TAG_NAME, "a")
#         for a in anchors:
#             raw = (a.text or a.get_attribute("title") or "").strip()
#             if raw: maybe_add(raw)
#         free_text = bubble.text or ""
#         for can in find_indian_numbers_in_text(free_text):
#             if can not in seen: seen.add(can); nums.append(can)
#     if not nums:
#         print(f"{ts()}  · Fallback: scanning visible anchors.")
#         anchors = d.find_elements(By.XPATH, "//main//a")
#         for a in anchors:
#             raw = (a.text or a.get_attribute("title") or "").strip()
#             if raw: maybe_add(raw)
#     print(f"{ts()}  · Latest block yields {len(nums)} numbers.")
#     return nums

# # ───────── DM open/send ─────────
# def open_dm_via_deeplink(wait: WebDriverWait, pacer: PaceController, msisdn_plus: str) -> None:
#     d = wait._driver; phone = strip_plus(msisdn_plus); t0 = time.perf_counter()
#     d.get(f"https://web.whatsapp.com/send?phone={phone}")
#     pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav()

# def wait_for_right_pane(wait: WebDriverWait, pacer: PaceController) -> bool:
#     d = wait._driver; t0 = time.perf_counter()
#     try:
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.ID, "main")))
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.CSS_SELECTOR, "#main .xx9tyur")))
#     except Exception:
#         try:
#             WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located((By.ID, "main")))
#         except Exception:
#             try:
#                 toast = d.find_elements(By.XPATH,
#                     "//*[contains(., \"isn't on WhatsApp\") or contains(., 'not on WhatsApp') or contains(., 'invalid')]")
#                 if toast: print(f"{ts()}  · Skipping: number appears not on WhatsApp.")
#             except Exception: pass
#             return False
#     try:
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")
#         ))
#     except Exception:
#         try:
#             WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located(
#                 (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")
#             ))
#         except Exception:
#             return False
#     pacer.ema_dm_ready.update(time.perf_counter() - t0); pacer.after_dm_ready(); return True

# def type_and_send_pitch_to_dm(wait: WebDriverWait, pacer: PaceController) -> bool:
#     return type_and_send_message(wait, MESSAGE_TEXT, pacer)

# def send_to_number(wait: WebDriverWait, pacer: PaceController, target: str) -> Tuple[bool, str]:
#     backoff = 3.0
#     for attempt in range(1, 3+1):
#         try:
#             print(f"{ts()}  · Opening DM via deep-link for {target} (attempt {attempt}/3)…")
#             open_dm_via_deeplink(wait, pacer, target)
#             if not wait_for_right_pane(wait, pacer):
#                 note = "not on WhatsApp / DM failed"; print(f"{ts()}  · {note}."); return False, note
#             print(f"{ts()}  · DM ready with {target}. Typing & sending…")
#             if type_and_send_pitch_to_dm(wait, pacer):
#                 status = "DRY_RUN" if DRY_RUN else "SENT"
#                 print(f"{ts()}  · {status} to {target} ✅"); return True, ""
#             else:
#                 raise RuntimeError("type_and_send_message failed")
#         except Exception as e:
#             note = f"send error: {e}"
#             print(f"{ts()}  · {note}")
#             if attempt < 3:
#                 sleep_for = backoff + random.uniform(0.5, 1.5)
#                 print(f"{ts()}  · Retrying in ~{int(sleep_for)}s…"); time.sleep(sleep_for); backoff *= 2
#             else:
#                 return False, note

# # ───────── Main flow ─────────
# def main():
#     if not OPENPYXL_OK:
#         raise RuntimeError("openpyxl is required. pip install openpyxl")

#     pacer = PaceController()
#     driver = make_driver()
#     created_bg_handle = None
#     wait = WebDriverWait(driver, GLOBAL_WAIT_S)

#     # When attaching to existing Chrome, create a minimized window for all work
#     if ATTACH_TO_EXISTING and BACKGROUND_NO_POP:
#         try:
#             created_bg_handle = open_silent_target(driver)
#         except Exception as e:
#             print(f"{ts()}  · WARN: background target creation failed: {e}")

#     sent_numbers, meta = load_existing_checkpoint(OUTPUT_XLSX)

#     try:
#         # Read Excel column B (unique canonicalized list, preserving first occurrence order)
#         excel_items_all = read_numbers_from_excel_column(
#             EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, EXCEL_MAX_ROWS
#         )
#         print(f"{ts()}  · Excel column B yielded {len(excel_items_all)} unique rows (≤{EXCEL_MAX_ROWS}).")

#         # Compute start index using RESUME_FROM_MSISDN (preferred)
#         start_index = 0
#         if RESUME_FROM_MSISDN.strip():
#             resume_can = canonicalize_indian_number(RESUME_FROM_MSISDN)
#             if not resume_can:
#                 print(f"{ts()}  · WARNING: Could not canonicalize RESUME_FROM_MSISDN={RESUME_FROM_MSISDN!r}. Starting from top.")
#             else:
#                 idx = next((i for i, it in enumerate(excel_items_all) if it["canon"] == resume_can), -1)
#                 if idx >= 0:
#                     excel_row = excel_items_all[idx]["row_1b"]
#                     start_index = idx + (1 if RESUME_START_AFTER_MATCH else 0)
#                     pos_desc = "after" if RESUME_START_AFTER_MATCH else "at"
#                     print(f"{ts()}  · Resume matched {resume_can} at Excel row {excel_row}, unique-index {idx}. Starting {pos_desc} this item (start_index={start_index}).")
#                 else:
#                     print(f"{ts()}  · WARNING: Resume number {resume_can} not found in Excel selection. Starting from top.")
#         else:
#             # Legacy index-based resume
#             if RESUME_ENABLE:
#                 start_index = max(0, int(RESUME_TARGET_INDEX_1BASED) - 1)
#                 if start_index >= len(excel_items_all):
#                     print(f"{ts()}  · WARNING: RESUME_TARGET_INDEX_1BASED out of range. Starting from top.")
#                     start_index = 0

#         # Slice from start_index, then filter out already-sent
#         excel_slice = excel_items_all[start_index:]
#         excel_items = [it for it in excel_slice if it["canon"] not in sent_numbers]

#         if not excel_items:
#             print(f"{ts()}  · Nothing to do: no unsent numbers from the chosen start point."); return

#         wait_for_login(wait, pacer); meta["last_chat"] = CHAT_TITLE
#         if not open_chat_by_title(wait, pacer, CHAT_TITLE):
#             print(f"{ts()}  · ERROR: Could not find chat titled {CHAT_TITLE!r}."); return

#         total_planned = len(excel_items) if not TEST else min(1, len(excel_items))
#         print(f"{ts()}  · Will process {total_planned} numbers in blocks of {BATCH_SIZE} starting at unique-index {start_index}.")

#         processed_total = 0
#         for block in chunked_items(excel_items, BATCH_SIZE):
#             if TEST and processed_total >= 1:
#                 print(f"{ts()}  · TEST mode complete."); break

#             # 1) Post this block RAW (as-in-sheet) to 'numbers'
#             raw_lines = [it["raw"] for it in block]
#             block_text = "\n".join(raw_lines)
#             print(f"{ts()}  · Posting a block of {len(block)} numbers to '{CHAT_TITLE}'…")
#             if not open_chat_by_title(wait, pacer, CHAT_TITLE):
#                 print(f"{ts()}  · ERROR: cannot reopen '{CHAT_TITLE}'."); break
#             ok_post = type_and_send_message(wait, block_text, pacer)
#             if not ok_post:
#                 print(f"{ts()}  · ERROR: failed to post block to '{CHAT_TITLE}'."); continue
#             time.sleep(1.2)  # allow auto-linkify

#             # 2) Parse latest bubble → canonical list
#             bubble_numbers = collect_numbers_from_latest_message(wait)
#             if not bubble_numbers:
#                 print(f"{ts()}  · WARNING: latest bubble yielded 0 numbers. Continuing…"); continue

#             # 3) DM each number (skip already SENT just in case)
#             for target in bubble_numbers:
#                 if TEST and processed_total >= 1:
#                     print(f"{ts()}  · TEST mode complete."); break
#                 if target in sent_numbers:
#                     continue

#                 pacer._cap_per_hour(); pacer.maybe_breaks()
#                 ok, note = send_to_number(wait, pacer, target)
#                 if ok:
#                     status = "DRY_RUN" if DRY_RUN else "SENT"
#                     append_row(OUTPUT_XLSX, target, status, MESSAGE_TEXT, "", meta)
#                     if not DRY_RUN: sent_numbers.add(target)
#                     processed_total += 1; pacer.note_sent_now()
#                 else:
#                     status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
#                     append_row(OUTPUT_XLSX, target, status, MESSAGE_TEXT, note, meta)

#             # 4) Return to 'numbers' for next block
#             open_chat_by_title(wait, pacer, CHAT_TITLE)

#         print(f"{ts()}  · Done. Processed {processed_total} numbers (source cap {EXCEL_MAX_ROWS}).")
#     except KeyboardInterrupt:
#         print(f"\n{ts()}  · Interrupted by user.")
#     except Exception as e:
#         print(f"{ts()}  · Fatal error: {e}"); traceback.print_exc()
#     finally:
#         # If we created a minimized background window, close just that window (keep the rest of Chrome intact)
#         if ATTACH_TO_EXISTING and created_bg_handle:
#             try:
#                 driver.switch_to.window(created_bg_handle)
#                 driver.close()
#             except Exception:
#                 pass
#         try: driver.quit()
#         except Exception: pass

# if __name__ == "__main__":
#     main()





#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WhatsApp Web – Excel-column (B) → blocks of 35 → post in 'numbers' → DM each

WHAT'S NEW (2025-09-27):
- Background/no-popup mode:
  • If CHROME_DEBUG_ADDRESS is set (e.g., 127.0.0.1:9222), the script attaches
    to that running Chrome and creates a new *minimized* window for all work.
  • Keeps your foreground tabs (e.g., GoDaddy Titan) undisturbed.

WHAT'S NEW (2025-09-27.B):
- Speed-up ONLY after a DM window opens:
  • Skips the usual "after DM ready" delay.
  • Types & sends the pitch with near-zero extra sleeps in that phase only.

WHAT'S NEW (2025-09-22):
- Added RESUME_FROM_MSISDN (see below).
"""

import os, time, random, re, traceback, json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import List, Tuple, Dict, Iterable

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# ───────── USER CONFIG ─────────
EXCEL_PATH                  = "/home/ghtyghty/Documents/automation/whatsapp/Zero's Arena_ Announcements.xlsx"
EXCEL_SHEET_NAME            = None
EXCEL_COLUMN_INDEX_1BASED   = 2
EXCEL_START_ROW             = 2
EXCEL_MAX_ROWS              = None

BATCH_SIZE                  = 35
CHAT_TITLE                  = "numbers"

TEST                        = False
DRY_RUN                     = False
HEADLESS                    = False

# Background/no-popup mode (attach to existing Chrome if CHROME_DEBUG_ADDRESS is set)
ATTACH_TO_EXISTING = bool(os.getenv("CHROME_DEBUG_ADDRESS"))  # e.g., export CHROME_DEBUG_ADDRESS=127.0.0.1:9222
BACKGROUND_NO_POP  = True
OPEN_AS_NEW_WINDOW = True

# Resume options
RESUME_FROM_MSISDN          = "+91 79748 84224"   # e.g., "+91 85730 00303"
RESUME_START_AFTER_MATCH    = True
RESUME_ENABLE               = True
RESUME_TARGET_INDEX_1BASED  = 1

MESSAGE_TEXT = (
    "Hi 👋 This is Praveen from Printila.\n"
    "We help companies with hassle-free corporate merch & office identity supplies 🚀\n"
    "\n"
    "What we do:\n"
    "• Custom T-shirts\n"
    "• Hoodies \n"
    "• PVC ID Cards + Lanyards\n"
    "• Onboarding / Client Gifting Kits\n"
    "• Branded Notebooks & Brochures\n"
    "\n"
    "✅ Competitive pricing • GST invoice\n"
    "✅ Pan-India & international delivery\n"
    "\n"
    "Perfect for HR, Admin & Procurement—uniforms, events, and onboarding.\n"
    "https://www.printila.in/\n"
)

PACE_MODE = "gentle"
RATE_PLANS = {
    "gentle":   dict(min_gap_base_s=(18, 28),  max_per_hour=40,  micro_break_every=(8, 14),  micro_break_s=(35, 75),
                     batch_break_every=(45, 70), batch_break_s=(6*60, 14*60)),
    "steady":   dict(min_gap_base_s=(12, 20),  max_per_hour=60,  micro_break_every=(10, 18), micro_break_s=(25, 60),
                     batch_break_every=(60, 90), batch_break_s=(5*60, 10*60)),
    "cautious": dict(min_gap_base_s=(25, 40),  max_per_hour=30,  micro_break_every=(6, 10),  micro_break_s=(45, 90),
                     batch_break_every=(30, 55), batch_break_s=(8*60, 16*60)),
}

GLOBAL_WAIT_S        = 30
DM_READY_TIMEOUT_1   = 35
DM_READY_TIMEOUT_2   = 55
PEEK_TIMEOUT_S       = 25
SEND_CLICK_WAIT_S    = 20
MAX_SCROLLS_CHAT     = 8
SCROLL_PAUSE         = 1.0

TYPE_PER_CHAR        = False
USE_JS_INSERT        = True
USE_CLIPBOARD_PASTE  = True

OUTPUT_XLSX          = "whatsapp_sent_log.xlsx"
OUTPUT_CSV           = "whatsapp_sent_log.csv"
META_JSON            = "whatsapp_meta.json"

# ───────── Optional deps ─────────
try:
    import pyperclip
    PYPERCLIP_OK = True
except Exception:
    PYPERCLIP_OK = False

try:
    import openpyxl
    OPENPYXL_OK = True
except Exception:
    OPENPYXL_OK = False

# ───────── Utilities ─────────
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
    n = to_normal_form(raw or "")
    if n.startswith("0091") and len(n) == 14 and re.fullmatch(r"0091[6-9]\d{9}", n): return "+91" + n[4:]
    if n.startswith("+91") and len(n) == 13 and re.fullmatch(r"\+91[6-9]\d{9}", n): return n
    if n.startswith("91")  and len(n) == 12 and re.fullmatch(r"91[6-9]\d{9}", n):  return "+91" + n[2:]
    if n.startswith("0") and len(n) == 11: n = n[1:]
    if len(n) == 10 and re.fullmatch(r"[6-9]\d{9}", n): return "+91" + n
    return None

def find_indian_numbers_in_text(text: str) -> List[str]:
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

# ───────── Pace ─────────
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
        lo, hi = self.plan["min_gap_base_s"]; return random.uniform(lo, hi)
    def _sleep(self, seconds_mean: float, sigma: float = 0.35):
        factor = random.lognormvariate(0, sigma); time.sleep(max(0.05, seconds_mean * factor))
    def after_nav(self): self._sleep(max(self._base_gap(), self.ema_nav.value * 0.8 + 0.4))
    def after_dm_ready(self): self._sleep(max(self._base_gap(), self.ema_dm_ready.value * 0.9 + 0.6))
    def after_type(self): self._sleep(max(self._base_gap()*0.5, self.ema_type.value * 0.8 + 0.3))
    def after_send(self): self._sleep(max(self._base_gap(), (self.ema_send.value + self.ema_type.value) * 0.7 + 0.8))
    def maybe_breaks(self):
        self.msg_since_break += 1
        if self.msg_since_break >= self.next_micro_after:
            lo, hi = self.plan["micro_break_s"]; dur = random.uniform(lo, hi)
            print(f"{ts()}  · Micro break ~{int(dur)}s…"); time.sleep(dur)
            self.msg_since_break = 0; self.next_micro_after = random.randint(*self.plan["micro_break_every"])
        total = len(self.sent_timestamps)
        if total and (total % self.next_batch_after == 0):
            lo, hi = self.plan["batch_break_s"]; dur = random.uniform(lo, hi)
            print(f"{ts()}  · Batch break ~{int(dur)}s…"); time.sleep(dur)
            self.next_batch_after += random.randint(*self.plan["batch_break_every"])
    def note_sent_now(self):
        self.sent_timestamps.append(datetime.now()); self._cap_per_hour()

# ───────── Selenium plumbing ─────────
def make_driver() -> webdriver.Chrome:
    opts = Options()
    if ATTACH_TO_EXISTING:
        opts.add_experimental_option("debuggerAddress", os.getenv("CHROME_DEBUG_ADDRESS"))
    elif HEADLESS:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    service = ChromeService(ChromeDriverManager().install())
    d = webdriver.Chrome(service=service, options=opts)
    if not ATTACH_TO_EXISTING and not HEADLESS:
        d.set_window_size(1366, 900)
    return d

def open_silent_target(driver: webdriver.Chrome) -> str:
    pre = set(driver.window_handles)
    params = {"url": "about:blank", "background": True}
    if OPEN_AS_NEW_WINDOW:
        params["newWindow"] = True
    res = driver.execute_cdp_cmd("Target.createTarget", params)
    tid = res["targetId"]
    if BACKGROUND_NO_POP:
        try:
            win = driver.execute_cdp_cmd("Browser.getWindowForTarget", {"targetId": tid})
            driver.execute_cdp_cmd("Browser.setWindowBounds", {
                "windowId": win["windowId"],
                "bounds": {"windowState": "minimized"}
            })
        except Exception as e:
            print(f"{ts()}  · WARN: couldn't minimize early: {e}")
    handle = None
    for _ in range(50):
        new = set(driver.window_handles) - pre
        if new:
            handle = new.pop(); break
        time.sleep(0.1)
    if not handle:
        raise RuntimeError("Cannot obtain handle for background target")
    driver.switch_to.window(handle)
    return handle

def accept_overlays(driver: webdriver.Chrome):
    for xp in ["//button[contains(.,'Accept')]", "//button[contains(.,'Allow all')]", "//button[contains(.,'Got it')]", "//button[contains(.,'OK')]"]:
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
                pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav(); return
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

# ───────── Excel ingestion (column B only) ─────────
def read_numbers_from_excel_column(path: str,
                                   sheet_name: str | None,
                                   col_index_1b: int,
                                   start_row: int,
                                   max_rows: int | None) -> List[Dict[str, str]]:
    if not OPENPYXL_OK:
        raise RuntimeError("openpyxl is required to read Excel files. pip install openpyxl")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Excel not found: {path}")
    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True, read_only=True)
    ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

    out, seen = [], set()
    count = 0
    it = ws.iter_rows(min_row=start_row, max_row=ws.max_row,
                      min_col=col_index_1b, max_col=col_index_1b, values_only=True)
    rowno = start_row - 1
    for val_tuple in it:
        rowno += 1
        (val,) = val_tuple
        if val is None:
            continue
        raw = str(val).strip()
        cans = find_indian_numbers_in_text(raw) or ([canonicalize_indian_number(raw)] if canonicalize_indian_number(raw) else [])
        if not cans:
            continue
        can = cans[0]
        if can in seen:
            continue
        seen.add(can)
        out.append({"raw": raw, "canon": can, "row_1b": rowno})
        count += 1
        if max_rows and count >= max_rows:
            break
    wb.close()
    return out

def chunked_items(items: List[Dict[str,str]], n: int) -> Iterable[List[Dict[str,str]]]:
    buf = []
    for x in items:
        buf.append(x)
        if len(buf) == n:
            yield buf; buf = []
    if buf: yield buf

# ───────── Compose/send text helpers ─────────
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
    try: d.execute_script("arguments[0].scrollIntoView({block:'end'});", box)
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
        pyperclip.copy(text); el.click(); time.sleep(0.05); el.send_keys(Keys.CONTROL, 'v')
        return True
    except Exception:
        return False

def type_text_like_human(el, text: str, fast: bool = False):
    safe = strip_non_bmp(text)
    delay_lo, delay_hi = (0.01, 0.03) if fast else (0.03, 0.10)
    for ch in safe:
        if ch == "\n": el.send_keys(Keys.SHIFT, Keys.ENTER)
        else: el.send_keys(ch)
        time.sleep(random.uniform(delay_lo, delay_hi))

def insert_text_with_linebreaks(d: webdriver.Chrome, el, text: str, pacer: PaceController, fast: bool = False):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = text.split("\n")
    t0 = time.perf_counter()
    for i, seg in enumerate(parts):
        if seg:
            if USE_JS_INSERT:
                try: js_insert_text(d, el, seg)
                except Exception:
                    if paste_via_clipboard(el, seg): pass
                    else: type_text_like_human(el, seg, fast=fast)
            elif paste_via_clipboard(el, seg): pass
            else: type_text_like_human(el, seg, fast=fast)
        if i < len(parts) - 1:
            el.send_keys(Keys.SHIFT, Keys.ENTER)
            if not fast:
                time.sleep(0.05)
    pacer.ema_type.update(max(0.2 if fast else 0.4, time.perf_counter() - t0))

def type_and_send_message(wait: WebDriverWait, text: str, pacer: PaceController, fast: bool = False) -> bool:
    d = wait._driver
    try:
        box = get_editor(wait)
        insert_text_with_linebreaks(d, box, text, pacer, fast=fast)
        if fast:
            # minimal pause before send
            time.sleep(0.02)
        else:
            pacer.after_type()

        try:
            send_btn = WebDriverWait(d, SEND_CLICK_WAIT_S).until(EC.element_to_be_clickable(
                (By.XPATH, "//div[@id='main']//footer//*[@role='button' and @aria-label='Send']")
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
        if fast:
            time.sleep(0.02)
        else:
            pacer.after_send()
        return True
    except Exception as e:
        print(f"{ts()}  · DEBUG send exception → {e}")
        return False

# ───────── Collect from latest bubble ─────────
def collect_numbers_from_latest_message(wait: WebDriverWait) -> List[str]:
    d = wait._driver
    print(f"{ts()}  · Targeting latest pasted block in '{CHAT_TITLE}'…")
    scroll_message_pane_to_bottom(wait)
    nums, seen = [], set()
    xpath_last_out_block = ("(//div[@id='main']//div[contains(@class,'message-out')]//div[contains(@class,'copyable-text')])[last()]")
    bubble = None
    try: bubble = d.find_element(By.XPATH, xpath_last_out_block)
    except Exception: bubble = None
    def maybe_add(raw: str):
        can = canonicalize_indian_number(raw)
        if can and can not in seen:
            seen.add(can); nums.append(can)
    if bubble is not None:
        anchors = bubble.find_elements(By.TAG_NAME, "a")
        for a in anchors:
            raw = (a.text or a.get_attribute("title") or "").strip()
            if raw: maybe_add(raw)
        free_text = bubble.text or ""
        for can in find_indian_numbers_in_text(free_text):
            if can not in seen: seen.add(can); nums.append(can)
    if not nums:
        print(f"{ts()}  · Fallback: scanning visible anchors.")
        anchors = d.find_elements(By.XPATH, "//main//a")
        for a in anchors:
            raw = (a.text or a.get_attribute("title") or "").strip()
            if raw: maybe_add(raw)
    print(f"{ts()}  · Latest block yields {len(nums)} numbers.")
    return nums

# ───────── DM open/send ─────────
def open_dm_via_deeplink(wait: WebDriverWait, pacer: PaceController, msisdn_plus: str) -> None:
    d = wait._driver; phone = strip_plus(msisdn_plus); t0 = time.perf_counter()
    d.get(f"https://web.whatsapp.com/send?phone={phone}")
    pacer.ema_nav.update(time.perf_counter() - t0); pacer.after_nav()

def wait_for_right_pane(wait: WebDriverWait, pacer: PaceController, fast: bool = False) -> bool:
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
    if not fast:
        pacer.after_dm_ready()
    return True

def type_and_send_pitch_to_dm(wait: WebDriverWait, pacer: PaceController, fast: bool = False) -> bool:
    return type_and_send_message(wait, MESSAGE_TEXT, pacer, fast=fast)

def send_to_number(wait: WebDriverWait, pacer: PaceController, target: str) -> Tuple[bool, str]:
    backoff = 3.0
    for attempt in range(1, 3+1):
        try:
            print(f"{ts()}  · Opening DM via deep-link for {target} (attempt {attempt}/3)…")
            open_dm_via_deeplink(wait, pacer, target)
            # FAST PHASE begins once DM window opens:
            if not wait_for_right_pane(wait, pacer, fast=True):
                note = "not on WhatsApp / DM failed"; print(f"{ts()}  · {note}."); return False, note
            print(f"{ts()}  · DM ready with {target}. Typing & sending (fast)…")
            if type_and_send_pitch_to_dm(wait, pacer, fast=True):
                status = "DRY_RUN" if DRY_RUN else "SENT"
                print(f"{ts()}  · {status} to {target} ✅"); return True, ""
            else:
                raise RuntimeError("type_and_send_message failed")
        except Exception as e:
            note = f"send error: {e}"
            print(f"{ts()}  · {note}")
            if attempt < 3:
                sleep_for = backoff + random.uniform(0.5, 1.5)
                print(f"{ts()}  · Retrying in ~{int(sleep_for)}s…"); time.sleep(sleep_for); backoff *= 2
            else:
                return False, note

# ───────── Main flow ─────────
def main():
    if not OPENPYXL_OK:
        raise RuntimeError("openpyxl is required. pip install openpyxl")

    pacer = PaceController()
    driver = make_driver()
    created_bg_handle = None
    wait = WebDriverWait(driver, GLOBAL_WAIT_S)

    if ATTACH_TO_EXISTING and BACKGROUND_NO_POP:
        try: created_bg_handle = open_silent_target(driver)
        except Exception as e: print(f"{ts()}  · WARN: background target creation failed: {e}")

    sent_numbers, meta = load_existing_checkpoint(OUTPUT_XLSX)

    try:
        excel_items_all = read_numbers_from_excel_column(
            EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, EXCEL_MAX_ROWS
        )
        print(f"{ts()}  · Excel column B yielded {len(excel_items_all)} unique rows (≤{EXCEL_MAX_ROWS}).")

        start_index = 0
        if RESUME_FROM_MSISDN.strip():
            resume_can = canonicalize_indian_number(RESUME_FROM_MSISDN)
            if not resume_can:
                print(f"{ts()}  · WARNING: Could not canonicalize RESUME_FROM_MSISDN={RESUME_FROM_MSISDN!r}. Starting from top.")
            else:
                idx = next((i for i, it in enumerate(excel_items_all) if it["canon"] == resume_can), -1)
                if idx >= 0:
                    excel_row = excel_items_all[idx]["row_1b"]
                    start_index = idx + (1 if RESUME_START_AFTER_MATCH else 0)
                    pos_desc = "after" if RESUME_START_AFTER_MATCH else "at"
                    print(f"{ts()}  · Resume matched {resume_can} at Excel row {excel_row}, unique-index {idx}. Starting {pos_desc} this item (start_index={start_index}).")
                else:
                    print(f"{ts()}  · WARNING: Resume number {resume_can} not found in Excel selection. Starting from top.")
        else:
            if RESUME_ENABLE:
                start_index = max(0, int(RESUME_TARGET_INDEX_1BASED) - 1)
                if start_index >= len(excel_items_all):
                    print(f"{ts()}  · WARNING: RESUME_TARGET_INDEX_1BASED out of range. Starting from top.")
                    start_index = 0

        excel_slice = excel_items_all[start_index:]
        excel_items = [it for it in excel_slice if it["canon"] not in sent_numbers]

        if not excel_items:
            print(f"{ts()}  · Nothing to do: no unsent numbers from the chosen start point."); return

        wait_for_login(wait, pacer); meta["last_chat"] = CHAT_TITLE
        if not open_chat_by_title(wait, pacer, CHAT_TITLE):
            print(f"{ts()}  · ERROR: Could not find chat titled {CHAT_TITLE!r}."); return

        total_planned = len(excel_items) if not TEST else min(1, len(excel_items))
        print(f"{ts()}  · Will process {total_planned} numbers in blocks of {BATCH_SIZE} starting at unique-index {start_index}.")

        processed_total = 0
        for block in chunked_items(excel_items, BATCH_SIZE):
            if TEST and processed_total >= 1:
                print(f"{ts()}  · TEST mode complete."); break

            # 1) Post this block RAW (normal speed) to 'numbers'
            raw_lines = [it["raw"] for it in block]
            block_text = "\n".join(raw_lines)
            print(f"{ts()}  · Posting a block of {len(block)} numbers to '{CHAT_TITLE}'…")
            if not open_chat_by_title(wait, pacer, CHAT_TITLE):
                print(f"{ts()}  · ERROR: cannot reopen '{CHAT_TITLE}'."); break
            ok_post = type_and_send_message(wait, block_text, pacer, fast=False)
            if not ok_post:
                print(f"{ts()}  · ERROR: failed to post block to '{CHAT_TITLE}'."); continue
            time.sleep(1.2)  # allow auto-linkify

            # 2) Parse latest bubble → canonical list
            bubble_numbers = collect_numbers_from_latest_message(wait)
            if not bubble_numbers:
                print(f"{ts()}  · WARNING: latest bubble yielded 0 numbers. Continuing…"); continue

            # 3) DM each number (FAST only during type/send after DM opens)
            for target in bubble_numbers:
                if TEST and processed_total >= 1:
                    print(f"{ts()}  · TEST mode complete."); break
                if target in sent_numbers:
                    continue

                pacer._cap_per_hour(); pacer.maybe_breaks()
                ok, note = send_to_number(wait, pacer, target)
                if ok:
                    status = "DRY_RUN" if DRY_RUN else "SENT"
                    append_row(OUTPUT_XLSX, target, status, MESSAGE_TEXT, "", meta)
                    if not DRY_RUN: sent_numbers.add(target)
                    processed_total += 1; pacer.note_sent_now()
                else:
                    status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
                    append_row(OUTPUT_XLSX, target, status, MESSAGE_TEXT, note, meta)

            # 4) Return to 'numbers' for next block
            open_chat_by_title(wait, pacer, CHAT_TITLE)

        print(f"{ts()}  · Done. Processed {processed_total} numbers (source cap {EXCEL_MAX_ROWS}).")
    except KeyboardInterrupt:
        print(f"\n{ts()}  · Interrupted by user.")
    except Exception as e:
        print(f"{ts()}  · Fatal error: {e}"); traceback.print_exc()
    finally:
        if ATTACH_TO_EXISTING and created_bg_handle:
            try:
                driver.switch_to.window(created_bg_handle)
                driver.close()
            except Exception:
                pass
        try: driver.quit()
        except Exception: pass

if __name__ == "__main__":
    main()

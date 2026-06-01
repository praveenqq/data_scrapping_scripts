

# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# """
# WhatsApp Web → Excel numbers (col B) → DM each via deeplink
# - Sends image + caption (emoji-safe), preserving line breaks & blank lines
# - Test mode: DM only TEST_NUMBER
# - Write-back to Excel: 'Sent' = 1 and 'SentAt (IST)' timestamp (columns C & D if numbers are in B)
# - No group navigation; everything is direct deeplink
# - Human-like pacing with random delays + micro breaks
# """

# import os, time, random, re, traceback, json
# from datetime import datetime, timedelta, timezone
# from typing import List, Tuple, Dict, Optional

# from selenium import webdriver
# from selenium.common.exceptions import TimeoutException
# from selenium.webdriver import ActionChains
# from selenium.webdriver.common.by import By
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.chrome.service import Service as ChromeService
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from webdriver_manager.chrome import ChromeDriverManager

# # ───────── USER CONFIG ─────────
# EXCEL_PATH                  = "/home/ghtyghty/Documents/automation/whatsapp/AY Startup Community 7a.xlsx"
# EXCEL_SHEET_NAME            = None     # None → first sheet
# EXCEL_COLUMN_INDEX_1BASED   = 2        # numbers in column B
# EXCEL_START_ROW             = 2        # skip header
# EXCEL_MAX_ROWS              = None     # None → all

# # Write-back columns (relative to numbers column)
# SENT_FLAG_COL_OFFSET_FROM_NUM = 1      # col C if numbers in B
# SENT_DATE_COL_OFFSET_FROM_NUM = 2      # col D if numbers in B

# IS_TEST                     = False
# TEST_NUMBER                 = "+918009726785"

# DRY_RUN                     = False
# HEADLESS                    = False

# MESSAGE_TEXT = (
#     "🌸✨ Happy Navratri from Printila! ✨🌸\n"
#     "\n"
#     "Celebrate this festive season with joy & colors 💜\n"
#     "\n\n"
#     "What we offer:\n"
#     "• Custom T-shirts & Hoodies\n"
#     "• ID Cards & Lanyards\n"
#     "• Festive & Corporate Gift Hampers 🎁\n"
#     "• Onboarding / Client Merch Kits\n"
#     "\n"
#     "✅ In-house manufacturing\n"
#     "✅ Competitive pricing + Pan-India delivery 🚚\n"
#     "\n\n"
#     "Would you like to see our Navratri–Diwali gifting catalog? 🌟\n"
#     "\n"
#     "📞 +91 9717939643 | 📧 praveen@printila.in"
# )

# # Media attach
# ATTACH_IMAGE         = True
# SEND_TEXT_AS_CAPTION = True
# MEDIA_FILES          = [
#     "/home/ghtyghty/Downloads/Happy Diwali.png"
# ]

# # Selenium / waits
# GLOBAL_WAIT_S        = 30
# HOME_WAIT            = 60
# DM_READY_TIMEOUT_1   = 35
# DM_READY_TIMEOUT_2   = 55
# SEND_CLICK_WAIT_S    = 20

# # ───────── Pacing (tweak freely) ─────────
# def snooze(lo, hi): time.sleep(random.uniform(lo, hi))

# PAUSE_AFTER_PAGE_LOAD      = (1.5, 2.5)
# PAUSE_AFTER_DM_OPEN        = (2.0, 3.0)
# PAUSE_AFTER_DM_READY       = (1.0, 1.8)
# PAUSE_AFTER_MEDIA_PICK     = (1.0, 1.8)
# PAUSE_AFTER_CAPTION_FOCUS  = (0.4, 0.8)
# PAUSE_AFTER_CAPTION_SET    = (0.8, 1.2)
# PAUSE_BEFORE_SEND          = (1.0, 1.6)
# PAUSE_AFTER_SEND           = (2.0, 3.0)
# PAUSE_BETWEEN_NUMBERS      = (7.0, 12.0)

# MICRO_BREAK_EVERY_RANGE    = (8, 14)     # after N messages…
# MICRO_BREAK_SECONDS        = (30, 60)    # …pause this long

# # ───────── Logs / checkpoint (separate from your source Excel) ─────────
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
# IST_TZ = timezone(timedelta(hours=5, minutes=30))
# def ts() -> str: return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
# def now_utc_iso() -> str: return datetime.now(timezone.utc).isoformat()

# def now_ist_naive() -> datetime:
#     """IST local time as a naive datetime (Excel-friendly)."""
#     return (datetime.utcnow() + timedelta(hours=5, minutes=30)).replace(tzinfo=None)

# CTRL_CHARS = ["\u202a","\u202c","\u200e","\u200f","\u2066","\u2067","\u2068","\u2069"]

# def normalize_plus_text(s: str) -> str:
#     if not s:
#         return ""
#     for ch in CTRL_CHARS:
#         s = s.replace(ch, "")
#     s = s.replace("\u00A0", " ")
#     s = re.sub(r"\s+", "", s)
#     return s.strip()

# def to_normal_form(s: str) -> str:
#     s = normalize_plus_text((s or "").strip())
#     s = re.sub(r"[^\d+]", "", s)
#     return s

# def strip_plus(s: str) -> str:
#     return s[1:] if s.startswith("+") else s

# def strip_non_bmp(s: str) -> str:
#     return "".join(ch if ord(ch) <= 0xFFFF else " " for ch in s)

# def canonicalize_indian_number(raw: str) -> Optional[str]:
#     n = to_normal_form(raw or "")
#     if n.startswith("0091") and len(n) == 14 and re.fullmatch(r"0091[6-9]\d{9}", n):
#         return "+91" + n[4:]
#     if n.startswith("+91") and len(n) == 13 and re.fullmatch(r"\+91[6-9]\d{9}", n):
#         return n
#     if n.startswith("91") and len(n) == 12 and re.fullmatch(r"91[6-9]\d{9}", n):
#         return "+91" + n[2:]
#     if n.startswith("0") and len(n) == 11:
#         n = n[1:]
#     if len(n) == 10 and re.fullmatch(r"[6-9]\d{9}", n):
#         return "+91" + n
#     return None

# def find_indian_numbers_in_text(text: str) -> List[str]:
#     if not text:
#         return []
#     text = text.replace("\u00A0", " ")
#     pat = re.compile(r"(?<!\d)(?:\+?91|0091|0)?[6-9]\d{9}(?!\d)")
#     out, seen = [], set()
#     for m in pat.finditer(text):
#         can = canonicalize_indian_number(m.group())
#         if can and can not in seen:
#             seen.add(can)
#             out.append(can)
#     return out

# def default_meta():
#     return {"last_saved": now_utc_iso(), "last_number": None,
#             "totals": {"sent":0,"skipped":0,"errors":0}}

# def load_existing_checkpoint(filename_xlsx: str) -> Tuple[set, dict]:
#     sent, meta = set(), default_meta()
#     if os.path.exists(META_JSON):
#         try:
#             with open(META_JSON, "r", encoding="utf-8") as f:
#                 meta.update(json.load(f))
#         except Exception:
#             pass
#     if OPENPYXL_OK and os.path.exists(filename_xlsx):
#         try:
#             from openpyxl import load_workbook
#             wb = load_workbook(filename_xlsx)
#             if "SENT" in wb.sheetnames:
#                 ws = wb["SENT"]
#                 for r in ws.iter_rows(min_row=2, values_only=True):
#                     num = (r[0] or "").strip()
#                     status = (r[1] or "").strip()
#                     if num and status.upper() == "SENT":
#                         sent.add(num)
#             wb.close()
#         except Exception:
#             pass
#     elif os.path.exists(OUTPUT_CSV):
#         import csv
#         try:
#             with open(OUTPUT_CSV, "r", encoding="utf-8", newline="") as f:
#                 for r in csv.DictReader(f):
#                     num = (r.get("Number") or "").strip()
#                     if num and (r.get("Status") or "").upper() == "SENT":
#                         sent.add(num)
#         except Exception:
#             pass
#     return sent, meta

# def _save_meta(meta: dict):
#     try:
#         with open(META_JSON, "w", encoding="utf-8") as f:
#             json.dump(meta, f, ensure_ascii=False, indent=2)
#     except Exception:
#         pass

# def append_row(filename_xlsx: str, number: str, status: str, preview: str, note: str, meta: dict):
#     meta["last_saved"] = now_utc_iso()
#     meta["last_number"] = number
#     _save_meta(meta)
#     if OPENPYXL_OK:
#         from openpyxl import Workbook, load_workbook
#         if os.path.exists(filename_xlsx):
#             wb = load_workbook(filename_xlsx)
#         else:
#             wb = Workbook()
#             wb.remove(wb.active)
#             ws0 = wb.create_sheet("SENT")
#             ws0.append(["Number","Status","LastAttemptISO","MessagePreview","Note"])
#         ws = wb["SENT"] if "SENT" in wb.sheetnames else wb.create_sheet("SENT")
#         ws.append([number, status, meta["last_saved"], (preview or "")[:200], note])
#         tmp = filename_xlsx + ".tmp"
#         wb.save(tmp)
#         wb.close()
#         os.replace(tmp, filename_xlsx)
#     else:
#         import csv
#         header = ["Number","Status","LastAttemptISO","MessagePreview","Note"]
#         need_header = not os.path.exists(OUTPUT_CSV)
#         with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as f:
#             wr = csv.writer(f)
#             if need_header:
#                 wr.writerow(header)
#             wr.writerow([number, status, meta["last_saved"], (preview or "")[:200], note])

# # ───────── Selenium plumbing ─────────
# def make_driver() -> webdriver.Chrome:
#     opts = Options()
#     if HEADLESS:
#         opts.add_argument("--headless=new")
#     opts.add_argument("--no-sandbox")
#     opts.add_argument("--disable-dev-dev-shm-usage")
#     opts.add_argument("--disable-dev-shm-usage")
#     service = ChromeService(ChromeDriverManager().install())
#     driver = webdriver.Chrome(service=service, options=opts)
#     driver.set_window_size(1366, 900)
#     return driver

# def accept_overlays(driver: webdriver.Chrome):
#     for xp in [
#         "//button[contains(.,'Accept')]",
#         "//button[contains(.,'Allow all')]",
#         "//button[contains(.,'Got it')]",
#         "//button[contains(.,'OK')]",
#     ]:
#         try:
#             WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xp))).click()
#             snooze(0.2, 0.5)
#         except Exception:
#             pass

# def wait_for_home(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "side")))
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "pane-side")))
#         return True
#     except TimeoutException:
#         return False

# def wait_for_login(wait: WebDriverWait):
#     print(f"{ts()}  · Opening WhatsApp Web… Scan the QR if prompted.")
#     d = wait._driver
#     d.get("https://web.whatsapp.com/")
#     WebDriverWait(d, GLOBAL_WAIT_S).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
#     accept_overlays(d)
#     if not wait_for_home(wait):
#         while True:
#             try:
#                 lst = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
#                 if lst.is_displayed():
#                     break
#             except Exception:
#                 pass
#             time.sleep(0.8)
#     print(f"{ts()}  · Logged in, chat list visible.")
#     snooze(*PAUSE_AFTER_PAGE_LOAD)

# # ───────── Lexical multiline insertion helpers ─────────
# def _editor_text_len(d: webdriver.Chrome, el) -> int:
#     try:
#         return int(d.execute_script("return (arguments[0].innerText||'').trim().length;", el) or 0)
#     except Exception:
#         return 0

# def js_insert_multiline_lexical(d: webdriver.Chrome, el, text: str) -> bool:
#     """
#     Insert text preserving line-breaks using Lexical's insertLineBreak (Shift+Enter).
#     """
#     script = r"""
# const el = arguments[0];
# const txt = String(arguments[1] ?? "").replace(/\r\n/g, "\n");
# el.focus();

# // clear
# try { document.execCommand('selectAll', false, null); } catch (_) {}
# try { document.execCommand('delete', false, null); } catch (_) {}

# const dispatchLB = () => {
#   el.dispatchEvent(new InputEvent('beforeinput', {inputType:'insertLineBreak', bubbles:true, composed:true}));
#   el.dispatchEvent(new InputEvent('input',        {inputType:'insertLineBreak', bubbles:true, composed:true}));
# };

# const lines = txt.split("\n");
# for (let i = 0; i < lines.length; i++) {
#   const ln = lines[i];
#   if (ln.length > 0) {
#     try { document.execCommand('insertText', false, ln); }
#     catch (_) {
#       const n = document.createTextNode(ln);
#       const sel = window.getSelection();
#       const range = sel.rangeCount ? sel.getRangeAt(0) : (function(){
#         const r = document.createRange(); r.selectNodeContents(el); r.collapse(false); return r;
#       })();
#       range.insertNode(n);
#       range.setStartAfter(n); range.setEndAfter(n); sel.removeAllRanges(); sel.addRange(range);
#     }
#   }
#   if (i < lines.length - 1) dispatchLB();
# }
# """
#     try:
#         d.execute_script(script, el, text)
#     except Exception:
#         return False
#     time.sleep(0.12)
#     return _editor_text_len(d, el) > 0

# def set_overlay_caption_text(d: webdriver.Chrome, el, txt: str) -> bool:
#     if js_insert_multiline_lexical(d, el, txt):
#         return True
#     if PYPERCLIP_OK:
#         try:
#             pyperclip.copy(txt)
#             el.click(); time.sleep(0.05)
#             el.send_keys(Keys.CONTROL, 'v')
#             time.sleep(0.15)
#             if _editor_text_len(d, el) > 0:
#                 return True
#         except Exception:
#             pass
#     safe = strip_non_bmp(txt)
#     try:
#         el.click(); time.sleep(0.05); el.send_keys(safe)
#     except Exception:
#         pass
#     time.sleep(0.12)
#     return _editor_text_len(d, el) > 0

# # ───────── Media attach / overlay ─────────
# def open_attach_menu_and_get_media_input(wait: WebDriverWait):
#     d = wait._driver
#     try:
#         attach_btn = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
#             (By.XPATH, "//div[@id='main']//footer//*[@role='button' and contains(@aria-label,'Attach')]")))
#     except Exception:
#         attach_btn = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
#             (By.XPATH, "//div[@id='main']//footer//*[self::button or self::div][@role='button'][.//*[@data-icon='plus-rounded'] or contains(@aria-label,'Attach')]")))
#     try:
#         d.execute_script("arguments[0].click();", attach_btn)
#     except Exception:
#         try:
#             attach_btn.click()
#         except Exception:
#             ActionChains(d).move_to_element(attach_btn).click(attach_btn).perform()
#     snooze(*PAUSE_AFTER_MEDIA_PICK)

#     inputs = d.find_elements(By.XPATH, "//input[@type='file' and contains(@accept,'image')]")
#     target = inputs[0] if inputs else None
#     if not target:
#         raise RuntimeError("Could not find file input for Photos & videos.")
#     try:
#         d.execute_script("""
#             arguments[0].style.display='block';
#             arguments[0].style.visibility='visible';
#             arguments[0].style.opacity=1;
#             arguments[0].style.height='2px';
#             arguments[0].style.width='2px';
#         """, target)
#     except Exception:
#         pass
#     return target

# def wait_for_media_preview(wait: WebDriverWait, timeout: int = 30) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//button[@aria-label='Close' or @title='Close']")))
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//*[@aria-label='Add file']")))
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//*[contains(@class,'lexical-rich-text-input')]")))
#         return True
#     except TimeoutException:
#         return False

# def _find_overlay_caption_box(d: webdriver.Chrome, timeout: int = 30):
#     try:
#         WebDriverWait(d, timeout).until(
#             EC.presence_of_element_located((By.XPATH, "//button[@aria-label='Close' or @title='Close']")))
#         WebDriverWait(d, timeout).until(
#             EC.presence_of_element_located((By.XPATH, "//*[@aria-label='Add file']")))
#     except TimeoutException:
#         return None

#     xp = ("(//*[@aria-label='Add file']"
#           "/ancestor::*[contains(@class,'x1c4vz4f')][1]"
#           "/preceding::div[contains(@class,'lexical-rich-text-input')]"
#           "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true'])[1]")

#     try:
#         box = WebDriverWait(d, timeout).until(EC.presence_of_element_located((By.XPATH, xp)))
#         WebDriverWait(d, timeout).until(EC.visibility_of(box))
#         return box
#     except TimeoutException:
#         try:
#             box = WebDriverWait(d, 8).until(EC.presence_of_element_located((
#                 By.XPATH,
#                 "(//div[contains(@class,'lexical-rich-text-input')]"
#                 "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true'"
#                 " and not(ancestor::footer[@id='main'])])[last()]"
#             )))
#             WebDriverWait(d, 8).until(EC.visibility_of(box))
#             return box
#         except TimeoutException:
#             return None

# def caption_and_send_media(wait: WebDriverWait, caption_text: str) -> bool:
#     d = wait._driver
#     if not wait_for_media_preview(wait, timeout=35):
#         print(f"{ts()}  · ERROR: media preview did not appear.")
#         return False

#     box = _find_overlay_caption_box(d, timeout=30)
#     if box is None:
#         print(f"{ts()}  · ERROR: could not locate the caption field (overlay).")
#         return False

#     if caption_text:
#         try:
#             d.execute_script("arguments[0].scrollIntoView({block:'center'});", box)
#         except Exception:
#             pass
#         try:
#             box.click()
#         except Exception:
#             d.execute_script("arguments[0].focus();", box)
#         snooze(*PAUSE_AFTER_CAPTION_FOCUS)

#         ok = set_overlay_caption_text(d, box, caption_text)
#         if not ok:
#             print(f"{ts()}  · WARN: caption editor did not receive text; will send image without caption.")
#         snooze(*PAUSE_AFTER_CAPTION_SET)

#     if DRY_RUN:
#         print(f"{ts()}  · DRY_RUN: media prepared (closing preview without sending).")
#         try:
#             close_btn = d.find_element(By.XPATH, "//button[@aria-label='Close' or @title='Close']")
#             d.execute_script("arguments[0].click();", close_btn)
#         except Exception:
#             pass
#         return True

#     snooze(*PAUSE_BEFORE_SEND)
#     try:
#         send_btn_xp = ("(//*[@aria-label='Add file']"
#                        "/ancestor::*[contains(@class,'x1c4vz4f')][1]"
#                        "/following::div[@role='button' and (@aria-label='Send' or @title='Send')])[1]")
#         send_btn = WebDriverWait(d, 20).until(EC.element_to_be_clickable((By.XPATH, send_btn_xp)))
#         try:
#             d.execute_script("arguments[0].click();", send_btn)
#         except Exception:
#             send_btn.click()
#     except Exception:
#         try:
#             box.send_keys(Keys.ENTER)
#         except Exception:
#             return False

#     snooze(*PAUSE_AFTER_SEND)
#     return True

# def attach_media_and_optionally_caption(wait: WebDriverWait, file_paths: List[str], caption: Optional[str]) -> bool:
#     d = wait._driver
#     valid = [p for p in file_paths if p and os.path.isfile(p)]
#     if not valid:
#         print(f"{ts()}  · WARN: No valid media files found to attach.")
#         return False
#     try:
#         input_el = open_attach_menu_and_get_media_input(wait)
#         input_el.send_keys("\n".join(valid))
#         if not wait_for_media_preview(wait, timeout=45):
#             print(f"{ts()}  · ERROR: media preview did not appear.")
#             return False
#         snooze(*PAUSE_AFTER_MEDIA_PICK)
#         cap = caption if (caption and SEND_TEXT_AS_CAPTION) else ""
#         return caption_and_send_media(wait, cap)
#     except Exception as e:
#         print(f"{ts()}  · ERROR during media attach: {e}")
#         return False

# # ───────── DM open/send ─────────
# def open_dm_via_deeplink(wait: WebDriverWait, msisdn_plus: str) -> None:
#     d = wait._driver; phone = strip_plus(msisdn_plus)
#     d.get(f"https://web.whatsapp.com/send?phone={phone}")
#     snooze(*PAUSE_AFTER_DM_OPEN)

# def wait_for_right_pane(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.ID, "main")))
#         WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")))
#         snooze(*PAUSE_AFTER_DM_READY)
#         return True
#     except Exception:
#         return False

# def type_and_send_text_only(wait: WebDriverWait, text: str) -> bool:
#     d = wait._driver
#     try:
#         box = WebDriverWait(d, 25).until(EC.presence_of_element_located(
#             (By.XPATH, "//div[@id='main']//footer//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true']")))
#         WebDriverWait(d, 10).until(EC.visibility_of(box))
#         box.click()
#         snooze(0.2, 0.4)
#         ok = js_insert_multiline_lexical(d, box, text)
#         if not ok and PYPERCLIP_OK:
#             try:
#                 pyperclip.copy(text)
#                 box.send_keys(Keys.CONTROL, 'v')
#                 time.sleep(0.15)
#             except Exception:
#                 pass
#         snooze(*PAUSE_BEFORE_SEND)
#         try:
#             send_btn = WebDriverWait(d, SEND_CLICK_WAIT_S).until(EC.element_to_be_clickable(
#                 (By.XPATH, "//div[@id='main']//footer//*[@role='button' and @aria-label='Send']")))
#             d.execute_script("arguments[0].click();", send_btn)
#         except Exception:
#             box.send_keys(Keys.ENTER)
#         snooze(*PAUSE_AFTER_SEND)
#         return True
#     except Exception as e:
#         print(f"{ts()}  · DEBUG text send exception → {e}")
#         return False

# def send_to_number(wait: WebDriverWait, target: str, msg_counter: Dict[str,int]) -> Tuple[bool, str]:
#     backoff = 3.0
#     for attempt in range(1, 3 + 1):
#         try:
#             print(f"{ts()}  · Opening DM for {target} (attempt {attempt}/3)…")
#             open_dm_via_deeplink(wait, target)
#             if not wait_for_right_pane(wait):
#                 note = "not on WhatsApp / DM failed"
#                 print(f"{ts()}  · {note}.")
#                 return False, note
#             print(f"{ts()}  · DM ready with {target}. Sending…")
#             if ATTACH_IMAGE:
#                 ok = attach_media_and_optionally_caption(wait, MEDIA_FILES, MESSAGE_TEXT if SEND_TEXT_AS_CAPTION else "")
#             else:
#                 ok = type_and_send_text_only(wait, MESSAGE_TEXT)
#             if ok:
#                 print(f"{ts()}  · {'DRY_RUN' if DRY_RUN else 'SENT'} to {target} ✅")
#                 msg_counter["count"] += 1
#                 # Micro-breaks
#                 if msg_counter["count"] >= msg_counter["next_break_at"]:
#                     dur = random.uniform(*MICRO_BREAK_SECONDS)
#                     print(f"{ts()}  · Micro break ~{int(dur)}s…")
#                     time.sleep(dur)
#                     msg_counter["count"] = 0
#                     msg_counter["next_break_at"] = random.randint(*MICRO_BREAK_EVERY_RANGE)
#                 return True, ""
#             else:
#                 raise RuntimeError("send failed")
#         except Exception as e:
#             note = f"send error: {e}"
#             print(f"{ts()}  · {note}")
#             if attempt < 3:
#                 sleep_for = backoff + random.uniform(0.5, 1.5)
#                 print(f"{ts()}  · Retrying in ~{int(sleep_for)}s…")
#                 time.sleep(sleep_for)
#                 backoff *= 2
#             else:
#                 return False, note

# # ───────── Excel helpers ─────────
# def read_numbers_from_excel_column(path: str,
#                                    sheet_name: Optional[str],
#                                    col_index_1b: int,
#                                    start_row: int,
#                                    max_rows: Optional[int]) -> List[Dict[str, str]]:
#     if not OPENPYXL_OK:
#         raise RuntimeError("openpyxl is required to read Excel files.")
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

# def write_sent_flag_and_date(path: str,
#                              sheet_name: Optional[str],
#                              row_1b: int,
#                              num_col_1b: int,
#                              flag_col_offset: int,
#                              date_col_offset: int):
#     """Writes 1 and IST datetime into columns next to the number column (e.g., C & D)."""
#     from openpyxl import load_workbook
#     wb = load_workbook(path)
#     ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

#     flag_col = num_col_1b + flag_col_offset
#     date_col = num_col_1b + date_col_offset

#     if ws.cell(1, flag_col).value in (None, ""):
#         ws.cell(1, flag_col).value = "Sent"
#     if ws.cell(1, date_col).value in (None, ""):
#         ws.cell(1, date_col).value = "SentAt (IST)"

#     ws.cell(row_1b, flag_col).value = 1
#     cell_dt = ws.cell(row_1b, date_col)
#     cell_dt.value = now_ist_naive()  # <-- naive IST for Excel compatibility
#     try:
#         cell_dt.number_format = "yyyy-mm-dd hh:mm"
#     except Exception:
#         pass

#     tmp = path + ".tmp"
#     wb.save(tmp)
#     wb.close()
#     os.replace(tmp, path)

# # ───────── Main flow ─────────
# def main():
#     driver = make_driver()
#     wait = WebDriverWait(driver, GLOBAL_WAIT_S)
#     sent_numbers, meta = load_existing_checkpoint(OUTPUT_XLSX)

#     try:
#         wait_for_login(wait)

#         if IS_TEST:
#             targets = [canonicalize_indian_number(TEST_NUMBER)] if canonicalize_indian_number(TEST_NUMBER) else []
#             if not targets:
#                 print(f"{ts()}  · TEST_NUMBER invalid.")
#                 return
#             msg_counter = {"count": 0, "next_break_at": random.randint(*MICRO_BREAK_EVERY_RANGE)}
#             for target in targets[:1]:
#                 ok, note = send_to_number(wait, target, msg_counter)
#                 preview = MESSAGE_TEXT if not ATTACH_IMAGE else f"[MEDIA]{' + caption' if SEND_TEXT_AS_CAPTION else ''}"
#                 if ok:
#                     status = "DRY_RUN" if DRY_RUN else "SENT"
#                     append_row(OUTPUT_XLSX, target, status, preview, "IS_TEST", meta)
#                 else:
#                     status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
#                     append_row(OUTPUT_XLSX, target, status, preview, f"IS_TEST: {note}", meta)
#             print(f"{ts()}  · Test mode done.")
#             return

#         # Normal: read Excel and DM each directly
#         if not OPENPYXL_OK:
#             raise RuntimeError("openpyxl is required. Please install it.")

#         excel_items_all = read_numbers_from_excel_column(
#             EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, EXCEL_MAX_ROWS
#         )
#         print(f"{ts()}  · Excel yielded {len(excel_items_all)} unique numbers.")

#         # Filter out ones already logged as SENT in our log workbook
#         excel_items = [it for it in excel_items_all if it["canon"] not in sent_numbers]
#         if not excel_items:
#             print(f"{ts()}  · Nothing to do: all numbers already in log as SENT.")
#             return

#         msg_counter = {"count": 0, "next_break_at": random.randint(*MICRO_BREAK_EVERY_RANGE)}

#         for it in excel_items:
#             target = it["canon"]
#             ok, note = send_to_number(wait, target, msg_counter)
#             preview = MESSAGE_TEXT if not ATTACH_IMAGE else f"[MEDIA]{' + caption' if SEND_TEXT_AS_CAPTION else ''}"
#             if ok:
#                 status = "DRY_RUN" if DRY_RUN else "SENT"
#                 append_row(OUTPUT_XLSX, target, status, preview, "", meta)
#                 if not DRY_RUN:
#                     try:
#                         write_sent_flag_and_date(
#                             EXCEL_PATH, EXCEL_SHEET_NAME,
#                             it["row_1b"], EXCEL_COLUMN_INDEX_1BASED,
#                             SENT_FLAG_COL_OFFSET_FROM_NUM, SENT_DATE_COL_OFFSET_FROM_NUM
#                         )
#                     except Exception as e:
#                         print(f"{ts()}  · WARN: Excel write-back failed for row {it['row_1b']}: {e}")
#             else:
#                 status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
#                 append_row(OUTPUT_XLSX, target, status, preview, note, meta)

#             # Gentle pause between recipients
#             snooze(*PAUSE_BETWEEN_NUMBERS)

#         print(f"{ts()}  · Done.")

#     except KeyboardInterrupt:
#         print(f"\n{ts()}  · Interrupted by user.")
#     except Exception as e:
#         print(f"{ts()}  · Fatal error: {e}")
#         traceback.print_exc()
#     finally:
#         try:
#             driver.quit()
#         except Exception:
#             pass

# if __name__ == "__main__":
#     main()






# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# """
# WhatsApp Web → Excel numbers (col B) → DM each via deeplink
# - Sends image + caption (emoji-safe), preserving line breaks & blank lines
# - Test mode: DM only TEST_NUMBER
# - Write-back to Excel: 'Sent' = 1 and 'SentAt (IST)' timestamp (columns C & D if numbers are in B)
# - No group navigation; everything is direct deeplink
# - Human-like pacing with random delays + micro breaks

# NEW:
# - START_AFTER_NUMBER: if provided, locate this number in Excel (canonical match) and
#   start sending from the NEXT row onward. If empty/None → start from beginning.
# """

# import os, time, random, re, traceback, json
# from datetime import datetime, timedelta, timezone
# from typing import List, Tuple, Dict, Optional

# from selenium import webdriver
# from selenium.common.exceptions import TimeoutException
# from selenium.webdriver import ActionChains
# from selenium.webdriver.common.by import By
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.chrome.service import Service as ChromeService
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from webdriver_manager.chrome import ChromeDriverManager

# # ───────── USER CONFIG ─────────
# EXCEL_PATH                  = "/home/ghtyghty/Documents/automation/whatsapp/hackEDCode 2.0 ( 26th - 27th April ).xlsx"
# EXCEL_SHEET_NAME            = None     # None → first sheet
# EXCEL_COLUMN_INDEX_1BASED   = 2        # numbers in column B
# EXCEL_START_ROW             = 2        # skip header
# EXCEL_MAX_ROWS              = None     # None → all

# # Start control: leave empty/None to start from the beginning.
# # If set, the script finds this number in Excel and starts from the next number.
# START_AFTER_NUMBER          = ""       # e.g. "+919876543210" or "9876543210" or "00919876543210"

# # Write-back columns (relative to numbers column)
# SENT_FLAG_COL_OFFSET_FROM_NUM = 1      # col C if numbers in B
# SENT_DATE_COL_OFFSET_FROM_NUM = 2      # col D if numbers in B

# IS_TEST                     = False
# TEST_NUMBER                 = "+918009726785"

# DRY_RUN                     = False
# HEADLESS                    = False

# # MESSAGE_TEXT = (
# #     "🌸✨ Happy Navratri from Printila! ✨🌸\n"
# #     "\n"
# #     "Celebrate this festive season with joy & colors 💜\n"
# #     "\n\n"
# #     "What we offer:\n"
# #     "• Custom T-shirts & Hoodies\n"
# #     "• ID Cards & Lanyards\n"
# #     "• Festive & Corporate Gift Hampers 🎁\n"
# #     "• Onboarding / Client Merch Kits\n"
# #     "\n"
# #     "✅ In-house manufacturing\n"
# #     "✅ Competitive pricing + Pan-India delivery 🚚\n"
# #     "\n\n"
# #     "Would you like to see our Navratri–Diwali gifting catalog? 🌟\n"
# #     "\n"
# #     "📞 +91 9717939643 | 📧 praveen@printila.in"
# # )
# MESSAGE_TEXT = (
#     # "🌸✨ Happy Navratri from Printila! ✨🌸\n"
#     # "\n"
#     "🌸✨Celebrate your college events this festive season—add joy & colours with Printila’s customized products ✨🌸\n"
#     "\n\n"
#     "What we offer:\n"
#     "• Custom T-shirts & Hoodies\n"
#     "• ID Cards & Lanyards\n"
#     "• Festive & Corporate Gift Hampers 🎁\n"
#     "• Onboarding / Client Merch Kits\n"
#     "\n"
#     "✅ In-house manufacturing\n"
#     "✅ Competitive pricing + Pan-India delivery 🚚\n"
#     "\n\n"
#     "Would you like to see our Navratri–Diwali gifting catalog? 🌟\n"
#     "\n"
#     "📞 +91 9717939643 | 📧 praveen@printila.in"
# )
# # Media attach
# ATTACH_IMAGE         = True
# SEND_TEXT_AS_CAPTION = True
# MEDIA_FILES          = [
#     # "/home/ghtyghty/Downloads/Happy Diwali.png"
#         "/home/ghtyghty/Documents/notepad-2025.jpg"
# ]

# # Selenium / waits
# GLOBAL_WAIT_S        = 30
# HOME_WAIT            = 60
# DM_READY_TIMEOUT_1   = 35
# DM_READY_TIMEOUT_2   = 55
# SEND_CLICK_WAIT_S    = 20

# # ───────── Pacing (tweak freely) ─────────
# def snooze(lo, hi): time.sleep(random.uniform(lo, hi))

# PAUSE_AFTER_PAGE_LOAD      = (1.5, 2.5)
# PAUSE_AFTER_DM_OPEN        = (2.0, 3.0)
# PAUSE_AFTER_DM_READY       = (1.0, 1.8)
# PAUSE_AFTER_MEDIA_PICK     = (1.0, 1.8)
# PAUSE_AFTER_CAPTION_FOCUS  = (0.4, 0.8)
# PAUSE_AFTER_CAPTION_SET    = (0.8, 1.2)
# PAUSE_BEFORE_SEND          = (1.0, 1.6)
# PAUSE_AFTER_SEND           = (2.0, 3.0)
# PAUSE_BETWEEN_NUMBERS      = (7.0, 12.0)

# MICRO_BREAK_EVERY_RANGE    = (8, 14)     # after N messages…
# MICRO_BREAK_SECONDS        = (30, 60)    # …pause this long

# # ───────── Logs / checkpoint (separate from your source Excel) ─────────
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
# IST_TZ = timezone(timedelta(hours=5, minutes=30))
# def ts() -> str: return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
# def now_utc_iso() -> str: return datetime.now(timezone.utc).isoformat()

# def now_ist_naive() -> datetime:
#     """IST local time as a naive datetime (Excel-friendly)."""
#     return (datetime.utcnow() + timedelta(hours=5, minutes=30)).replace(tzinfo=None)

# CTRL_CHARS = ["\u202a","\u202c","\u200e","\u200f","\u2066","\u2067","\u2068","\u2069"]

# def normalize_plus_text(s: str) -> str:
#     if not s:
#         return ""
#     for ch in CTRL_CHARS:
#         s = s.replace(ch, "")
#     s = s.replace("\u00A0", " ")
#     s = re.sub(r"\s+", "", s)
#     return s.strip()

# def to_normal_form(s: str) -> str:
#     s = normalize_plus_text((s or "").strip())
#     s = re.sub(r"[^\d+]", "", s)
#     return s

# def strip_plus(s: str) -> str:
#     return s[1:] if s.startswith("+") else s

# def strip_non_bmp(s: str) -> str:
#     return "".join(ch if ord(ch) <= 0xFFFF else " " for ch in s)

# def canonicalize_indian_number(raw: str) -> Optional[str]:
#     n = to_normal_form(raw or "")
#     if n.startswith("0091") and len(n) == 14 and re.fullmatch(r"0091[6-9]\d{9}", n):
#         return "+91" + n[4:]
#     if n.startswith("+91") and len(n) == 13 and re.fullmatch(r"\+91[6-9]\d{9}", n):
#         return n
#     if n.startswith("91") and len(n) == 12 and re.fullmatch(r"91[6-9]\d{9}", n):
#         return "+91" + n[2:]
#     if n.startswith("0") and len(n) == 11:
#         n = n[1:]
#     if len(n) == 10 and re.fullmatch(r"[6-9]\d{9}", n):
#         return "+91" + n
#     return None

# def find_indian_numbers_in_text(text: str) -> List[str]:
#     if not text:
#         return []
#     text = text.replace("\u00A0", " ")
#     pat = re.compile(r"(?<!\d)(?:\+?91|0091|0)?[6-9]\d{9}(?!\d)")
#     out, seen = [], set()
#     for m in pat.finditer(text):
#         can = canonicalize_indian_number(m.group())
#         if can and can not in seen:
#             seen.add(can)
#             out.append(can)
#     return out

# def default_meta():
#     return {"last_saved": now_utc_iso(), "last_number": None,
#             "totals": {"sent":0,"skipped":0,"errors":0}}

# def load_existing_checkpoint(filename_xlsx: str) -> Tuple[set, dict]:
#     sent, meta = set(), default_meta()
#     if os.path.exists(META_JSON):
#         try:
#             with open(META_JSON, "r", encoding="utf-8") as f:
#                 meta.update(json.load(f))
#         except Exception:
#             pass
#     if OPENPYXL_OK and os.path.exists(filename_xlsx):
#         try:
#             from openpyxl import load_workbook
#             wb = load_workbook(filename_xlsx)
#             if "SENT" in wb.sheetnames:
#                 ws = wb["SENT"]
#                 for r in ws.iter_rows(min_row=2, values_only=True):
#                     num = (r[0] or "").strip()
#                     status = (r[1] or "").strip()
#                     if num and status.upper() == "SENT":
#                         sent.add(num)
#             wb.close()
#         except Exception:
#             pass
#     elif os.path.exists(OUTPUT_CSV):
#         import csv
#         try:
#             with open(OUTPUT_CSV, "r", encoding="utf-8", newline="") as f:
#                 for r in csv.DictReader(f):
#                     num = (r.get("Number") or "").strip()
#                     if num and (r.get("Status") or "").upper() == "SENT":
#                         sent.add(num)
#         except Exception:
#             pass
#     return sent, meta

# def _save_meta(meta: dict):
#     try:
#         with open(META_JSON, "w", encoding="utf-8") as f:
#             json.dump(meta, f, ensure_ascii=False, indent=2)
#     except Exception:
#         pass

# def append_row(filename_xlsx: str, number: str, status: str, preview: str, note: str, meta: dict):
#     meta["last_saved"] = now_utc_iso()
#     meta["last_number"] = number
#     _save_meta(meta)
#     if OPENPYXL_OK:
#         from openpyxl import Workbook, load_workbook
#         if os.path.exists(filename_xlsx):
#             wb = load_workbook(filename_xlsx)
#         else:
#             wb = Workbook()
#             wb.remove(wb.active)
#             ws0 = wb.create_sheet("SENT")
#             ws0.append(["Number","Status","LastAttemptISO","MessagePreview","Note"])
#         ws = wb["SENT"] if "SENT" in wb.sheetnames else wb.create_sheet("SENT")
#         ws.append([number, status, meta["last_saved"], (preview or "")[:200], note])
#         tmp = filename_xlsx + ".tmp"
#         wb.save(tmp)
#         wb.close()
#         os.replace(tmp, filename_xlsx)
#     else:
#         import csv
#         header = ["Number","Status","LastAttemptISO","MessagePreview","Note"]
#         need_header = not os.path.exists(OUTPUT_CSV)
#         with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as f:
#             wr = csv.writer(f)
#             if need_header:
#                 wr.writerow(header)
#             wr.writerow([number, status, meta["last_saved"], (preview or "")[:200], note])

# # ───────── Selenium plumbing ─────────
# def make_driver() -> webdriver.Chrome:
#     opts = Options()
#     if HEADLESS:
#         opts.add_argument("--headless=new")
#     opts.add_argument("--no-sandbox")
#     opts.add_argument("--disable-dev-dev-shm-usage")
#     opts.add_argument("--disable-dev-shm-usage")
#     service = ChromeService(ChromeDriverManager().install())
#     driver = webdriver.Chrome(service=service, options=opts)
#     driver.set_window_size(1366, 900)
#     return driver

# def accept_overlays(driver: webdriver.Chrome):
#     for xp in [
#         "//button[contains(.,'Accept')]",
#         "//button[contains(.,'Allow all')]",
#         "//button[contains(.,'Got it')]",
#         "//button[contains(.,'OK')]",
#     ]:
#         try:
#             WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xp))).click()
#             snooze(0.2, 0.5)
#         except Exception:
#             pass

# def wait_for_home(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "side")))
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "pane-side")))
#         return True
#     except TimeoutException:
#         return False

# def wait_for_login(wait: WebDriverWait):
#     print(f"{ts()}  · Opening WhatsApp Web… Scan the QR if prompted.")
#     d = wait._driver
#     d.get("https://web.whatsapp.com/")
#     WebDriverWait(d, GLOBAL_WAIT_S).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
#     accept_overlays(d)
#     if not wait_for_home(wait):
#         while True:
#             try:
#                 lst = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
#                 if lst.is_displayed():
#                     break
#             except Exception:
#                 pass
#             time.sleep(0.8)
#     print(f"{ts()}  · Logged in, chat list visible.")
#     snooze(*PAUSE_AFTER_PAGE_LOAD)

# # ───────── Lexical multiline insertion helpers ─────────
# def _editor_text_len(d: webdriver.Chrome, el) -> int:
#     try:
#         return int(d.execute_script("return (arguments[0].innerText||'').trim().length;", el) or 0)
#     except Exception:
#         return 0

# def js_insert_multiline_lexical(d: webdriver.Chrome, el, text: str) -> bool:
#     """
#     Insert text preserving line-breaks using Lexical's insertLineBreak (Shift+Enter).
#     """
#     script = r"""
# const el = arguments[0];
# const txt = String(arguments[1] ?? "").replace(/\r\n/g, "\n");
# el.focus();

# // clear
# try { document.execCommand('selectAll', false, null); } catch (_) {}
# try { document.execCommand('delete', false, null); } catch (_) {}

# const dispatchLB = () => {
#   el.dispatchEvent(new InputEvent('beforeinput', {inputType:'insertLineBreak', bubbles:true, composed:true}));
#   el.dispatchEvent(new InputEvent('input',        {inputType:'insertLineBreak', bubbles:true, composed:true}));
# };

# const lines = txt.split("\n");
# for (let i = 0; i < lines.length; i++) {
#   const ln = lines[i];
#   if (ln.length > 0) {
#     try { document.execCommand('insertText', false, ln); }
#     catch (_) {
#       const n = document.createTextNode(ln);
#       const sel = window.getSelection();
#       const range = sel.rangeCount ? sel.getRangeAt(0) : (function(){
#         const r = document.createRange(); r.selectNodeContents(el); r.collapse(false); return r;
#       })();
#       range.insertNode(n);
#       range.setStartAfter(n); range.setEndAfter(n); sel.removeAllRanges(); sel.addRange(range);
#     }
#   }
#   if (i < lines.length - 1) dispatchLB();
# }
# """
#     try:
#         d.execute_script(script, el, text)
#     except Exception:
#         return False
#     time.sleep(0.12)
#     return _editor_text_len(d, el) > 0

# def set_overlay_caption_text(d: webdriver.Chrome, el, txt: str) -> bool:
#     if js_insert_multiline_lexical(d, el, txt):
#         return True
#     if PYPERCLIP_OK:
#         try:
#             pyperclip.copy(txt)
#             el.click(); time.sleep(0.05)
#             el.send_keys(Keys.CONTROL, 'v')
#             time.sleep(0.15)
#             if _editor_text_len(d, el) > 0:
#                 return True
#         except Exception:
#             pass
#     safe = strip_non_bmp(txt)
#     try:
#         el.click(); time.sleep(0.05); el.send_keys(safe)
#     except Exception:
#         pass
#     time.sleep(0.12)
#     return _editor_text_len(d, el) > 0

# # ───────── Media attach / overlay ─────────
# def open_attach_menu_and_get_media_input(wait: WebDriverWait):
#     d = wait._driver
#     try:
#         attach_btn = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
#             (By.XPATH, "//div[@id='main']//footer//*[@role='button' and contains(@aria-label,'Attach')]")))
#     except Exception:
#         attach_btn = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
#             (By.XPATH, "//div[@id='main']//footer//*[self::button or self::div][@role='button'][.//*[@data-icon='plus-rounded'] or contains(@aria-label,'Attach')]")))
#     try:
#         d.execute_script("arguments[0].click();", attach_btn)
#     except Exception:
#         try:
#             attach_btn.click()
#         except Exception:
#             ActionChains(d).move_to_element(attach_btn).click(attach_btn).perform()
#     snooze(*PAUSE_AFTER_MEDIA_PICK)

#     inputs = d.find_elements(By.XPATH, "//input[@type='file' and contains(@accept,'image')]")
#     target = inputs[0] if inputs else None
#     if not target:
#         raise RuntimeError("Could not find file input for Photos & videos.")
#     try:
#         d.execute_script("""
#             arguments[0].style.display='block';
#             arguments[0].style.visibility='visible';
#             arguments[0].style.opacity=1;
#             arguments[0].style.height='2px';
#             arguments[0].style.width='2px';
#         """, target)
#     except Exception:
#         pass
#     return target

# def wait_for_media_preview(wait: WebDriverWait, timeout: int = 30) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//button[@aria-label='Close' or @title='Close']")))
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//*[@aria-label='Add file']")))
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//*[contains(@class,'lexical-rich-text-input')]")))
#         return True
#     except TimeoutException:
#         return False

# def _find_overlay_caption_box(d: webdriver.Chrome, timeout: int = 30):
#     try:
#         WebDriverWait(d, timeout).until(
#             EC.presence_of_element_located((By.XPATH, "//button[@aria-label='Close' or @title='Close']")))
#         WebDriverWait(d, timeout).until(
#             EC.presence_of_element_located((By.XPATH, "//*[@aria-label='Add file']")))
#     except TimeoutException:
#         return None

#     xp = ("(//*[@aria-label='Add file']"
#           "/ancestor::*[contains(@class,'x1c4vz4f')][1]"
#           "/preceding::div[contains(@class,'lexical-rich-text-input')]"
#           "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true'])[1]")

#     try:
#         box = WebDriverWait(d, timeout).until(EC.presence_of_element_located((By.XPATH, xp)))
#         WebDriverWait(d, timeout).until(EC.visibility_of(box))
#         return box
#     except TimeoutException:
#         try:
#             box = WebDriverWait(d, 8).until(EC.presence_of_element_located((
#                 By.XPATH,
#                 "(//div[contains(@class,'lexical-rich-text-input')]"
#                 "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true'"
#                 " and not(ancestor::footer[@id='main'])])[last()]"
#             )))
#             WebDriverWait(d, 8).until(EC.visibility_of(box))
#             return box
#         except TimeoutException:
#             return None

# def caption_and_send_media(wait: WebDriverWait, caption_text: str) -> bool:
#     d = wait._driver
#     if not wait_for_media_preview(wait, timeout=35):
#         print(f"{ts()}  · ERROR: media preview did not appear.")
#         return False

#     box = _find_overlay_caption_box(d, timeout=30)
#     if box is None:
#         print(f"{ts()}  · ERROR: could not locate the caption field (overlay).")
#         return False

#     if caption_text:
#         try:
#             d.execute_script("arguments[0].scrollIntoView({block:'center'});", box)
#         except Exception:
#             pass
#         try:
#             box.click()
#         except Exception:
#             d.execute_script("arguments[0].focus();", box)
#         snooze(*PAUSE_AFTER_CAPTION_FOCUS)

#         ok = set_overlay_caption_text(d, box, caption_text)
#         if not ok:
#             print(f"{ts()}  · WARN: caption editor did not receive text; will send image without caption.")
#         snooze(*PAUSE_AFTER_CAPTION_SET)

#     if DRY_RUN:
#         print(f"{ts()}  · DRY_RUN: media prepared (closing preview without sending).")
#         try:
#             close_btn = d.find_element(By.XPATH, "//button[@aria-label='Close' or @title='Close']")
#             d.execute_script("arguments[0].click();", close_btn)
#         except Exception:
#             pass
#         return True

#     snooze(*PAUSE_BEFORE_SEND)
#     try:
#         send_btn_xp = ("(//*[@aria-label='Add file']"
#                        "/ancestor::*[contains(@class,'x1c4vz4f')][1]"
#                        "/following::div[@role='button' and (@aria-label='Send' or @title='Send')])[1]")
#         send_btn = WebDriverWait(d, 20).until(EC.element_to_be_clickable((By.XPATH, send_btn_xp)))
#         try:
#             d.execute_script("arguments[0].click();", send_btn)
#         except Exception:
#             send_btn.click()
#     except Exception:
#         try:
#             box.send_keys(Keys.ENTER)
#         except Exception:
#             return False

#     snooze(*PAUSE_AFTER_SEND)
#     return True

# def attach_media_and_optionally_caption(wait: WebDriverWait, file_paths: List[str], caption: Optional[str]) -> bool:
#     d = wait._driver
#     valid = [p for p in file_paths if p and os.path.isfile(p)]
#     if not valid:
#         print(f"{ts()}  · WARN: No valid media files found to attach.")
#         return False
#     try:
#         input_el = open_attach_menu_and_get_media_input(wait)
#         input_el.send_keys("\n".join(valid))
#         if not wait_for_media_preview(wait, timeout=45):
#             print(f"{ts()}  · ERROR: media preview did not appear.")
#             return False
#         snooze(*PAUSE_AFTER_MEDIA_PICK)
#         cap = caption if (caption and SEND_TEXT_AS_CAPTION) else ""
#         return caption_and_send_media(wait, cap)
#     except Exception as e:
#         print(f"{ts()}  · ERROR during media attach: {e}")
#         return False

# # ───────── DM open/send ─────────
# def open_dm_via_deeplink(wait: WebDriverWait, msisdn_plus: str) -> None:
#     d = wait._driver; phone = strip_plus(msisdn_plus)
#     d.get(f"https://web.whatsapp.com/send?phone={phone}")
#     snooze(*PAUSE_AFTER_DM_OPEN)

# def wait_for_right_pane(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.ID, "main")))
#         WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")))
#         snooze(*PAUSE_AFTER_DM_READY)
#         return True
#     except Exception:
#         return False

# def type_and_send_text_only(wait: WebDriverWait, text: str) -> bool:
#     d = wait._driver
#     try:
#         box = WebDriverWait(d, 25).until(EC.presence_of_element_located(
#             (By.XPATH, "//div[@id='main']//footer//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true']")))
#         WebDriverWait(d, 10).until(EC.visibility_of(box))
#         box.click()
#         snooze(0.2, 0.4)
#         ok = js_insert_multiline_lexical(d, box, text)
#         if not ok and PYPERCLIP_OK:
#             try:
#                 pyperclip.copy(text)
#                 box.send_keys(Keys.CONTROL, 'v')
#                 time.sleep(0.15)
#             except Exception:
#                 pass
#         snooze(*PAUSE_BEFORE_SEND)
#         try:
#             send_btn = WebDriverWait(d, SEND_CLICK_WAIT_S).until(EC.element_to_be_clickable(
#                 (By.XPATH, "//div[@id='main']//footer//*[@role='button' and @aria-label='Send']")))
#             d.execute_script("arguments[0].click();", send_btn)
#         except Exception:
#             box.send_keys(Keys.ENTER)
#         snooze(*PAUSE_AFTER_SEND)
#         return True
#     except Exception as e:
#         print(f"{ts()}  · DEBUG text send exception → {e}")
#         return False

# def send_to_number(wait: WebDriverWait, target: str, msg_counter: Dict[str,int]) -> Tuple[bool, str]:
#     backoff = 3.0
#     for attempt in range(1, 3 + 1):
#         try:
#             print(f"{ts()}  · Opening DM for {target} (attempt {attempt}/3)…")
#             open_dm_via_deeplink(wait, target)
#             if not wait_for_right_pane(wait):
#                 note = "not on WhatsApp / DM failed"
#                 print(f"{ts()}  · {note}.")
#                 return False, note
#             print(f"{ts()}  · DM ready with {target}. Sending…")
#             if ATTACH_IMAGE:
#                 ok = attach_media_and_optionally_caption(wait, MEDIA_FILES, MESSAGE_TEXT if SEND_TEXT_AS_CAPTION else "")
#             else:
#                 ok = type_and_send_text_only(wait, MESSAGE_TEXT)
#             if ok:
#                 print(f"{ts()}  · {'DRY_RUN' if DRY_RUN else 'SENT'} to {target} ✅")
#                 msg_counter["count"] += 1
#                 # Micro-breaks
#                 if msg_counter["count"] >= msg_counter["next_break_at"]:
#                     dur = random.uniform(*MICRO_BREAK_SECONDS)
#                     print(f"{ts()}  · Micro break ~{int(dur)}s…")
#                     time.sleep(dur)
#                     msg_counter["count"] = 0
#                     msg_counter["next_break_at"] = random.randint(*MICRO_BREAK_EVERY_RANGE)
#                 return True, ""
#             else:
#                 raise RuntimeError("send failed")
#         except Exception as e:
#             note = f"send error: {e}"
#             print(f"{ts()}  · {note}")
#             if attempt < 3:
#                 sleep_for = backoff + random.uniform(0.5, 1.5)
#                 print(f"{ts()}  · Retrying in ~{int(sleep_for)}s…")
#                 time.sleep(sleep_for)
#                 backoff *= 2
#             else:
#                 return False, note

# # ───────── Excel helpers ─────────
# def read_numbers_from_excel_column(path: str,
#                                    sheet_name: Optional[str],
#                                    col_index_1b: int,
#                                    start_row: int,
#                                    max_rows: Optional[int]) -> List[Dict[str, str]]:
#     if not OPENPYXL_OK:
#         raise RuntimeError("openpyxl is required to read Excel files.")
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

# def write_sent_flag_and_date(path: str,
#                              sheet_name: Optional[str],
#                              row_1b: int,
#                              num_col_1b: int,
#                              flag_col_offset: int,
#                              date_col_offset: int):
#     """Writes 1 and IST datetime into columns next to the number column (e.g., C & D)."""
#     from openpyxl import load_workbook
#     wb = load_workbook(path)
#     ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

#     flag_col = num_col_1b + flag_col_offset
#     date_col = num_col_1b + date_col_offset

#     if ws.cell(1, flag_col).value in (None, ""):
#         ws.cell(1, flag_col).value = "Sent"
#     if ws.cell(1, date_col).value in (None, ""):
#         ws.cell(1, date_col).value = "SentAt (IST)"

#     ws.cell(row_1b, flag_col).value = 1
#     cell_dt = ws.cell(row_1b, date_col)
#     cell_dt.value = now_ist_naive()  # <-- naive IST for Excel compatibility
#     try:
#         cell_dt.number_format = "yyyy-mm-dd hh:mm"
#     except Exception:
#         pass

#     tmp = path + ".tmp"
#     wb.save(tmp)
#     wb.close()
#     os.replace(tmp, path)

# # ───────── Main flow ─────────
# def main():
#     driver = make_driver()
#     wait = WebDriverWait(driver, GLOBAL_WAIT_S)
#     sent_numbers, meta = load_existing_checkpoint(OUTPUT_XLSX)

#     try:
#         wait_for_login(wait)

#         if IS_TEST:
#             targets = [canonicalize_indian_number(TEST_NUMBER)] if canonicalize_indian_number(TEST_NUMBER) else []
#             if not targets:
#                 print(f"{ts()}  · TEST_NUMBER invalid.")
#                 return
#             msg_counter = {"count": 0, "next_break_at": random.randint(*MICRO_BREAK_EVERY_RANGE)}
#             for target in targets[:1]:
#                 ok, note = send_to_number(wait, target, msg_counter)
#                 preview = MESSAGE_TEXT if not ATTACH_IMAGE else f"[MEDIA]{' + caption' if SEND_TEXT_AS_CAPTION else ''}"
#                 if ok:
#                     status = "DRY_RUN" if DRY_RUN else "SENT"
#                     append_row(OUTPUT_XLSX, target, status, preview, "IS_TEST", meta)
#                 else:
#                     status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
#                     append_row(OUTPUT_XLSX, target, status, preview, f"IS_TEST: {note}", meta)
#             print(f"{ts()}  · Test mode done.")
#             return

#         # Normal: read Excel and DM each directly
#         if not OPENPYXL_OK:
#             raise RuntimeError("openpyxl is required. Please install it.")

#         excel_items_all = read_numbers_from_excel_column(
#             EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, EXCEL_MAX_ROWS
#         )
#         print(f"{ts()}  · Excel yielded {len(excel_items_all)} unique numbers.")

#         # NEW: optionally start after a specific number found in Excel
#         trimmed_items = excel_items_all
#         if START_AFTER_NUMBER:
#             start_can = canonicalize_indian_number(START_AFTER_NUMBER)
#             if not start_can:
#                 print(f"{ts()}  · START_AFTER_NUMBER invalid format → '{START_AFTER_NUMBER}'. Starting from beginning.")
#             else:
#                 idx = next((i for i, it in enumerate(excel_items_all) if it["canon"] == start_can), -1)
#                 if idx >= 0:
#                     after_row = excel_items_all[idx]["row_1b"]
#                     print(f"{ts()}  · Found START_AFTER_NUMBER {start_can} at Excel row {after_row}. "
#                           f"Starting from next entry (index {idx+1}).")
#                     trimmed_items = excel_items_all[idx+1:]
#                 else:
#                     print(f"{ts()}  · START_AFTER_NUMBER {start_can} not found in Excel list. Starting from beginning.")

#         # Filter out ones already logged as SENT in our log workbook
#         excel_items = [it for it in trimmed_items if it["canon"] not in sent_numbers]
#         if not excel_items:
#             print(f"{ts()}  · Nothing to do: no pending numbers after start position.")
#             return

#         msg_counter = {"count": 0, "next_break_at": random.randint(*MICRO_BREAK_EVERY_RANGE)}

#         for it in excel_items:
#             target = it["canon"]
#             ok, note = send_to_number(wait, target, msg_counter)
#             preview = MESSAGE_TEXT if not ATTACH_IMAGE else f"[MEDIA]{' + caption' if SEND_TEXT_AS_CAPTION else ''}"
#             if ok:
#                 status = "DRY_RUN" if DRY_RUN else "SENT"
#                 append_row(OUTPUT_XLSX, target, status, preview, "", meta)
#                 if not DRY_RUN:
#                     try:
#                         write_sent_flag_and_date(
#                             EXCEL_PATH, EXCEL_SHEET_NAME,
#                             it["row_1b"], EXCEL_COLUMN_INDEX_1BASED,
#                             SENT_FLAG_COL_OFFSET_FROM_NUM, SENT_DATE_COL_OFFSET_FROM_NUM
#                         )
#                     except Exception as e:
#                         print(f"{ts()}  · WARN: Excel write-back failed for row {it['row_1b']}: {e}")
#             else:
#                 status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
#                 append_row(OUTPUT_XLSX, target, status, preview, note, meta)

#             # Gentle pause between recipients
#             snooze(*PAUSE_BETWEEN_NUMBERS)

#         print(f"{ts()}  · Done.")

#     except KeyboardInterrupt:
#         print(f"\n{ts()}  · Interrupted by user.")
#     except Exception as e:
#         print(f"{ts()}  · Fatal error: {e}")
#         traceback.print_exc()
#     finally:
#         try:
#             driver.quit()
#         except Exception:
#             pass

# if __name__ == "__main__":
#     main()





# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# """
# WhatsApp Web → Excel numbers (col B) → DM each via deeplink
# - Sends image + caption (emoji-safe), preserving line breaks & blank lines
# - Test mode: DM only TEST_NUMBER
# - Write-back to Excel: 'Sent' = 1 and 'SentAt (IST)' timestamp (columns C & D if numbers are in B)
# - No group navigation; everything is direct deeplink
# - Human-like pacing with random delays + micro breaks

# NEW:
# - START_AFTER_NUMBER: if provided, locate this number in Excel (canonical match) and
#   start sending from the NEXT row onward. If empty/None → start from beginning.
# - AUTO-RESUME: reads Excel col C (Sent flag). Skips rows where C == 1.
#   If all rows have C == 1, exits with an "exhausted" message.

# BACKGROUND/STAY-MINIMIZED:
# - KEEP_OFFSCREEN keeps Chrome minimized & parked off-screen so it never pops in front,
#   even when navigating to deeplinks.
# """

# import os, time, random, re, traceback, json
# from datetime import datetime, timedelta, timezone
# from typing import List, Tuple, Dict, Optional

# from selenium import webdriver
# from selenium.common.exceptions import TimeoutException
# from selenium.webdriver import ActionChains
# from selenium.webdriver.common.by import By
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.chrome.service import Service as ChromeService
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from webdriver_manager.chrome import ChromeDriverManager

# # ───────── USER CONFIG ─────────
# EXCEL_PATH                  = "/home/ghtyghty/Documents/automation/whatsapp/hackEDCode 2.0 ( 26th - 27th April ).xlsx"
# EXCEL_SHEET_NAME            = None     # None → first sheet
# EXCEL_COLUMN_INDEX_1BASED   = 2        # numbers in column B
# EXCEL_START_ROW             = 2        # skip header
# EXCEL_MAX_ROWS              = None     # None → all

# # Start control: leave empty/None to start from the beginning.
# START_AFTER_NUMBER          = ""       # e.g. "+919876543210" or "9876543210" or "00919876543210"

# # Write-back columns (relative to numbers column)
# SENT_FLAG_COL_OFFSET_FROM_NUM = 1      # col C if numbers in B
# SENT_DATE_COL_OFFSET_FROM_NUM = 2      # col D if numbers in B

# IS_TEST                     = False
# TEST_NUMBER                 = "+918009726785"

# DRY_RUN                     = False
# HEADLESS                    = False

# # Keep Chrome minimized & off-screen to avoid popping over your work
# KEEP_OFFSCREEN              = True
# OFFSCREEN_RECT              = {"x": 20000, "y": 20000, "w": 1, "h": 1}
# PROFILE_DIR                 = os.environ.get("WA_PROFILE_DIR", "/tmp/selenium-wa-profile")

# MESSAGE_TEXT = (
#     "🌸✨Celebrate your college events this festive season—add joy & colours with Printila’s customized products ✨🌸\n"
#     "\n\n"
#     "What we offer:\n"
#     "• Custom T-shirts & Hoodies\n"
#     "• ID Cards & Lanyards\n"
#     "• Festive & Corporate Gift Hampers 🎁\n"
#     "• Onboarding / Client Merch Kits\n"
#     "\n"
#     "✅ In-house manufacturing\n"
#     "✅ Competitive pricing + Pan-India delivery 🚚\n"
#     "\n\n"
#     "Would you like to see our Navratri–Diwali gifting catalog? 🌟\n"
#     "\n"
#     "📞 +91 9717939643 | 📧 praveen@printila.in"
# )
# # Media attach
# ATTACH_IMAGE         = True
# SEND_TEXT_AS_CAPTION = True
# MEDIA_FILES          = [
#     "/home/ghtyghty/Documents/notepad-2025.jpg"
# ]

# # Selenium / waits
# GLOBAL_WAIT_S        = 30
# HOME_WAIT            = 60
# DM_READY_TIMEOUT_1   = 35
# DM_READY_TIMEOUT_2   = 55
# SEND_CLICK_WAIT_S    = 20

# # ───────── Pacing (tweak freely) ─────────
# def snooze(lo, hi): time.sleep(random.uniform(lo, hi))

# PAUSE_AFTER_PAGE_LOAD      = (1.5, 2.5)
# PAUSE_AFTER_DM_OPEN        = (2.0, 3.0)
# PAUSE_AFTER_DM_READY       = (1.0, 1.8)
# PAUSE_AFTER_MEDIA_PICK     = (1.0, 1.8)
# PAUSE_AFTER_CAPTION_FOCUS  = (0.4, 0.8)
# PAUSE_AFTER_CAPTION_SET    = (0.8, 1.2)
# PAUSE_BEFORE_SEND          = (1.0, 1.6)
# PAUSE_AFTER_SEND           = (2.0, 3.0)
# PAUSE_BETWEEN_NUMBERS      = (7.0, 12.0)

# MICRO_BREAK_EVERY_RANGE    = (8, 14)
# MICRO_BREAK_SECONDS        = (30, 60)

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
# IST_TZ = timezone(timedelta(hours=5, minutes=30))
# def ts() -> str: return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
# def now_utc_iso() -> str: return datetime.now(timezone.utc).isoformat()

# def now_ist_naive() -> datetime:
#     return (datetime.utcnow() + timedelta(hours=5, minutes=30)).replace(tzinfo=None)

# CTRL_CHARS = ["\u202a","\u202c","\u200e","\u200f","\u2066","\u2067","\u2068","\u2069"]

# def normalize_plus_text(s: str) -> str:
#     if not s:
#         return ""
#     for ch in CTRL_CHARS:
#         s = s.replace(ch, "")
#     s = s.replace("\u00A0", " ")
#     s = re.sub(r"\s+", "", s)
#     return s.strip()

# def to_normal_form(s: str) -> str:
#     s = normalize_plus_text((s or "").strip())
#     s = re.sub(r"[^\d+]", "", s)
#     return s

# def strip_plus(s: str) -> str:
#     return s[1:] if s.startswith("+") else s

# def strip_non_bmp(s: str) -> str:
#     return "".join(ch if ord(ch) <= 0xFFFF else " " for ch in s)

# def canonicalize_indian_number(raw: str) -> Optional[str]:
#     n = to_normal_form(raw or "")
#     if n.startswith("0091") and len(n) == 14 and re.fullmatch(r"0091[6-9]\d{9}", n):
#         return "+91" + n[4:]
#     if n.startswith("+91") and len(n) == 13 and re.fullmatch(r"\+91[6-9]\d{9}", n):
#         return n
#     if n.startswith("91") and len(n) == 12 and re.fullmatch(r"91[6-9]\d{9}", n):
#         return "+91" + n[2:]
#     if n.startswith("0") and len(n) == 11:
#         n = n[1:]
#     if len(n) == 10 and re.fullmatch(r"[6-9]\d{9}", n):
#         return "+91" + n
#     return None

# def find_indian_numbers_in_text(text: str) -> List[str]:
#     if not text:
#         return []
#     text = text.replace("\u00A0", " ")
#     pat = re.compile(r"(?<!\d)(?:\+?91|0091|0)?[6-9]\d{9}(?!\d)")
#     out, seen = [], set()
#     for m in pat.finditer(text):
#         can = canonicalize_indian_number(m.group())
#         if can and can not in seen:
#             seen.add(can)
#             out.append(can)
#     return out

# def default_meta():
#     return {"last_saved": now_utc_iso(), "last_number": None,
#             "totals": {"sent":0,"skipped":0,"errors":0}}

# def load_existing_checkpoint(filename_xlsx: str) -> Tuple[set, dict]:
#     """Optional secondary resume using our own log workbook (if present)."""
#     sent, meta = set(), default_meta()
#     if os.path.exists(META_JSON):
#         try:
#             with open(META_JSON, "r", encoding="utf-8") as f:
#                 meta.update(json.load(f))
#         except Exception:
#             pass
#     if OPENPYXL_OK and os.path.exists(filename_xlsx):
#         try:
#             from openpyxl import load_workbook
#             wb = load_workbook(filename_xlsx)
#             if "SENT" in wb.sheetnames:
#                 ws = wb["SENT"]
#                 for r in ws.iter_rows(min_row=2, values_only=True):
#                     num = (r[0] or "").strip()
#                     status = (r[1] or "").strip()
#                     if num and status.upper() == "SENT":
#                         sent.add(num)
#             wb.close()
#         except Exception:
#             pass
#     elif os.path.exists(OUTPUT_CSV):
#         import csv
#         try:
#             with open(OUTPUT_CSV, "r", encoding="utf-8", newline="") as f:
#                 for r in csv.DictReader(f):
#                     num = (r.get("Number") or "").strip()
#                     if num and (r.get("Status") or "").upper() == "SENT":
#                         sent.add(num)
#         except Exception:
#             pass
#     return sent, meta

# def _save_meta(meta: dict):
#     try:
#         with open(META_JSON, "w", encoding="utf-8") as f:
#             json.dump(meta, f, ensure_ascii=False, indent=2)
#     except Exception:
#         pass

# def append_row(filename_xlsx: str, number: str, status: str, preview: str, note: str, meta: dict):
#     meta["last_saved"] = now_utc_iso()
#     meta["last_number"] = number
#     _save_meta(meta)
#     if OPENPYXL_OK:
#         from openpyxl import Workbook, load_workbook
#         if os.path.exists(filename_xlsx):
#             wb = load_workbook(filename_xlsx)
#         else:
#             wb = Workbook()
#             wb.remove(wb.active)
#             ws0 = wb.create_sheet("SENT")
#             ws0.append(["Number","Status","LastAttemptISO","MessagePreview","Note"])
#         ws = wb["SENT"] if "SENT" in wb.sheetnames else wb.create_sheet("SENT")
#         ws.append([number, status, meta["last_saved"], (preview or "")[:200], note])
#         tmp = filename_xlsx + ".tmp"
#         wb.save(tmp)
#         wb.close()
#         os.replace(tmp, filename_xlsx)
#     else:
#         import csv
#         header = ["Number","Status","LastAttemptISO","MessagePreview","Note"]
#         need_header = not os.path.exists(OUTPUT_CSV)
#         with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as f:
#             wr = csv.writer(f)
#             if need_header:
#                 wr.writerow(header)
#             wr.writerow([number, status, meta["last_saved"], (preview or "")[:200], note])

# # ───────── Selenium plumbing ─────────
# def keep_offscreen(d: webdriver.Chrome):
#     """Minimize + move off-screen so Chrome never pops over your active apps."""
#     if not KEEP_OFFSCREEN:
#         return
#     try:
#         d.minimize_window()
#         time.sleep(0.05)
#     except Exception:
#         pass
#     try:
#         d.set_window_rect(OFFSCREEN_RECT["x"], OFFSCREEN_RECT["y"], OFFSCREEN_RECT["w"], OFFSCREEN_RECT["h"])
#     except Exception:
#         try:
#             d.set_window_size(1, 1)
#         except Exception:
#             pass

# def make_driver() -> webdriver.Chrome:
#     opts = Options()
#     if HEADLESS:
#         opts.add_argument("--headless=new")
#     # Performance/occlusion flags to keep running fine when minimized/hidden
#     opts.add_argument("--disable-background-timer-throttling")
#     opts.add_argument("--disable-renderer-backgrounding")
#     opts.add_argument("--disable-backgrounding-occluded-windows")
#     opts.add_argument("--disable-notifications")
#     opts.add_argument("--no-first-run")
#     opts.add_argument("--no-default-browser-check")
#     opts.add_argument("--mute-audio")
#     opts.add_argument(f"--user-data-dir={PROFILE_DIR}")
#     # Start minimized & parked off-screen
#     if KEEP_OFFSCREEN and not HEADLESS:
#         opts.add_argument("--start-minimized")
#         opts.add_argument(f"--window-position={OFFSCREEN_RECT['x']},{OFFSCREEN_RECT['y']}")
#         opts.add_argument("--window-size=1,1")
#     # Sandbox/shm
#     opts.add_argument("--no-sandbox")
#     opts.add_argument("--disable-dev-shm-usage")

#     service = ChromeService(ChromeDriverManager().install())
#     driver = webdriver.Chrome(service=service, options=opts)
#     try:
#         driver.set_window_size(1366, 900)
#     except Exception:
#         pass
#     keep_offscreen(driver)
#     return driver

# def accept_overlays(driver: webdriver.Chrome):
#     for xp in [
#         "//button[contains(.,'Accept')]",
#         "//button[contains(.,'Allow all')]",
#         "//button[contains(.,'Got it')]",
#         "//button[contains(.,'OK')]",
#     ]:
#         try:
#             WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xp))).click()
#             snooze(0.2, 0.5)
#         except Exception:
#             pass

# def wait_for_home(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "side")))
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "pane-side")))
#         return True
#     except TimeoutException:
#         return False

# def wait_for_login(wait: WebDriverWait):
#     print(f"{ts()}  · Opening WhatsApp Web… Scan the QR if prompted.")
#     d = wait._driver
#     d.get("https://web.whatsapp.com/")
#     keep_offscreen(d)  # ensure we stay hidden/minimized after navigation
#     WebDriverWait(d, GLOBAL_WAIT_S).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
#     accept_overlays(d)
#     if not wait_for_home(wait):
#         while True:
#             try:
#                 lst = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
#                 if lst.is_displayed():
#                     break
#             except Exception:
#                 pass
#             time.sleep(0.8)
#     print(f"{ts()}  · Logged in, chat list visible.")
#     snooze(*PAUSE_AFTER_PAGE_LOAD)

# # ───────── Lexical multiline insertion helpers ─────────
# def _editor_text_len(d: webdriver.Chrome, el) -> int:
#     try:
#         return int(d.execute_script("return (arguments[0].innerText||'').trim().length;", el) or 0)
#     except Exception:
#         return 0

# def js_insert_multiline_lexical(d: webdriver.Chrome, el, text: str) -> bool:
#     script = r"""
# const el = arguments[0];
# const txt = String(arguments[1] ?? "").replace(/\r\n/g, "\n");
# el.focus();
# try { document.execCommand('selectAll', false, null); } catch (_) {}
# try { document.execCommand('delete', false, null); } catch (_) {}
# const dispatchLB = () => {
#   el.dispatchEvent(new InputEvent('beforeinput', {inputType:'insertLineBreak', bubbles:true, composed:true}));
#   el.dispatchEvent(new InputEvent('input',        {inputType:'insertLineBreak', bubbles:true, composed:true}));
# };
# const lines = txt.split("\n");
# for (let i = 0; i < lines.length; i++) {
#   const ln = lines[i];
#   if (ln.length > 0) {
#     try { document.execCommand('insertText', false, ln); }
#     catch (_) {
#       const n = document.createTextNode(ln);
#       const sel = window.getSelection();
#       const range = sel.rangeCount ? sel.getRangeAt(0) : (function(){
#         const r = document.createRange(); r.selectNodeContents(el); r.collapse(false); return r;
#       })();
#       range.insertNode(n);
#       range.setStartAfter(n); range.setEndAfter(n); sel.removeAllRanges(); sel.addRange(range);
#     }
#   }
#   if (i < lines.length - 1) dispatchLB();
# }
# """
#     try:
#         d.execute_script(script, el, text)
#     except Exception:
#         return False
#     time.sleep(0.12)
#     return _editor_text_len(d, el) > 0

# def set_overlay_caption_text(d: webdriver.Chrome, el, txt: str) -> bool:
#     if js_insert_multiline_lexical(d, el, txt):
#         return True
#     if PYPERCLIP_OK:
#         try:
#             pyperclip.copy(txt)
#             el.click(); time.sleep(0.05)
#             el.send_keys(Keys.CONTROL, 'v')
#             time.sleep(0.15)
#             if _editor_text_len(d, el) > 0:
#                 return True
#         except Exception:
#             pass
#     safe = strip_non_bmp(txt)
#     try:
#         el.click(); time.sleep(0.05); el.send_keys(safe)
#     except Exception:
#         pass
#     time.sleep(0.12)
#     return _editor_text_len(d, el) > 0

# # ───────── Media attach / overlay ─────────
# def open_attach_menu_and_get_media_input(wait: WebDriverWait):
#     d = wait._driver
#     try:
#         attach_btn = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
#             (By.XPATH, "//div[@id='main']//footer//*[@role='button' and contains(@aria-label,'Attach')]")))
#     except Exception:
#         attach_btn = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
#             (By.XPATH, "//div[@id='main']//footer//*[self::button or self::div][@role='button'][.//*[@data-icon='plus-rounded'] or contains(@aria-label,'Attach')]")))
#     try:
#         d.execute_script("arguments[0].click();", attach_btn)
#     except Exception:
#         try:
#             attach_btn.click()
#         except Exception:
#             ActionChains(d).move_to_element(attach_btn).click(attach_btn).perform()
#     snooze(*PAUSE_AFTER_MEDIA_PICK)

#     inputs = d.find_elements(By.XPATH, "//input[@type='file' and contains(@accept,'image')]")
#     target = inputs[0] if inputs else None
#     if not target:
#         raise RuntimeError("Could not find file input for Photos & videos.")
#     try:
#         d.execute_script("""
#             arguments[0].style.display='block';
#             arguments[0].style.visibility='visible';
#             arguments[0].style.opacity=1;
#             arguments[0].style.height='2px';
#             arguments[0].style.width='2px';
#         """, target)
#     except Exception:
#         pass
#     return target

# def wait_for_media_preview(wait: WebDriverWait, timeout: int = 30) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//button[@aria-label='Close' or @title='Close']")))
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//*[@aria-label='Add file']")))
#         WebDriverWait(d, timeout).until(EC.presence_of_element_located(
#             (By.XPATH, "//*[contains(@class,'lexical-rich-text-input')]")))
#         return True
#     except TimeoutException:
#         return False

# def _find_overlay_caption_box(d: webdriver.Chrome, timeout: int = 30):
#     try:
#         WebDriverWait(d, timeout).until(
#             EC.presence_of_element_located((By.XPATH, "//button[@aria-label='Close' or @title='Close']")))
#         WebDriverWait(d, timeout).until(
#             EC.presence_of_element_located((By.XPATH, "//*[@aria-label='Add file']")))
#     except TimeoutException:
#         return None

#     xp = ("(//*[@aria-label='Add file']"
#           "/ancestor::*[contains(@class,'x1c4vz4f')][1]"
#           "/preceding::div[contains(@class,'lexical-rich-text-input')]"
#           "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true'])[1]")

#     try:
#         box = WebDriverWait(d, timeout).until(EC.presence_of_element_located((By.XPATH, xp)))
#         WebDriverWait(d, timeout).until(EC.visibility_of(box))
#         return box
#     except TimeoutException:
#         try:
#             box = WebDriverWait(d, 8).until(EC.presence_of_element_located((
#                 By.XPATH,
#                 "(//div[contains(@class,'lexical-rich-text-input')]"
#                 "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true'"
#                 " and not(ancestor::footer[@id='main'])])[last()]"
#             )))
#             WebDriverWait(d, 8).until(EC.visibility_of(box))
#             return box
#         except TimeoutException:
#             return None

# def caption_and_send_media(wait: WebDriverWait, caption_text: str) -> bool:
#     d = wait._driver
#     if not wait_for_media_preview(wait, timeout=35):
#         print(f"{ts()}  · ERROR: media preview did not appear.")
#         return False

#     box = _find_overlay_caption_box(d, timeout=30)
#     if box is None:
#         print(f"{ts()}  · ERROR: could not locate the caption field (overlay).")
#         return False

#     if caption_text:
#         try:
#             d.execute_script("arguments[0].scrollIntoView({block:'center'});", box)
#         except Exception:
#             pass
#         try:
#             box.click()
#         except Exception:
#             d.execute_script("arguments[0].focus();", box)
#         snooze(*PAUSE_AFTER_CAPTION_FOCUS)

#         ok = set_overlay_caption_text(d, box, caption_text)
#         if not ok:
#             print(f"{ts()}  · WARN: caption editor did not receive text; will send image without caption.")
#         snooze(*PAUSE_AFTER_CAPTION_SET)

#     if DRY_RUN:
#         print(f"{ts()}  · DRY_RUN: media prepared (closing preview without sending).")
#         try:
#             close_btn = d.find_element(By.XPATH, "//button[@aria-label='Close' or @title='Close']")
#             d.execute_script("arguments[0].click();", close_btn)
#         except Exception:
#             pass
#         return True

#     snooze(*PAUSE_BEFORE_SEND)
#     try:
#         send_btn_xp = ("(//*[@aria-label='Add file']"
#                        "/ancestor::*[contains(@class,'x1c4vz4f')][1]"
#                        "/following::div[@role='button' and (@aria-label='Send' or @title='Send')])[1]")
#         send_btn = WebDriverWait(d, 20).until(EC.element_to_be_clickable((By.XPATH, send_btn_xp)))
#         try:
#             d.execute_script("arguments[0].click();", send_btn)
#         except Exception:
#             send_btn.click()
#     except Exception:
#         try:
#             box.send_keys(Keys.ENTER)
#         except Exception:
#             return False

#     snooze(*PAUSE_AFTER_SEND)
#     return True

# def attach_media_and_optionally_caption(wait: WebDriverWait, file_paths: List[str], caption: Optional[str]) -> bool:
#     d = wait._driver
#     valid = [p for p in file_paths if p and os.path.isfile(p)]
#     if not valid:
#         print(f"{ts()}  · WARN: No valid media files found to attach.")
#         return False
#     try:
#         input_el = open_attach_menu_and_get_media_input(wait)
#         input_el.send_keys("\n".join(valid))
#         if not wait_for_media_preview(wait, timeout=45):
#             print(f"{ts()}  · ERROR: media preview did not appear.")
#             return False
#         snooze(*PAUSE_AFTER_MEDIA_PICK)
#         cap = caption if (caption and SEND_TEXT_AS_CAPTION) else ""
#         return caption_and_send_media(wait, cap)
#     except Exception as e:
#         print(f"{ts()}  · ERROR during media attach: {e}")
#         return False

# # ───────── DM open/send ─────────
# def open_dm_via_deeplink(wait: WebDriverWait, msisdn_plus: str) -> None:
#     d = wait._driver; phone = strip_plus(msisdn_plus)
#     keep_offscreen(d)                  # ensure minimized before navigation
#     d.get(f"https://web.whatsapp.com/send?phone={phone}")
#     keep_offscreen(d)                  # re-minimize immediately after navigation
#     snooze(*PAUSE_AFTER_DM_OPEN)

# def wait_for_right_pane(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.ID, "main")))
#         WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located(
#             (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")))
#         snooze(*PAUSE_AFTER_DM_READY)
#         return True
#     except Exception:
#         return False

# def type_and_send_text_only(wait: WebDriverWait, text: str) -> bool:
#     d = wait._driver
#     try:
#         box = WebDriverWait(d, 25).until(EC.presence_of_element_located(
#             (By.XPATH, "//div[@id='main']//footer//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true']")))
#         WebDriverWait(d, 10).until(EC.visibility_of(box))
#         box.click()
#         snooze(0.2, 0.4)
#         ok = js_insert_multiline_lexical(d, box, text)
#         if not ok and PYPERCLIP_OK:
#             try:
#                 pyperclip.copy(text)
#                 box.send_keys(Keys.CONTROL, 'v')
#                 time.sleep(0.15)
#             except Exception:
#                 pass
#         snooze(*PAUSE_BEFORE_SEND)
#         try:
#             send_btn = WebDriverWait(d, SEND_CLICK_WAIT_S).until(EC.element_to_be_clickable(
#                 (By.XPATH, "//div[@id='main']//footer//*[@role='button' and @aria-label='Send']")))
#             d.execute_script("arguments[0].click();", send_btn)
#         except Exception:
#             box.send_keys(Keys.ENTER)
#         snooze(*PAUSE_AFTER_SEND)
#         return True
#     except Exception as e:
#         print(f"{ts()}  · DEBUG text send exception → {e}")
#         return False

# def send_to_number(wait: WebDriverWait, target: str, msg_counter: Dict[str,int]) -> Tuple[bool, str]:
#     backoff = 3.0
#     for attempt in range(1, 3 + 1):
#         try:
#             print(f"{ts()}  · Opening DM for {target} (attempt {attempt}/3)…")
#             open_dm_via_deeplink(wait, target)
#             if not wait_for_right_pane(wait):
#                 note = "not on WhatsApp / DM failed"
#                 print(f"{ts()}  · {note}.")
#                 return False, note
#             print(f"{ts()}  · DM ready with {target}. Sending…")
#             if ATTACH_IMAGE:
#                 ok = attach_media_and_optionally_caption(wait, MEDIA_FILES, MESSAGE_TEXT if SEND_TEXT_AS_CAPTION else "")
#             else:
#                 ok = type_and_send_text_only(wait, MESSAGE_TEXT)
#             if ok:
#                 print(f"{ts()}  · {'DRY_RUN' if DRY_RUN else 'SENT'} to {target} ✅")
#                 msg_counter["count"] += 1
#                 if msg_counter["count"] >= msg_counter["next_break_at"]:
#                     dur = random.uniform(*MICRO_BREAK_SECONDS)
#                     print(f"{ts()}  · Micro break ~{int(dur)}s…")
#                     time.sleep(dur)
#                     msg_counter["count"] = 0
#                     msg_counter["next_break_at"] = random.randint(*MICRO_BREAK_EVERY_RANGE)
#                 return True, ""
#             else:
#                 raise RuntimeError("send failed")
#         except Exception as e:
#             note = f"send error: {e}"
#             print(f"{ts()}  · {note}")
#             if attempt < 3:
#                 sleep_for = backoff + random.uniform(0.5, 1.5)
#                 print(f"{ts()}  · Retrying in ~{int(sleep_for)}s…")
#                 time.sleep(sleep_for)
#                 backoff *= 2
#             else:
#                 return False, note

# # ───────── Excel helpers ─────────
# def read_numbers_from_excel_with_flags(path: str,
#                                        sheet_name: Optional[str],
#                                        col_index_1b: int,
#                                        start_row: int,
#                                        max_rows: Optional[int],
#                                        sent_flag_offset: int) -> List[Dict[str, object]]:
#     """
#     Returns list of dicts:
#       { "raw": <orig cell>, "canon": "+91XXXXXXXXXX", "row_1b": <int>, "sent": <bool> }
#     Reads numbers from column `col_index_1b` and Sent flag from (col_index_1b + sent_flag_offset).
#     """
#     if not OPENPYXL_OK:
#         raise RuntimeError("openpyxl is required to read Excel files.")
#     if not os.path.exists(path):
#         raise FileNotFoundError(f"Excel not found: {path}")

#     from openpyxl import load_workbook
#     # Not read_only: we also random-access the Sent flag column
#     wb = load_workbook(path, data_only=True, read_only=False)
#     ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

#     out, seen = [], set()
#     count = 0
#     sent_col = col_index_1b + sent_flag_offset
#     max_row = ws.max_row

#     # Iterate number column; look up Sent from neighbor column
#     for rowno in range(start_row, max_row + 1):
#         val = ws.cell(row=rowno, column=col_index_1b).value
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

#         sent_cell_val = ws.cell(row=rowno, column=sent_col).value
#         sent_flag = False
#         if sent_cell_val is not None:
#             try:
#                 sent_flag = str(sent_cell_val).strip() == "1" or int(sent_cell_val) == 1
#             except Exception:
#                 sent_flag = str(sent_cell_val).strip().lower() in ("y", "yes", "true")
#         out.append({"raw": raw, "canon": can, "row_1b": rowno, "sent": sent_flag})

#         count += 1
#         if max_rows and count >= max_rows:
#             break

#     wb.close()
#     return out

# def write_sent_flag_and_date(path: str,
#                              sheet_name: Optional[str],
#                              row_1b: int,
#                              num_col_1b: int,
#                              flag_col_offset: int,
#                              date_col_offset: int):
#     from openpyxl import load_workbook
#     wb = load_workbook(path)
#     ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

#     flag_col = num_col_1b + flag_col_offset
#     date_col = num_col_1b + date_col_offset

#     if ws.cell(1, flag_col).value in (None, ""):
#         ws.cell(1, flag_col).value = "Sent"
#     if ws.cell(1, date_col).value in (None, ""):
#         ws.cell(1, date_col).value = "SentAt (IST)"

#     ws.cell(row_1b, flag_col).value = 1
#     cell_dt = ws.cell(row_1b, date_col)
#     cell_dt.value = now_ist_naive()
#     try:
#         cell_dt.number_format = "yyyy-mm-dd hh:mm"
#     except Exception:
#         pass

#     tmp = path + ".tmp"
#     wb.save(tmp)
#     wb.close()
#     os.replace(tmp, path)

# # ───────── Logs / checkpoint ─────────
# OUTPUT_XLSX          = "whatsapp_sent_log.xlsx"
# OUTPUT_CSV           = "whatsapp_sent_log.csv"
# META_JSON            = "whatsapp_meta.json"

# # ───────── Main flow ─────────
# def main():
#     driver = make_driver()
#     wait = WebDriverWait(driver, GLOBAL_WAIT_S)
#     sent_numbers_log, meta = load_existing_checkpoint(OUTPUT_XLSX)  # optional extra skip layer

#     try:
#         wait_for_login(wait)

#         if IS_TEST:
#             targets = [canonicalize_indian_number(TEST_NUMBER)] if canonicalize_indian_number(TEST_NUMBER) else []
#             if not targets:
#                 print(f"{ts()}  · TEST_NUMBER invalid.")
#                 return
#             msg_counter = {"count": 0, "next_break_at": random.randint(*MICRO_BREAK_EVERY_RANGE)}
#             for target in targets[:1]:
#                 ok, note = send_to_number(wait, target, msg_counter)
#                 preview = MESSAGE_TEXT if not ATTACH_IMAGE else f"[MEDIA]{' + caption' if SEND_TEXT_AS_CAPTION else ''}"
#                 if ok:
#                     status = "DRY_RUN" if DRY_RUN else "SENT"
#                     append_row(OUTPUT_XLSX, target, status, preview, "IS_TEST", meta)
#                 else:
#                     status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
#                     append_row(OUTPUT_XLSX, target, status, preview, f"IS_TEST: {note}", meta)
#             print(f"{ts()}  · Test mode done.")
#             return

#         if not OPENPYXL_OK:
#             raise RuntimeError("openpyxl is required. Please install it.")

#         # Read Excel with Sent flags (auto-resume)
#         excel_items_all = read_numbers_from_excel_with_flags(
#             EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, EXCEL_MAX_ROWS,
#             SENT_FLAG_COL_OFFSET_FROM_NUM
#         )
#         total = len(excel_items_all)
#         already_sent = sum(1 for it in excel_items_all if it["sent"])
#         print(f"{ts()}  · Excel total rows with numbers: {total} | Already sent (C==1): {already_sent}")

#         if total == 0:
#             print(f"{ts()}  · No numbers found in Excel.")
#             return

#         if already_sent == total:
#             print(f"{ts()}  · All numbers exhausted (column C == 1 for every number). Nothing to do.")
#             return

#         # Build unsent queue
#         unsent_items = [it for it in excel_items_all if not it["sent"]]

#         # Optional: start from a specific number (then continue forward)
#         if START_AFTER_NUMBER:
#             start_can = canonicalize_indian_number(START_AFTER_NUMBER)
#             if not start_can:
#                 print(f"{ts()}  · START_AFTER_NUMBER invalid format → '{START_AFTER_NUMBER}'. Ignoring.")
#             else:
#                 idx = next((i for i, it in enumerate(unsent_items) if it["canon"] == start_can), -1)
#                 if idx >= 0:
#                     after_row = unsent_items[idx]["row_1b"]
#                     print(f"{ts()}  · Found START_AFTER_NUMBER {start_can} among UNSENT at row {after_row}. "
#                           f"Starting from next entry (index {idx+1} of unsent).")
#                     unsent_items = unsent_items[idx+1:]
#                 else:
#                     print(f"{ts()}  · START_AFTER_NUMBER {start_can} not found among UNSENT. Proceeding from first unsent.")

#         # Also skip anything recorded in our optional log workbook
#         if sent_numbers_log:
#             before = len(unsent_items)
#             unsent_items = [it for it in unsent_items if it["canon"] not in sent_numbers_log]
#             after = len(unsent_items)
#             if before != after:
#                 print(f"{ts()}  · Skipped {before-after} numbers based on local log workbook.")

#         if not unsent_items:
#             print(f"{ts()}  · Nothing to do: no pending numbers after filters.")
#             return

#         print(f"{ts()}  · Pending to send now: {len(unsent_items)}")
#         msg_counter = {"count": 0, "next_break_at": random.randint(*MICRO_BREAK_EVERY_RANGE)}

#         for it in unsent_items:
#             target = it["canon"]
#             ok, note = send_to_number(wait, target, msg_counter)
#             preview = MESSAGE_TEXT if not ATTACH_IMAGE else f"[MEDIA]{' + caption' if SEND_TEXT_AS_CAPTION else ''}"
#             if ok:
#                 status = "DRY_RUN" if DRY_RUN else "SENT"
#                 append_row(OUTPUT_XLSX, target, status, preview, "", meta)
#                 if not DRY_RUN:
#                     try:
#                         write_sent_flag_and_date(
#                             EXCEL_PATH, EXCEL_SHEET_NAME,
#                             it["row_1b"], EXCEL_COLUMN_INDEX_1BASED,
#                             SENT_FLAG_COL_OFFSET_FROM_NUM, SENT_DATE_COL_OFFSET_FROM_NUM
#                         )
#                     except Exception as e:
#                         print(f"{ts()}  · WARN: Excel write-back failed for row {it['row_1b']}: {e}")
#             else:
#                 status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
#                 append_row(OUTPUT_XLSX, target, status, preview, note, meta)

#             snooze(*PAUSE_BETWEEN_NUMBERS)

#         # Final exhausted check (useful if you’ll run again)
#         # Re-read a tiny summary: if all are sent, say exhausted.
#         try:
#             items_after = read_numbers_from_excel_with_flags(
#                 EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, None,
#                 SENT_FLAG_COL_OFFSET_FROM_NUM
#             )
#             if items_after and all(it["sent"] for it in items_after):
#                 print(f"{ts()}  · Completed: all numbers now exhausted (column C == 1 for every number).")
#             else:
#                 left = sum(1 for it in items_after if not it["sent"])
#                 if left > 0:
#                     print(f"{ts()}  · Session complete. {left} unsent rows remain (e.g., failed/not on WA).")
#         except Exception:
#             pass

#         print(f"{ts()}  · Done.")

#     except KeyboardInterrupt:
#         print(f"\n{ts()}  · Interrupted by user.")
#     except Exception as e:
#         print(f"{ts()}  · Fatal error: {e}")
#         traceback.print_exc()
#     finally:
#         try:
#             driver.quit()
#         except Exception:
#             pass

# if __name__ == "__main__":
#     main()




#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WhatsApp Web → Excel numbers (col B) → DM each via deeplink
- Sends image + caption (emoji-safe), preserving line breaks & blank lines
- Test mode: DM only TEST_NUMBER
- Write-back to Excel: 'Sent' = 1 and 'SentAt (IST)' timestamp (columns C & D if numbers are in B)
- No group navigation; everything is direct deeplink
- Human-like pacing with random delays + micro breaks

NEW:
- START_AFTER_NUMBER: if provided, locate this number in Excel/CSV (canonical match) and
  start sending from the NEXT row onward. If empty/None → start from beginning.
- AUTO-RESUME: (Excel mode) reads col C (Sent flag). For CSV mode, resume via local SENT log workbook/CSV.
- CSV mode: reads Unstop contacts CSV and uses the contact_phone column to trigger messages.

BACKGROUND/STAY-MINIMIZED:
- KEEP_OFFSCREEN keeps Chrome minimized & parked off-screen so it never pops in front,
  even when navigating to deeplinks.
"""

import os, time, random, re, traceback, json, csv
from datetime import datetime, timedelta, timezone
from typing import List, Tuple, Dict, Optional

from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# ───────── USER CONFIG ─────────
# Excel (legacy mode)
EXCEL_PATH                  = "/home/ghtyghty/Documents/automation/whatsapp/hackEDCode 2.0 ( 26th - 27th April ).xlsx"
EXCEL_SHEET_NAME            = None     # None → first sheet
EXCEL_COLUMN_INDEX_1BASED   = 2        # numbers in column B
EXCEL_START_ROW             = 2        # skip header
EXCEL_MAX_ROWS              = None     # None → all

# CSV (Unstop) mode
CSV_PATH                     = "/home/ghtyghty/Documents/automation/unstop/unstop_contacts.csv"
CSV_CONTACT_COL_INDEX_1BASED = 8                # fallback index if header not found
CSV_HAS_HEADER               = True             # your CSV has headers
CSV_CONTACT_HEADER           = "contact_phone"  # header-aware column selection
CSV_START_ROW                = 1                # ignored when CSV_HAS_HEADER=True
CSV_MAX_ROWS                 = None

# Start control: leave empty/None to start from the beginning.
START_AFTER_NUMBER          = ""       # e.g. "+919876543210" or "9876543210" or "00919876543210"

# Write-back columns (relative to numbers column) — Excel mode only
SENT_FLAG_COL_OFFSET_FROM_NUM = 1      # col C if numbers in B
SENT_DATE_COL_OFFSET_FROM_NUM = 2      # col D if numbers in B

IS_TEST                     = False
TEST_NUMBER                 = "+918009726785"

DRY_RUN                     = False
HEADLESS                    = False

# Keep Chrome minimized & off-screen to avoid popping over your work
KEEP_OFFSCREEN              = True
OFFSCREEN_RECT              = {"x": 20000, "y": 20000, "w": 1, "h": 1}
PROFILE_DIR                 = os.environ.get("WA_PROFILE_DIR", "/tmp/selenium-wa-profile")

MESSAGE_TEXT = (
    "🌸✨Celebrate your college events this festive season—add joy & colours with Printila’s customized products ✨🌸\n"
    "\n\n"
    "What we offer:\n"
    "• Custom T-shirts & Hoodies\n"
    "• ID Cards & Lanyards\n"
    "• Festive & Corporate Gift Hampers 🎁\n"
    "• Onboarding / Client Merch Kits\n"
    "\n"
    "✅ In-house manufacturing\n"
    "✅ Competitive pricing + Pan-India delivery 🚚\n"
    "\n\n"
    "Would you like to see our Navratri–Diwali gifting catalog? 🌟\n"
    "\n"
    "📞 +91 9717939643 | 📧 praveen@printila.in"
)
# Media attach
ATTACH_IMAGE         = True
SEND_TEXT_AS_CAPTION = True
MEDIA_FILES          = [
    "/home/ghtyghty/Documents/photo_2025-10-01_13-26-41 (2).jpg"
]

# Selenium / waits
GLOBAL_WAIT_S        = 30
HOME_WAIT            = 60
DM_READY_TIMEOUT_1   = 35
DM_READY_TIMEOUT_2   = 55
SEND_CLICK_WAIT_S    = 20

# ───────── Pacing (tweak freely) ─────────
def snooze(lo, hi): time.sleep(random.uniform(lo, hi))

PAUSE_AFTER_PAGE_LOAD      = (1.5, 2.5)
PAUSE_AFTER_DM_OPEN        = (2.0, 3.0)
PAUSE_AFTER_DM_READY       = (1.0, 1.8)
PAUSE_AFTER_MEDIA_PICK     = (1.0, 1.8)
PAUSE_AFTER_CAPTION_FOCUS  = (0.4, 0.8)
PAUSE_AFTER_CAPTION_SET    = (0.8, 1.2)
PAUSE_BEFORE_SEND          = (1.0, 1.6)
PAUSE_AFTER_SEND           = (2.0, 3.0)
PAUSE_BETWEEN_NUMBERS      = (7.0, 12.0)

MICRO_BREAK_EVERY_RANGE    = (8, 14)
MICRO_BREAK_SECONDS        = (30, 60)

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

# ───────── Paths for logs (absolute; independent of CWD) ─────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
def _p(*parts): return os.path.join(SCRIPT_DIR, *parts)

OUTPUT_XLSX = _p("whatsapp_sent_log.xlsx")
OUTPUT_CSV  = _p("whatsapp_sent_log.csv")
META_JSON   = _p("whatsapp_meta.json")

# ───────── Utilities ─────────
IST_TZ = timezone(timedelta(hours=5, minutes=30))
def ts() -> str: return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
def now_utc_iso() -> str: return datetime.now(timezone.utc).isoformat()

def now_ist_naive() -> datetime:
    return (datetime.utcnow() + timedelta(hours=5, minutes=30)).replace(tzinfo=None)

CTRL_CHARS = ["\u202a","\u202c","\u200e","\u200f","\u2066","\u2067","\u2068","\u2069"]

def normalize_plus_text(s: str) -> str:
    if not s:
        return ""
    for ch in CTRL_CHARS:
        s = s.replace(ch, "")
    s = s.replace("\u00A0", " ")
    s = re.sub(r"\s+", "", s)
    return s.strip()

def to_normal_form(s: str) -> str:
    s = normalize_plus_text((s or "").strip())
    s = re.sub(r"[^\d+]", "", s)
    return s

def strip_plus(s: str) -> str:
    return s[1:] if s.startswith("+") else s

def strip_non_bmp(s: str) -> str:
    return "".join(ch if ord(ch) <= 0xFFFF else " " for ch in s)

def canonicalize_indian_number(raw: str) -> Optional[str]:
    n = to_normal_form(raw or "")
    if n.startswith("0091") and len(n) == 14 and re.fullmatch(r"0091[6-9]\d{9}", n):
        return "+91" + n[4:]
    if n.startswith("+91") and len(n) == 13 and re.fullmatch(r"\+91[6-9]\d{9}", n):
        return n
    if n.startswith("91") and len(n) == 12 and re.fullmatch(r"91[6-9]\d{9}", n):
        return "+91" + n[2:]
    if n.startswith("0") and len(n) == 11:
        n = n[1:]
    if len(n) == 10 and re.fullmatch(r"[6-9]\d{9}", n):
        return "+91" + n
    return None

def find_indian_numbers_in_text(text: str) -> List[str]:
    if not text:
        return []
    text = text.replace("\u00A0", " ")
    pat = re.compile(r"(?<!\d)(?:\+?91|0091|0)?[6-9]\d{9}(?!\d)")
    out, seen = [], set()
    for m in pat.finditer(text):
        can = canonicalize_indian_number(m.group())
        if can and can not in seen:
            seen.add(can)
            out.append(can)
    return out

def default_meta():
    return {"last_saved": now_utc_iso(), "last_number": None,
            "totals": {"sent":0,"skipped":0,"errors":0}}

# ───────── Robust file save helpers ─────────
def _ensure_parent_dir(path: str):
    d = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(d, exist_ok=True)

def _safe_save_workbook(wb, final_path: str):
    """
    Save workbook atomically:
    - ensures parent dir
    - writes to a unique temp file
    - renames into place
    - falls back to direct save on any temp/rename issues
    """
    _ensure_parent_dir(final_path)
    # unique temp in same dir
    tmp = f"{final_path}.tmp.{os.getpid()}.{int(time.time()*1000)}"
    try:
        wb.save(tmp)
        wb.close()
        try:
            os.replace(tmp, final_path)
        finally:
            if os.path.exists(tmp):
                try: os.remove(tmp)
                except Exception: pass
    except Exception:
        # fallback to direct save; try to close even if save failed
        try:
            wb.save(final_path)
        finally:
            try: wb.close()
            except Exception: pass

def load_existing_checkpoint(filename_xlsx: str) -> Tuple[set, dict]:
    """Optional secondary resume using our own log workbook (if present)."""
    sent, meta = set(), default_meta()
    if os.path.exists(META_JSON):
        try:
            with open(META_JSON, "r", encoding="utf-8") as f:
                meta.update(json.load(f))
        except Exception:
            pass
    if OPENPYXL_OK and os.path.exists(filename_xlsx):
        try:
            from openpyxl import load_workbook
            wb = load_workbook(filename_xlsx)
            if "SENT" in wb.sheetnames:
                ws = wb["SENT"]
                for r in ws.iter_rows(min_row=2, values_only=True):
                    num = (r[0] or "").strip()
                    status = (r[1] or "").strip()
                    if num and status.upper() == "SENT":
                        sent.add(num)
            wb.close()
        except Exception:
            pass
    elif os.path.exists(OUTPUT_CSV):
        try:
            with open(OUTPUT_CSV, "r", encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    num = (r.get("Number") or "").strip()
                    if num and (r.get("Status") or "").upper() == "SENT":
                        sent.add(num)
        except Exception:
            pass
    return sent, meta

def _save_meta(meta: dict):
    try:
        _ensure_parent_dir(META_JSON)
        with open(META_JSON, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

def append_row(filename_xlsx: str, number: str, status: str, preview: str, note: str, meta: dict):
    meta["last_saved"] = now_utc_iso()
    meta["last_number"] = number
    _save_meta(meta)
    if OPENPYXL_OK:
        from openpyxl import Workbook, load_workbook
        try:
            if os.path.exists(filename_xlsx):
                wb = load_workbook(filename_xlsx)
            else:
                wb = Workbook()
                wb.remove(wb.active)
                ws0 = wb.create_sheet("SENT")
                ws0.append(["Number","Status","LastAttemptISO","MessagePreview","Note"])
            ws = wb["SENT"] if "SENT" in wb.sheetnames else wb.create_sheet("SENT")
            ws.append([number, status, meta["last_saved"], (preview or "")[:200], note])
            _safe_save_workbook(wb, filename_xlsx)
        except Exception:
            # last-resort fallback to CSV so we never crash
            try:
                header = ["Number","Status","LastAttemptISO","MessagePreview","Note"]
                _ensure_parent_dir(OUTPUT_CSV)
                need_header = not os.path.exists(OUTPUT_CSV)
                with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as f:
                    wr = csv.writer(f)
                    if need_header: wr.writerow(header)
                    wr.writerow([number, status, meta["last_saved"], (preview or "")[:200], note])
            except Exception:
                pass
    else:
        header = ["Number","Status","LastAttemptISO","MessagePreview","Note"]
        _ensure_parent_dir(OUTPUT_CSV)
        need_header = not os.path.exists(OUTPUT_CSV)
        with open(OUTPUT_CSV, "a", encoding="utf-8", newline="") as f:
            wr = csv.writer(f)
            if need_header:
                wr.writerow(header)
            wr.writerow([number, status, meta["last_saved"], (preview or "")[:200], note])

# ───────── Selenium plumbing ─────────
def keep_offscreen(d: webdriver.Chrome):
    if not KEEP_OFFSCREEN:
        return
    try:
        d.minimize_window(); time.sleep(0.05)
    except Exception:
        pass
    try:
        d.set_window_rect(OFFSCREEN_RECT["x"], OFFSCREEN_RECT["y"], OFFSCREEN_RECT["w"], OFFSCREEN_RECT["h"])
    except Exception:
        try: d.set_window_size(1, 1)
        except Exception: pass

def make_driver() -> webdriver.Chrome:
    opts = Options()
    if HEADLESS: opts.add_argument("--headless=new")
    opts.add_argument("--disable-background-timer-throttling")
    opts.add_argument("--disable-renderer-backgrounding")
    opts.add_argument("--disable-backgrounding-occluded-windows")
    opts.add_argument("--disable-notifications")
    opts.add_argument("--no-first-run")
    opts.add_argument("--no-default-browser-check")
    opts.add_argument("--mute-audio")
    opts.add_argument(f"--user-data-dir={PROFILE_DIR}")
    if KEEP_OFFSCREEN and not HEADLESS:
        opts.add_argument("--start-minimized")
        opts.add_argument(f"--window-position={OFFSCREEN_RECT['x']},{OFFSCREEN_RECT['y']}")
        opts.add_argument("--window-size=1,1")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    service = ChromeService(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    try: driver.set_window_size(1366, 900)
    except Exception: pass
    keep_offscreen(driver)
    return driver

def accept_overlays(driver: webdriver.Chrome):
    for xp in [
        "//button[contains(.,'Accept')]",
        "//button[contains(.,'Allow all')]",
        "//button[contains(.,'Got it')]",
        "//button[contains(.,'OK')]",
    ]:
        try:
            WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xp))).click()
            snooze(0.2, 0.5)
        except Exception:
            pass

def wait_for_home(wait: WebDriverWait) -> bool:
    d = wait._driver
    try:
        WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "side")))
        WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "pane-side")))
        return True
    except TimeoutException:
        return False

def wait_for_login(wait: WebDriverWait):
    print(f"{ts()}  · Opening WhatsApp Web… Scan the QR if prompted.")
    d = wait._driver
    d.get("https://web.whatsapp.com/")
    keep_offscreen(d)
    WebDriverWait(d, GLOBAL_WAIT_S).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
    accept_overlays(d)
    if not wait_for_home(wait):
        while True:
            try:
                lst = d.find_element(By.CSS_SELECTOR, "[data-testid='chat-list'], [role='grid']")
                if lst.is_displayed(): break
            except Exception:
                pass
            time.sleep(0.8)
    print(f"{ts()}  · Logged in, chat list visible.")
    snooze(*PAUSE_AFTER_PAGE_LOAD)

# ───────── Lexical multiline insertion helpers ─────────
def _editor_text_len(d: webdriver.Chrome, el) -> int:
    try: return int(d.execute_script("return (arguments[0].innerText||'').trim().length;", el) or 0)
    except Exception: return 0

def js_insert_multiline_lexical(d: webdriver.Chrome, el, text: str) -> bool:
    script = r"""
const el = arguments[0];
const txt = String(arguments[1] ?? "").replace(/\r\n/g, "\n");
el.focus();
try { document.execCommand('selectAll', false, null); } catch (_) {}
try { document.execCommand('delete', false, null); } catch (_) {}
const dispatchLB = () => {
  el.dispatchEvent(new InputEvent('beforeinput', {inputType:'insertLineBreak', bubbles:true, composed:true}));
  el.dispatchEvent(new InputEvent('input',        {inputType:'insertLineBreak', bubbles:true, composed:true}));
};
const lines = txt.split("\n");
for (let i = 0; i < lines.length; i++) {
  const ln = lines[i];
  if (ln.length > 0) {
    try { document.execCommand('insertText', false, ln); }
    catch (_) {
      const n = document.createTextNode(ln);
      const sel = window.getSelection();
      const range = sel.rangeCount ? sel.getRangeAt(0) : (function(){
        const r = document.createRange(); r.selectNodeContents(el); r.collapse(false); return r;
      })();
      range.insertNode(n);
      range.setStartAfter(n); range.setEndAfter(n); sel.removeAllRanges(); sel.addRange(range);
    }
  }
  if (i < lines.length - 1) dispatchLB();
}
"""
    try:
        d.execute_script(script, el, text)
    except Exception:
        return False
    time.sleep(0.12)
    return _editor_text_len(d, el) > 0

def set_overlay_caption_text(d: webdriver.Chrome, el, txt: str) -> bool:
    if js_insert_multiline_lexical(d, el, txt): return True
    if PYPERCLIP_OK:
        try:
            pyperclip.copy(txt)
            el.click(); time.sleep(0.05)
            el.send_keys(Keys.CONTROL, 'v')
            time.sleep(0.15)
            if _editor_text_len(d, el) > 0: return True
        except Exception:
            pass
    safe = strip_non_bmp(txt)
    try:
        el.click(); time.sleep(0.05); el.send_keys(safe)
    except Exception:
        pass
    time.sleep(0.12)
    return _editor_text_len(d, el) > 0

# ───────── Media attach / overlay ─────────
def open_attach_menu_and_get_media_input(wait: WebDriverWait):
    d = wait._driver
    try:
        attach_btn = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
            (By.XPATH, "//div[@id='main']//footer//*[@role='button' and contains(@aria-label,'Attach')]")))
    except Exception:
        attach_btn = WebDriverWait(d, 10).until(EC.element_to_be_clickable(
            (By.XPATH, "//div[@id='main']//footer//*[self::button or self::div][@role='button'][.//*[@data-icon='plus-rounded'] or contains(@aria-label,'Attach')]")))
    try: d.execute_script("arguments[0].click();", attach_btn)
    except Exception:
        try: attach_btn.click()
        except Exception: ActionChains(d).move_to_element(attach_btn).click(attach_btn).perform()
    snooze(*PAUSE_AFTER_MEDIA_PICK)

    inputs = d.find_elements(By.XPATH, "//input[@type='file' and contains(@accept,'image')]")
    target = inputs[0] if inputs else None
    if not target: raise RuntimeError("Could not find file input for Photos & videos.")
    try:
        d.execute_script("""
            arguments[0].style.display='block';
            arguments[0].style.visibility='visible';
            arguments[0].style.opacity=1;
            arguments[0].style.height='2px';
            arguments[0].style.width='2px';
        """, target)
    except Exception:
        pass
    return target

def wait_for_media_preview(wait: WebDriverWait, timeout: int = 30) -> bool:
    d = wait._driver
    try:
        WebDriverWait(d, timeout).until(EC.presence_of_element_located(
            (By.XPATH, "//button[@aria-label='Close' or @title='Close']")))
        WebDriverWait(d, timeout).until(EC.presence_of_element_located(
            (By.XPATH, "//*[@aria-label='Add file']")))
        WebDriverWait(d, timeout).until(EC.presence_of_element_located(
            (By.XPATH, "//*[contains(@class,'lexical-rich-text-input')]")))
        return True
    except TimeoutException:
        return False

def _find_overlay_caption_box(d: webdriver.Chrome, timeout: int = 30):
    try:
        WebDriverWait(d, timeout).until(
            EC.presence_of_element_located((By.XPATH, "//button[@aria-label='Close' or @title='Close']")))
        WebDriverWait(d, timeout).until(
            EC.presence_of_element_located((By.XPATH, "//*[@aria-label='Add file']")))
    except TimeoutException:
        return None

    xp = ("(//*[@aria-label='Add file']"
          "/ancestor::*[contains(@class,'x1c4vz4f')][1]"
          "/preceding::div[contains(@class,'lexical-rich-text-input')]"
          "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true'])[1]")

    try:
        box = WebDriverWait(d, timeout).until(EC.presence_of_element_located((By.XPATH, xp)))
        WebDriverWait(d, timeout).until(EC.visibility_of(box))
        return box
    except TimeoutException:
        try:
            box = WebDriverWait(d, 8).until(EC.presence_of_element_located((
                By.XPATH,
                "(//div[contains(@class,'lexical-rich-text-input')]"
                "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true'"
                " and not(ancestor::footer[@id='main'])])[last()]"
            )))
            WebDriverWait(d, 8).until(EC.visibility_of(box))
            return box
        except TimeoutException:
            return None

def caption_and_send_media(wait: WebDriverWait, caption_text: str) -> bool:
    d = wait._driver
    if not wait_for_media_preview(wait, timeout=35):
        print(f"{ts()}  · ERROR: media preview did not appear.")
        return False

    box = _find_overlay_caption_box(d, timeout=30)
    if box is None:
        print(f"{ts()}  · ERROR: could not locate the caption field (overlay).")
        return False

    if caption_text:
        try: d.execute_script("arguments[0].scrollIntoView({block:'center'});", box)
        except Exception: pass
        try: box.click()
        except Exception: d.execute_script("arguments[0].focus();", box)
        snooze(*PAUSE_AFTER_CAPTION_FOCUS)

        ok = set_overlay_caption_text(d, box, caption_text)
        if not ok:
            print(f"{ts()}  · WARN: caption editor did not receive text; will send image without caption.")
        snooze(*PAUSE_AFTER_CAPTION_SET)

    if DRY_RUN:
        print(f"{ts()}  · DRY_RUN: media prepared (closing preview without sending).")
        try:
            close_btn = d.find_element(By.XPATH, "//button[@aria-label='Close' or @title='Close']")
            d.execute_script("arguments[0].click();", close_btn)
        except Exception:
            pass
        return True

    snooze(*PAUSE_BEFORE_SEND)
    try:
        send_btn_xp = ("(//*[@aria-label='Add file']"
                       "/ancestor::*[contains(@class,'x1c4vz4f')][1]"
                       "/following::div[@role='button' and (@aria-label='Send' or @title='Send')])[1]")
        send_btn = WebDriverWait(d, 20).until(EC.element_to_be_clickable((By.XPATH, send_btn_xp)))
        try: d.execute_script("arguments[0].click();", send_btn)
        except Exception: send_btn.click()
    except Exception:
        try: box.send_keys(Keys.ENTER)
        except Exception: return False

    snooze(*PAUSE_AFTER_SEND)
    return True

def attach_media_and_optionally_caption(wait: WebDriverWait, file_paths: List[str], caption: Optional[str]) -> bool:
    d = wait._driver
    valid = [p for p in file_paths if p and os.path.isfile(p)]
    if not valid:
        print(f"{ts()}  · WARN: No valid media files found to attach.")
        return False
    try:
        input_el = open_attach_menu_and_get_media_input(wait)
        input_el.send_keys("\n".join(valid))
        if not wait_for_media_preview(wait, timeout=45):
            print(f"{ts()}  · ERROR: media preview did not appear.")
            return False
        snooze(*PAUSE_AFTER_MEDIA_PICK)
        cap = caption if (caption and SEND_TEXT_AS_CAPTION) else ""
        return caption_and_send_media(wait, cap)
    except Exception as e:
        print(f"{ts()}  · ERROR during media attach: {e}")
        return False

# ───────── DM open/send ─────────
def open_dm_via_deeplink(wait: WebDriverWait, msisdn_plus: str) -> None:
    d = wait._driver; phone = strip_plus(msisdn_plus)
    keep_offscreen(d)
    d.get(f"https://web.whatsapp.com/send?phone={phone}")
    keep_offscreen(d)
    snooze(*PAUSE_AFTER_DM_OPEN)

def wait_for_right_pane(wait: WebDriverWait) -> bool:
    d = wait._driver
    try:
        WebDriverWait(d, DM_READY_TIMEOUT_1).until(EC.presence_of_element_located((By.ID, "main")))
        WebDriverWait(d, DM_READY_TIMEOUT_2).until(EC.presence_of_element_located(
            (By.CSS_SELECTOR, "#main footer._ak1i .lexical-rich-text-input div[contenteditable='true'][data-lexical-editor='true']")))
        snooze(*PAUSE_AFTER_DM_READY)
        return True
    except Exception:
        return False

def type_and_send_text_only(wait: WebDriverWait, text: str) -> bool:
    d = wait._driver
    try:
        box = WebDriverWait(d, 25).until(EC.presence_of_element_located(
            (By.XPATH, "//div[@id='main']//footer//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true']")))
        WebDriverWait(d, 10).until(EC.visibility_of(box))
        box.click()
        snooze(0.2, 0.4)
        ok = js_insert_multiline_lexical(d, box, text)
        if not ok and PYPERCLIP_OK:
            try: pyperclip.copy(text); box.send_keys(Keys.CONTROL, 'v'); time.sleep(0.15)
            except Exception: pass
        snooze(*PAUSE_BEFORE_SEND)
        try:
            send_btn = WebDriverWait(d, SEND_CLICK_WAIT_S).until(EC.element_to_be_clickable(
                (By.XPATH, "//div[@id='main']//footer//*[@role='button' and @aria-label='Send']")))
            d.execute_script("arguments[0].click();", send_btn)
        except Exception:
            box.send_keys(Keys.ENTER)
        snooze(*PAUSE_AFTER_SEND)
        return True
    except Exception as e:
        print(f"{ts()}  · DEBUG text send exception → {e}")
        return False

def send_to_number(wait: WebDriverWait, target: str, msg_counter: Dict[str,int]) -> Tuple[bool, str]:
    backoff = 3.0
    for attempt in range(1, 3 + 1):
        try:
            print(f"{ts()}  · Opening DM for {target} (attempt {attempt}/3)…")
            open_dm_via_deeplink(wait, target)
            if not wait_for_right_pane(wait):
                note = "not on WhatsApp / DM failed"
                print(f"{ts()}  · {note}.")
                return False, note
            print(f"{ts()}  · DM ready with {target}. Sending…")
            if ATTACH_IMAGE:
                ok = attach_media_and_optionally_caption(wait, MEDIA_FILES, MESSAGE_TEXT if SEND_TEXT_AS_CAPTION else "")
            else:
                ok = type_and_send_text_only(wait, MESSAGE_TEXT)
            if ok:
                print(f"{ts()}  · {'DRY_RUN' if DRY_RUN else 'SENT'} to {target} ✅")
                msg_counter["count"] += 1
                if msg_counter["count"] >= msg_counter["next_break_at"]:
                    dur = random.uniform(*MICRO_BREAK_SECONDS)
                    print(f"{ts()}  · Micro break ~{int(dur)}s…")
                    time.sleep(dur)
                    msg_counter["count"] = 0
                    msg_counter["next_break_at"] = random.randint(*MICRO_BREAK_EVERY_RANGE)
                return True, ""
            else:
                raise RuntimeError("send failed")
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

# ───────── Excel helpers ─────────
def read_numbers_from_excel_with_flags(path: str,
                                       sheet_name: Optional[str],
                                       col_index_1b: int,
                                       start_row: int,
                                       max_rows: Optional[int],
                                       sent_flag_offset: int) -> List[Dict[str, object]]:
    if not OPENPYXL_OK:
        raise RuntimeError("openpyxl is required to read Excel files.")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Excel not found: {path}")

    from openpyxl import load_workbook
    wb = load_workbook(path, data_only=True, read_only=False)
    ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

    out, seen = [], set()
    count = 0
    sent_col = col_index_1b + sent_flag_offset
    max_row = ws.max_row

    for rowno in range(start_row, max_row + 1):
        val = ws.cell(row=rowno, column=col_index_1b).value
        if val is None: continue
        raw = str(val).strip()
        cans = find_indian_numbers_in_text(raw) or ([canonicalize_indian_number(raw)] if canonicalize_indian_number(raw) else [])
        if not cans: continue
        can = cans[0]
        if can in seen: continue
        seen.add(can)

        sent_cell_val = ws.cell(row=rowno, column=sent_col).value
        sent_flag = False
        if sent_cell_val is not None:
            try:
                sent_flag = str(sent_cell_val).strip() == "1" or int(sent_cell_val) == 1
            except Exception:
                sent_flag = str(sent_cell_val).strip().lower() in ("y", "yes", "true")
        out.append({"raw": raw, "canon": can, "row_1b": rowno, "sent": sent_flag})

        count += 1
        if max_rows and count >= max_rows: break

    wb.close()
    return out

def write_sent_flag_and_date(path: str,
                             sheet_name: Optional[str],
                             row_1b: int,
                             num_col_1b: int,
                             flag_col_offset: int,
                             date_col_offset: int):
    from openpyxl import load_workbook
    wb = load_workbook(path)
    ws = wb[sheet_name] if sheet_name else wb.worksheets[0]

    flag_col = num_col_1b + flag_col_offset
    date_col = num_col_1b + date_col_offset

    if ws.cell(1, flag_col).value in (None, ""): ws.cell(1, flag_col).value = "Sent"
    if ws.cell(1, date_col).value in (None, ""): ws.cell(1, date_col).value = "SentAt (IST)"

    ws.cell(row_1b, flag_col).value = 1
    cell_dt = ws.cell(row_1b, date_col); cell_dt.value = now_ist_naive()
    try: cell_dt.number_format = "yyyy-mm-dd hh:mm"
    except Exception: pass

    _safe_save_workbook(wb, path)

# ───────── CSV helpers (Unstop) ─────────
def read_numbers_from_unstop_csv(path: str,
                                 contact_col_index_1b: int,
                                 start_row: int,
                                 max_rows: Optional[int],
                                 has_header: bool,
                                 contact_header: Optional[str] = None) -> List[Dict[str, object]]:
    """
    Returns list of dicts:
      { "raw": <orig cell>, "canon": "+91XXXXXXXXXX", "row_1b": <int>, "sent": False }
    Reads numbers from the specified contact column (by header if available).
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"CSV not found: {path}")

    with open(path, "r", encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))

    out, seen = [], set()
    col_1b = contact_col_index_1b
    start_idx = max(0, start_row - 1)

    if has_header and rows:
        header = [h.strip() for h in rows[0]]
        def norm(s): return re.sub(r'[\s_\-]+', '', (s or '').strip().lower())
        idx_map = {norm(h): i + 1 for i, h in enumerate(header)}
        if contact_header:
            key = norm(contact_header)
            if key in idx_map:
                col_1b = idx_map[key]
        start_idx = 1  # skip header

    count = 0
    for i in range(start_idx, len(rows)):
        row = rows[i]
        if len(row) < col_1b:
            continue
        raw = (row[col_1b - 1] or "").strip()
        if not raw:
            continue
        cans = find_indian_numbers_in_text(raw) or ([canonicalize_indian_number(raw)] if canonicalize_indian_number(raw) else [])
        if not cans:
            continue
        can = cans[0]
        if can in seen:
            continue
        seen.add(can)
        out.append({"raw": raw, "canon": can, "row_1b": i + 1, "sent": False})
        count += 1
        if max_rows and count >= max_rows:
            break
    return out

# ───────── Main flow ─────────
def main():
    driver = make_driver()
    wait = WebDriverWait(driver, GLOBAL_WAIT_S)
    sent_numbers_log, meta = load_existing_checkpoint(OUTPUT_XLSX)  # optional extra skip layer

    try:
        wait_for_login(wait)

        if IS_TEST:
            targets = [canonicalize_indian_number(TEST_NUMBER)] if canonicalize_indian_number(TEST_NUMBER) else []
            if not targets:
                print(f"{ts()}  · TEST_NUMBER invalid."); return
            msg_counter = {"count": 0, "next_break_at": random.randint(*MICRO_BREAK_EVERY_RANGE)}
            for target in targets[:1]:
                ok, note = send_to_number(wait, target, msg_counter)
                preview = MESSAGE_TEXT if not ATTACH_IMAGE else f"[MEDIA]{' + caption' if SEND_TEXT_AS_CAPTION else ''}"
                if ok:
                    status = "DRY_RUN" if DRY_RUN else "SENT"
                    append_row(OUTPUT_XLSX, target, status, preview, "IS_TEST", meta)
                else:
                    status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
                    append_row(OUTPUT_XLSX, target, status, preview, f"IS_TEST: {note}", meta)
            print(f"{ts()}  · Test mode done."); return

        # Prefer CSV (per your request) if present; otherwise fall back to Excel
        use_csv = bool(CSV_PATH) and os.path.exists(CSV_PATH)
        if use_csv:
            print(f"{ts()}  · Reading contacts from CSV: {CSV_PATH}")
            items_all = read_numbers_from_unstop_csv(
                CSV_PATH,
                CSV_CONTACT_COL_INDEX_1BASED,
                CSV_START_ROW,
                CSV_MAX_ROWS,
                CSV_HAS_HEADER,
                CSV_CONTACT_HEADER,
            )
            total = len(items_all)
            print(f"{ts()}  · CSV total rows with valid numbers: {total}")

            if total == 0:
                print(f"{ts()}  · No numbers found in CSV."); return

            # Skip anything already in local log workbook/CSV
            if sent_numbers_log:
                before = len(items_all)
                items_all = [it for it in items_all if it["canon"] not in sent_numbers_log]
                after = len(items_all)
                if before != after:
                    print(f"{ts()}  · Skipped {before-after} numbers based on local log workbook.")

            if not items_all:
                print(f"{ts()}  · Nothing to do: all CSV numbers already sent per local log."); return

            # Optional start-after filter
            if START_AFTER_NUMBER:
                start_can = canonicalize_indian_number(START_AFTER_NUMBER)
                if not start_can:
                    print(f"{ts()}  · START_AFTER_NUMBER invalid format → '{START_AFTER_NUMBER}'. Ignoring.")
                else:
                    idx = next((i for i, it in enumerate(items_all) if it["canon"] == start_can), -1)
                    if idx >= 0:
                        print(f"{ts()}  · Found START_AFTER_NUMBER {start_can} at CSV row {items_all[idx]['row_1b']}. Starting from next.")
                        items_all = items_all[idx+1:]
                    else:
                        print(f"{ts()}  · START_AFTER_NUMBER {start_can} not found in pending CSV list. Proceeding from first.")

            pending = items_all

        else:
            if not OPENPYXL_OK:
                raise RuntimeError("openpyxl is required for Excel mode, and CSV not found.")
            print(f"{ts()}  · Reading numbers from Excel: {EXCEL_PATH}")
            excel_items_all = read_numbers_from_excel_with_flags(
                EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, EXCEL_MAX_ROWS,
                SENT_FLAG_COL_OFFSET_FROM_NUM
            )
            total = len(excel_items_all)
            already_sent = sum(1 for it in excel_items_all if it["sent"])
            print(f"{ts()}  · Excel total rows with numbers: {total} | Already sent (C==1): {already_sent}")

            if total == 0:
                print(f"{ts()}  · No numbers found in Excel."); return
            if already_sent == total:
                print(f"{ts()}  · All numbers exhausted (column C == 1 for every number)."); return

            pending = [it for it in excel_items_all if not it["sent"]]

            if START_AFTER_NUMBER:
                start_can = canonicalize_indian_number(START_AFTER_NUMBER)
                if not start_can:
                    print(f"{ts()}  · START_AFTER_NUMBER invalid format → '{START_AFTER_NUMBER}'. Ignoring.")
                else:
                    idx = next((i for i, it in enumerate(pending) if it["canon"] == start_can), -1)
                    if idx >= 0:
                        after_row = pending[idx]["row_1b"]
                        print(f"{ts()}  · Found START_AFTER_NUMBER {start_can} among UNSENT at row {after_row}. Starting from next.")
                        pending = pending[idx+1:]
                    else:
                        print(f"{ts()}  · START_AFTER_NUMBER {start_can} not found among UNSENT. Proceeding from first unsent.")

            if sent_numbers_log:
                before = len(pending)
                pending = [it for it in pending if it["canon"] not in sent_numbers_log]
                after = len(pending)
                if before != after:
                    print(f"{ts()}  · Skipped {before-after} numbers based on local log workbook.")

            if not pending:
                print(f"{ts()}  · Nothing to do: no pending numbers after filters."); return

        print(f"{ts()}  · Pending to send now: {len(pending)}")
        msg_counter = {"count": 0, "next_break_at": random.randint(*MICRO_BREAK_EVERY_RANGE)}

        for it in pending:
            target = it["canon"]
            ok, note = send_to_number(wait, target, msg_counter)
            preview = MESSAGE_TEXT if not ATTACH_IMAGE else f"[MEDIA]{' + caption' if SEND_TEXT_AS_CAPTION else ''}"
            if ok:
                status = "DRY_RUN" if DRY_RUN else "SENT"
                append_row(OUTPUT_XLSX, target, status, preview, "", meta)
                # Excel write-back only in Excel mode
                if not DRY_RUN and not (bool(CSV_PATH) and os.path.exists(CSV_PATH)):
                    try:
                        write_sent_flag_and_date(
                            EXCEL_PATH, EXCEL_SHEET_NAME,
                            it["row_1b"], EXCEL_COLUMN_INDEX_1BASED,
                            SENT_FLAG_COL_OFFSET_FROM_NUM, SENT_DATE_COL_OFFSET_FROM_NUM
                        )
                    except Exception as e:
                        print(f"{ts()}  · WARN: Excel write-back failed for row {it['row_1b']}: {e}")
            else:
                status = "SKIPPED" if "not on WhatsApp" in (note or "").lower() else "ERROR"
                append_row(OUTPUT_XLSX, target, status, preview, note, meta)

            snooze(*PAUSE_BETWEEN_NUMBERS)

        # Final exhausted note (Excel mode only)
        if not (bool(CSV_PATH) and os.path.exists(CSV_PATH)):
            try:
                items_after = read_numbers_from_excel_with_flags(
                    EXCEL_PATH, EXCEL_SHEET_NAME, EXCEL_COLUMN_INDEX_1BASED, EXCEL_START_ROW, None,
                    SENT_FLAG_COL_OFFSET_FROM_NUM
                )
                if items_after and all(it["sent"] for it in items_after):
                    print(f"{ts()}  · Completed: all numbers now exhausted (column C == 1 for every number).")
                else:
                    left = sum(1 for it in items_after if not it["sent"])
                    if left > 0:
                        print(f"{ts()}  · Session complete. {left} unsent rows remain (e.g., failed/not on WA).")
            except Exception:
                pass

        print(f"{ts()}  · Done.")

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

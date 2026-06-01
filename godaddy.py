

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GoDaddy (Titan) Mail — attach to existing Chrome, compose & send
- Emoji-safe body via CDP/JS (avoids ChromeDriver BMP limit).
- Robust attachment wait (count delta + fuzzy name match + progress settle).
- EXTRA delay before Send to avoid "File upload in progress".
- NEW: Iterate all emails from Excel (column A), sending one-by-one.
"""

import os, sys, time, shutil, subprocess, traceback
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, ElementClickInterceptedException
from webdriver_manager.chrome import ChromeDriverManager

# ====== YOUR CONFIG ======
SSO_URL = "https://sso.godaddy.com/?app=email&realm=pass"
EMAIL = os.getenv("GD_EMAIL", "praveen@printila.in")
PASSWORD = os.getenv("GD_PASSWORD", "800604133App@")  # use env var in real runs
PAGELOAD_TIMEOUT = 60
WAIT_TIMEOUT = 25
ATTACH_TO_EXISTING = True
DEBUGGER_ADDRESS = os.getenv("CHROME_DEBUG_ADDRESS", "127.0.0.1:9222")
LEAVE_TAB_OPEN = True
USE_CURRENT_TAB = True
WAIT_FOR_MANUAL_NAV = True
AUTO_START_DEBUG_CHROME = False
AUTO_DEBUG_PROFILE_DIR = "/tmp/sel-chrome"

# Delays
EXTRA_SEND_DELAY_SEC = 20         # fixed delay before Send
COOLDOWN_BETWEEN_EMAILS_SEC = 6   # small pause between recipients

# Campaign inputs
TEST_MODE = False
TEST_RECIPIENT = "kpravin627@gmail.com"
EXCEL_PATH = "/home/ghtyghty/Downloads/hackthon emails.xlsx"
ATTACH_PATHS = [
    # "/home/ghtyghty/Downloads/Master Catalogue 2025.pdf",
    "/home/ghtyghty/Downloads/Printila-master-catalog-2025.pdf",
]
SUBJECT_LINE = "Printila's hassle free college event merch!!"
MESSAGE_TEXT = (
    "Great connecting with you!\n\n"
    "I’m Praveen Kumar, Production Manager at Printila. We’re a tech-enabled custom merch & corporate gifting partner with in-house manufacturing in Delhi—fast turnarounds, tight QC, and competitive pricing.\n\n"
    "What we do:\n"
    "• Tees & hoodies (screen print/embroidery, oversized)\n"
    "• PVC ID cards + lanyards, office essentials\n"
    "• Onboarding/festive gift hampers, branded collateral\n\n"
    "Why Printila:\n"
    "• Factory pricing • GST invoices\n"
    "• Pan-India & international delivery\n"
    "• MOQs tailored to design/specs\n\n"
    "Happy to share our catalog, pricing & capability deck and give a quick 10-min demo this week.\n\n"
    "Praveen Kumar | Production Manager, Printila\n"
    "📞 +91 9717939643 | ✉️ praveen@printila.in\n\n"
    "Looking forward to collaborating."
)

# ---------- SELECTORS ----------
SEL_USERNAME = (By.ID, "username")
SEL_PASSWORD = (By.ID, "password")
SEL_SIGNIN_BTN = (By.ID, "submitBtn")
SEL_VERIFY_HEADER_XPATH = (By.XPATH, "//h1[normalize-space()='Verify it’s you' or normalize-space()=\"Verify it's you\"]")
SEL_RADIO_ADMIN = (By.ID, "login-pass-EMAIL_CODE_TO_YOUR_GODADDY_ACCOUNT")
SEL_SEND_CODE_BTN_XPATH = (By.XPATH, "//button[.//span[normalize-space()='Send Code']]")
SEL_OTP_INPUT = (By.ID, "sixDigitCode")
SEL_VERIFY_CODE_BTN = (By.XPATH, "//button[@type='submit' and .//span[normalize-space()='Verify Code']]")

# Titan (dashboard & composer)
BTN_COMPOSE = (By.CSS_SELECTOR, "button[data-testid='compose-btn']")
COMPOSER_FLYOUT = (By.CSS_SELECTOR, "div.flyout-wrap.composer-flyout.open[data-testid='composer-flyout']")
RECIPIENTS_REGION = (By.CSS_SELECTOR, "[data-testid='composer-participants']")
RECIPIENTS_INPUT = (By.CSS_SELECTOR, ".tokenizing-field-input input[type='text']")
SUBJECT_INPUT = (By.CSS_SELECTOR, "input[data-testid='subject-input']")
EDITOR = (By.CSS_SELECTOR, "div[data-testid='composer-editor']")
BTN_ATTACH = (By.CSS_SELECTOR, "button[data-testid='attach-file-btn']")
POPOVER_ATTACH_FILES = (By.XPATH, "//div[contains(@class,'attachment-selector-popover')]//div[@class='item-text' and normalize-space()='Attach files']")
ATTACHMENT_FILE_INPUTS = (By.CSS_SELECTOR, "input[type='file']")
ATTACHMENTS_AREA = (By.CSS_SELECTOR, ".attachments-area")
ATTACHMENT_FILE_NAME_SPANS = (By.CSS_SELECTOR, ".attachments-area .file-name")
UPLOAD_PROGRESS_ANY = (By.CSS_SELECTOR, ".attachments-area [aria-busy='true'], .attachments-area .progress, .attachments-area [data-state='uploading']")
BTN_SEND = (By.CSS_SELECTOR, "button[data-testid='send-action-btn']")

# ---------- UTILS ----------
def port_open(host: str, port: int, timeout: float = 0.3) -> bool:
    import socket as _s
    try:
        with _s.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False

def ensure_debug_chrome(addr="127.0.0.1:9222"):
    host, port_s = addr.split(":", 1)
    if port_open(host, int(port_s)):
        return
    if not AUTO_START_DEBUG_CHROME:
        raise RuntimeError(f"Cannot reach Chrome at {addr}. Start it with --remote-debugging-port.")
    for bin_ in ["google-chrome", "chromium", "chromium-browser", "brave-browser"]:
        if shutil.which(bin_):
            subprocess.Popen([bin_, f"--remote-debugging-port={port_s}",
                              f"--user-data-dir={AUTO_DEBUG_PROFILE_DIR}",
                              "--no-first-run", "--no-default-browser-check"])
            for _ in range(50):
                if port_open(host, int(port_s)): return
                time.sleep(0.2)
    raise RuntimeError("No debug Chrome found or failed to start.")

def apply_stealth(driver):
    try:
        driver.execute_cdp_cmd("Network.enable", {})
        driver.execute_cdp_cmd("Network.setUserAgentOverride", {"acceptLanguage": "en-IN,en;q=0.9"})
        driver.execute_cdp_cmd("Emulation.setTimezoneOverride", {"timezoneId": "Asia/Kolkata"})
    except Exception:
        pass
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": r"""
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
window.chrome = window.chrome || { runtime: {} };
Object.defineProperty(navigator, 'languages', { get: () => ['en-IN','en'] });
const oq = navigator.permissions && navigator.permissions.query;
if (oq) {
  navigator.permissions.query = (p) => (p && p.name === 'notifications'
    ? Promise.resolve({ state: Notification.permission })
    : oq(p));
}
"""})

def safe_click(driver, element):
    try:
        element.click(); return True
    except ElementClickInterceptedException:
        pass
    try:
        driver.execute_script("arguments[0].click();", element); return True
    except Exception:
        return False

def dismiss_godaddy_anomaly(driver):
    try:
        xpath_btn = "//button[@id='modal-cancel-btn' or contains(normalize-space(.), \"Let's Try Again\")]"
        btn = WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xpath_btn)))
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        btn.click(); time.sleep(0.8); driver.refresh(); time.sleep(0.8)
        return True
    except Exception:
        return False

def read_all_emails_from_excel(path: str):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    emails = []
    for row in ws.iter_rows(min_row=1, max_col=1):
        cell = row[0].value
        if not cell: continue
        e = str(cell).strip()
        if "@" in e and "." in e:
            emails.append(e)
    if not emails:
        raise RuntimeError("No valid emails found in column A.")
    return emails

# ---------- DRIVER ----------
def build_driver():
    if not EMAIL or not PASSWORD:
        print('Set GD_EMAIL and GD_PASSWORD env vars.'); sys.exit(1)
    try:
        ensure_debug_chrome(DEBUGGER_ADDRESS)
    except RuntimeError as e:
        print(str(e)); sys.exit(2)

    opts = Options()
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-features=CalculateNativeWinOcclusion")
    host, port_s = DEBUGGER_ADDRESS.split(":", 1)
    if not port_open(host, int(port_s)):
        print(f"Cannot reach Chrome at {DEBUGGER_ADDRESS}."); sys.exit(2)
    opts.add_experimental_option("debuggerAddress", DEBUGGER_ADDRESS)
    service = ChromeService(ChromeDriverManager().install())
    d = webdriver.Chrome(service=service, options=opts)
    try: d.set_window_size(1366, 900)
    except Exception: pass
    return d

# ---------- MAIL ACTIONS ----------
def open_composer(driver, wait):
    print("· Clicking New email…")
    btn = wait.until(EC.element_to_be_clickable(BTN_COMPOSE))
    safe_click(driver, btn)
    wait.until(EC.presence_of_element_located(COMPOSER_FLYOUT))

def fill_recipient(driver, wait, email_addr: str):
    print(f"· Filling recipient: {email_addr}")
    region = wait.until(EC.presence_of_element_located(RECIPIENTS_REGION))
    safe_click(driver, region)
    inp = wait.until(EC.presence_of_element_located(RECIPIENTS_INPUT))
    inp.clear(); inp.send_keys(email_addr.strip()); time.sleep(0.2); inp.send_keys(Keys.ENTER); time.sleep(0.5)

def fill_subject(driver, wait, subject: str):
    print("· Filling subject…")
    si = wait.until(EC.element_to_be_clickable(SUBJECT_INPUT))
    si.clear(); si.send_keys(subject)

def _set_editor_plaintext_via_js(driver, ed, text: str):
    driver.execute_script("""
const ed = arguments[0];
const txt = arguments[1];
ed.focus();
ed.innerHTML = '';
if ('innerText' in ed) { ed.innerText = txt; } else { ed.textContent = txt; }
ed.dispatchEvent(new InputEvent('input', {bubbles:true}));
""", ed, text)

def _type_via_cdp_insert_text(driver, text: str) -> bool:
    try:
        driver.execute_cdp_cmd("Input.insertText", {"text": text})
        return True
    except Exception:
        return False

def clear_editor_and_type(driver, wait, text: str):
    print("· Writing body (emoji-safe insert)…")
    ed = wait.until(EC.presence_of_element_located(EDITOR))
    safe_click(driver, ed); time.sleep(0.1)
    driver.execute_script("arguments[0].innerHTML='';", ed)
    if not _type_via_cdp_insert_text(driver, text):
        _set_editor_plaintext_via_js(driver, ed, text)

# ---- Attachment helpers (robust) ----
def _attachments_state(driver):
    try:
        driver.find_element(*ATTACHMENTS_AREA)
    except Exception:
        return 0, []
    items = driver.find_elements(*ATTACHMENT_FILE_NAME_SPANS)
    names = []
    for el in items:
        txt = (el.text or "").strip()
        ttl = (el.get_attribute("title") or "").strip()
        names.append(ttl if ttl and ttl.lower() not in (txt or "").lower() else (txt or ttl))
    return len(items), [n for n in names if n]

def _scroll_attachments_into_view(driver):
    try:
        area = driver.find_element(*ATTACHMENTS_AREA)
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", area)
        driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight;", area)
    except Exception:
        pass

def _tokenize_filename_for_match(path):
    base = os.path.basename(path); name, _ = os.path.splitext(base); core = name.strip()
    return [core.lower()] if len(core) <= 10 else [core[:12].lower(), core[-10:].lower()]

def _wait_upload_settled(driver, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        _scroll_attachments_into_view(driver)
        if not driver.find_elements(*UPLOAD_PROGRESS_ANY):
            return True
        time.sleep(0.4)
    return False

def _wait_for_file_attached(driver, path, before_count, timeout=45):
    want = before_count + 1
    tokens = _tokenize_filename_for_match(path)
    end = time.time() + timeout
    while time.time() < end:
        _scroll_attachments_into_view(driver)
        cnt, names = _attachments_state(driver)
        if cnt >= want: return True
        ln = [n.lower() for n in names]
        if any(any(tok in n for tok in tokens) for n in ln): return True
        time.sleep(0.4)
    _wait_upload_settled(driver, timeout=5)
    return False

def click_attach_and_upload(driver, wait, file_paths):
    print("· Attaching files…")
    btn = wait.until(EC.element_to_be_clickable(BTN_ATTACH))
    try: driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
    except Exception: pass
    safe_click(driver, btn)
    try:
        pop_item = WebDriverWait(driver, 8).until(EC.element_to_be_clickable(POPOVER_ATTACH_FILES))
        safe_click(driver, pop_item)
    except TimeoutException:
        pass

    def find_file_input():
        inputs = driver.find_elements(*ATTACHMENT_FILE_INPUTS)
        return inputs[-1] if inputs else None

    for p in file_paths:
        if not os.path.isfile(p): raise FileNotFoundError(p)
        # ensure input exists
        t_end = time.time() + 10
        file_input = None
        while time.time() < t_end and not file_input:
            file_input = find_file_input()
            if not file_input:
                safe_click(driver, btn)
                try:
                    pi = WebDriverWait(driver, 3).until(EC.element_to_be_clickable(POPOVER_ATTACH_FILES))
                    safe_click(driver, pi)
                except TimeoutException:
                    pass
                time.sleep(0.2)
        if not file_input:
            raise RuntimeError("Could not locate file input after 'Attach files'.")
        # send the file path
        before_cnt, _ = _attachments_state(driver)
        try:
            file_input.send_keys(p)
        except Exception:
            time.sleep(0.4); file_input = find_file_input(); file_input.send_keys(p)
        ok = _wait_for_file_attached(driver, p, before_cnt, timeout=45)
        _wait_upload_settled(driver, timeout=15)
        if not ok:
            cnt, names = _attachments_state(driver)
            raise TimeoutException(f"Attachment did not appear in time: {os.path.basename(p)}; seen={names} (count={cnt})")
        print(f"  ✓ Attached: {os.path.basename(p)}")

def send_email(driver, wait):
    print("· Sending…")
    _wait_upload_settled(driver, timeout=20)
    if EXTRA_SEND_DELAY_SEC > 0:
        time.sleep(EXTRA_SEND_DELAY_SEC)
    snd = wait.until(EC.element_to_be_clickable(BTN_SEND))
    try: driver.execute_script("arguments[0].scrollIntoView({block:'center'});", snd)
    except Exception: pass
    if not safe_click(driver, snd):
        try:
            driver.execute_script("arguments[0].click();", snd)
        except Exception:
            try:
                driver.find_element(*EDITOR).click()
                if sys.platform == "darwin":
                    driver.find_element(*EDITOR).send_keys(Keys.COMMAND, Keys.ENTER)
                else:
                    driver.find_element(*EDITOR).send_keys(Keys.CONTROL, Keys.ENTER)
            except Exception:
                raise
    time.sleep(3)
    print("✓ Sent (check Sent folder).")

def wait_composer_closed(driver, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        if not driver.find_elements(*COMPOSER_FLYOUT):
            return True
        time.sleep(0.3)
    return False

# ---------- MAIN ----------
def main():
    driver = None
    try:
        driver = build_driver()
        driver.set_page_load_timeout(PAGELOAD_TIMEOUT)
        wait = WebDriverWait(driver, WAIT_TIMEOUT)
        apply_stealth(driver)

        if USE_CURRENT_TAB:
            if WAIT_FOR_MANUAL_NAV:
                input("\nOpen the Titan mailbox tab and bring it FRONT (already logged in), then press Enter here… ")
            else:
                driver.get(SSO_URL)
        else:
            driver.switch_to.new_window("tab"); driver.get(SSO_URL)

        dismiss_godaddy_anomaly(driver)
        try:
            if "sso.godaddy.com" in driver.current_url.lower():
                wait.until(EC.presence_of_element_located(SEL_USERNAME)).clear()
                driver.find_element(*SEL_USERNAME).send_keys(EMAIL)
                wait.until(EC.presence_of_element_located(SEL_PASSWORD)).clear()
                driver.find_element(*SEL_PASSWORD).send_keys(PASSWORD)
                sign_btn = wait.until(EC.element_to_be_clickable(SEL_SIGNIN_BTN))
                safe_click(driver, sign_btn)
                try:
                    wait.until(EC.presence_of_element_located(SEL_VERIFY_HEADER_XPATH))
                    try:
                        radio = wait.until(EC.presence_of_element_located(SEL_RADIO_ADMIN))
                        safe_click(driver, radio)
                    except TimeoutException:
                        label = (By.XPATH, "//label[@for='login-pass-EMAIL_CODE_TO_YOUR_GODADDY_ACCOUNT']")
                        safe_click(driver, wait.until(EC.element_to_be_clickable(label)))
                    send_btn = wait.until(EC.element_to_be_clickable(SEL_SEND_CODE_BTN_XPATH))
                    safe_click(driver, send_btn)
                    otp = input("\nEnter the 6-digit OTP emailed to the account administrator: ").strip()
                    if not (otp.isdigit() and len(otp) == 6):
                        raise ValueError("OTP must be exactly 6 digits.")
                    otp_input = wait.until(EC.presence_of_element_located(SEL_OTP_INPUT))
                    otp_input.clear(); otp_input.send_keys(otp)
                    verify_btn = wait.until(EC.element_to_be_clickable(SEL_VERIFY_CODE_BTN))
                    safe_click(driver, verify_btn)
                    end=time.time()+90
                    while time.time()<end and "sso.godaddy.com" in driver.current_url.lower(): time.sleep(1)
                    time.sleep(8)
                except TimeoutException:
                    pass
        except Exception:
            pass

        # ==== Compose & Send: ALL recipients ====
        recipients = [TEST_RECIPIENT] if TEST_MODE else read_all_emails_from_excel(EXCEL_PATH)
        total = len(recipients)
        for idx, recipient in enumerate(recipients, 1):
            print(f"\n=== {idx}/{total} ===")
            try:
                open_composer(driver, wait)
                fill_recipient(driver, wait, recipient)
                fill_subject(driver, wait, SUBJECT_LINE)
                clear_editor_and_type(driver, wait, MESSAGE_TEXT)
                click_attach_and_upload(driver, wait, ATTACH_PATHS)
                send_email(driver, wait)
                # ensure composer closes before next
                wait_composer_closed(driver, timeout=20)
                if COOLDOWN_BETWEEN_EMAILS_SEC > 0:
                    time.sleep(COOLDOWN_BETWEEN_EMAILS_SEC)
            except Exception as e:
                print(f"!! Failed for {recipient}: {e}")
                traceback.print_exc()
                # attempt to recover: close composer if still open (Esc)
                try:
                    if driver.find_elements(*COMPOSER_FLYOUT):
                        driver.find_element(*EDITOR).send_keys(Keys.ESCAPE)
                        wait_composer_closed(driver, timeout=5)
                except Exception:
                    pass
                # continue to next recipient

        print("\nDone. TEST_MODE =", TEST_MODE, "| Total sent/attempted:", total)

    except Exception as e:
        print(f"\nError: {e}")
        traceback.print_exc()
    finally:
        if driver is not None and not ATTACH_TO_EXISTING and not LEAVE_TAB_OPEN:
            try: driver.quit()
            except Exception: pass

if __name__ == "__main__":
    main()

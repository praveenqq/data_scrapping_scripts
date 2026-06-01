# ‼️ Use responsibly and in compliance with LinkedIn's Terms of Service.

import os, time, random, traceback, argparse, pandas as pd

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import (
    NoSuchElementException, TimeoutException, StaleElementReferenceException,
    ElementClickInterceptedException, WebDriverException, NoSuchWindowException
)

# ───────────────────────── CONFIG (defaults) ─────────────────────────
EMAIL = os.getenv("LI_EMAIL", "kpravin627@gmail.com")
PASS  = os.getenv("LI_PASS",  "800604133Prav@")

EXCEL_FILE = "linkedin_sent_messages_new.xlsx"
MESSAGE = (
    "Hi! This is Praveen from Printila 👋\n"
    "We handle custom merch & office essentials for events, teams, and onboarding—designed & delivered fast 🚀\n"
    "If you have any upcoming requirements, share your contact and we'll send a catalog, pricing & capability deck.\n"
    "You can also reach us at +91 9717939643 or praveen@printila.in"
)

TEST_DEFAULT = False
HEADLESS_DEFAULT = False
IS_TESTING_DEFAULT = False   # keep test flow OFF

MAX_SCROLLS = 200
SCROLL_PAUSE_MIN = 3.0
SCROLL_PAUSE_MAX = 5.5
STABLE_CHECKS_REQUIRED = 3
MIN_VISIBLE_CARDS_BEFORE_CLICK = 8

def human_sleep(a=1.2, b=2.0): time.sleep(random.uniform(a, b))
def gentle_pause(): time.sleep(random.uniform(SCROLL_PAUSE_MIN, SCROLL_PAUSE_MAX))
def after_click_pause(): time.sleep(random.uniform(2.2, 3.8))
def after_send_pause(): time.sleep(random.uniform(4.5, 7.0))
def between_chats_pause(): time.sleep(random.uniform(5.0, 9.0))
def maybe_long_break(n):
    t = maybe_long_break.__dict__.setdefault("next_at", random.randint(3, 6))
    if n >= t:
        pause = random.uniform(45, 120)
        print(f"Taking a longer break for ~{pause:.1f}s…")
        time.sleep(pause)
        maybe_long_break.__dict__["next_at"] = n + random.randint(3, 6)

# ────────────────────── Helpers ──────────────────────
def accept_overlays(driver):
    for xp in [
        "//button[contains(.,'Accept') and contains(.,'cookies')]",
        "//button[contains(.,'Allow all')]",
        "//button[contains(.,'Dismiss')]",
        "//button[contains(.,'Agree')]",
        "//button[contains(.,'Got it')]",
        "//button[contains(.,'Close')]",
    ]:
        try:
            WebDriverWait(driver, 2).until(EC.element_to_be_clickable((By.XPATH, xp))).click()
            human_sleep(0.2, 0.6)
        except Exception:
            pass

def detect_restriction_or_captcha(driver):
    if any(k in driver.current_url for k in ("checkpoint/challenge", "captcha")): return True
    try:
        for h in driver.find_elements(By.TAG_NAME, "h1"):
            t = (h.text or "").strip().lower()
            if any(k in t for k in ("verify","challenge","unusual activity")): return True
    except Exception: pass
    return False

def wait_until_captcha_cleared(driver, note=""):
    if not detect_restriction_or_captcha(driver): return
    print("\n⚠️ Challenge detected. Solve it in the browser, then press ENTER here…", note)
    try: input()
    except Exception: pass
    time.sleep(3)

def js_click(driver, el): driver.execute_script("arguments[0].click();", el)
def topmost_click(driver, el):
    driver.execute_script("""
    const el = arguments[0];
    const r = el.getBoundingClientRect();
    const x = r.left + r.width/2, y = r.top + r.height/2;
    const t = document.elementFromPoint(x, y);
    if (t) t.click();
    """, el)
def safe_click(driver, el):
    try: el.click(); return
    except (ElementClickInterceptedException, WebDriverException): pass
    try: js_click(driver, el); return
    except Exception: pass
    try: topmost_click(driver, el); return
    except Exception:
        ActionChains(driver).move_to_element(el).pause(0.3).click().perform()

def scroll_into_view_center(driver, el):
    driver.execute_script("arguments[0].scrollIntoView({block:'center', inline:'nearest'});", el)

# Excel helpers
def load_or_create_excel():
    if os.path.exists(EXCEL_FILE):
        try: return pd.read_excel(EXCEL_FILE)
        except Exception: pass
    return pd.DataFrame(columns=["Company Name","Message Sent","Timestamp","Confirmed"])
def append_and_save(df, company, confirmed):
    new = pd.DataFrame({
        "Company Name":[company],
        "Message Sent":[MESSAGE],
        "Timestamp":[time.strftime("%Y-%m-%d %H:%M:%S")],
        "Confirmed":[bool(confirmed)]
    })
    df = pd.concat([df, new], ignore_index=True)
    df.to_excel(EXCEL_FILE, index=False)
    return df

# ────────────────────── Selectors ──────────────────────
OVERLAY_SCROLL_SEL = "section.msg-overlay-list-bubble__content--scrollable, .msg-overlay-list-bubble__content--scrollable"
CARD_SEL = ".msg-conversation-listitem__link.msg-overlay-list-bubble__convo-item--v2, .msg-conversation-listitem__link"
NAME_SEL = ".msg-conversation-listitem__participant-names .truncate, .msg-conversation-listitem__participant-names"

ACTIVE_BUBBLE_SEL = ".msg-overlay-conversation-bubble--is-active"

CLOSE_ICON_JS = """
const bubble = arguments[0];
const iconUse = bubble.querySelector('button .artdeco-button__icon use[href="#close-small"]');
if (iconUse) return iconUse.closest('button');
const altClose = bubble.querySelector('button[aria-label^="Close your conversation"]');
if (altClose) return altClose;
const byText = [...bubble.querySelectorAll('button')].find(b => (b.textContent||'').trim().startsWith('Close your conversation'));
return byText || null;
"""

MSG_ITEM_SEL = "li.msg-s-message-list__event"
SENT_TICK_SEL = ".msg-s-event-with-indicator__sending-indicator--sent, [data-test-msg-cross-pillar-message-sending-indicator-presenter__sending-indicator--sent]"
TEXTAREA_SEL = "div.msg-form__contenteditable[contenteditable='true']"
SEND_BTN_SEL = "button.msg-form__send-button"

def overlay_is_open(driver):
    try:
        els = driver.find_elements(By.CSS_SELECTOR, OVERLAY_SCROLL_SEL)
        return any(e.is_displayed() for e in els)
    except Exception:
        return False

def open_overlay(driver, wait):
    if overlay_is_open(driver): return True
    accept_overlays(driver); human_sleep(0.6, 1.2)
    targets = [
        ".msg-overlay-list-bubble .msg-overlay-bubble-header__badge-container",
        ".msg-overlay-bubble-header__badge-container",
        ".msg-overlay-list-bubble header .msg-overlay-bubble-header__details",
        ".msg-overlay-bubble-header__details",
        "a[data-test-global-nav-link='messaging']",
        "button#msg-overlay-list-bubble-header__button",
    ]
    for sel in targets:
        try:
            cand = wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, sel)))
            visible = [e for e in cand if e.is_displayed()]
            if not visible: continue
            el = visible[0]
            scroll_into_view_center(driver, el)
            wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, sel)))
            safe_click(driver, el)
            after_click_pause()
            if overlay_is_open(driver): return True
        except Exception:
            continue
    try:
        link = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, 'a[data-test-global-nav-link="messaging"]')))
        safe_click(driver, link)
        wait.until(EC.url_contains("/messaging"))
        human_sleep(1.2, 2.2)
        return overlay_is_open(driver)
    except Exception:
        return overlay_is_open(driver)

def get_overlay_cards(driver): return driver.find_elements(By.CSS_SELECTOR, CARD_SEL)

def extract_company_name_from_card(card):
    try:
        try: name_el = card.find_element(By.CSS_SELECTOR, NAME_SEL)
        except NoSuchElementException:
            return (card.get_attribute("aria-label") or "Unknown").strip() or "Unknown"
        name = (name_el.text or "").strip()
        return name or "Unknown"
    except Exception:
        return "Unknown"

# ─────────────── Stable key + snapshot to avoid skipping ───────────────
def get_card_key(card):
    for attr in ["data-conversation-id", "href", "data-urn", "id", "data-test-conversation-id", "data-control-name"]:
        v = card.get_attribute(attr)
        if v: return f"{attr}:{v}"
    # last-ditch: combine name + aria-label (less unique but works in practice)
    name = extract_company_name_from_card(card)
    aria = (card.get_attribute("aria-label") or "").strip()
    return f"name:{name}|aria:{aria}"

def collect_snapshot_bottom_up(driver):
    cards = get_overlay_cards(driver)
    snapshot = []
    for c in cards[::-1]:  # bottom → top
        snapshot.append({"key": get_card_key(c), "name": extract_company_name_from_card(c)})
    return snapshot

def find_card_by_key(driver, key, name_hint=None):
    cards = get_overlay_cards(driver)
    for c in cards:
        if get_card_key(c) == key:
            return c
    if name_hint:
        cand = [c for c in cards if extract_company_name_from_card(c) == name_hint]
        if cand: return cand[-1]  # bottom-most among same names
    return None

def get_active_bubble(driver):
    try:
        bubbles = driver.find_elements(By.CSS_SELECTOR, ACTIVE_BUBBLE_SEL)
        for b in bubbles:
            if b.is_displayed(): return b
    except Exception: pass
    return None

def get_bubble_msg_count(bubble):
    try: return len(bubble.find_elements(By.CSS_SELECTOR, MSG_ITEM_SEL))
    except Exception: return 0

def get_bubble_composer(bubble, wait):
    return wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, f"{ACTIVE_BUBBLE_SEL} {TEXTAREA_SEL}")))

def get_bubble_send_button(bubble):
    try: return bubble.find_element(By.CSS_SELECTOR, SEND_BTN_SEL)
    except Exception: return None

def composer_is_empty(el):
    try:
        txt = (el.text or "").strip()
        html = (el.get_attribute("innerHTML") or "").strip().lower()
        if txt == "": return True
        if html in ("<p><br></p>", "<br>", "<p>&nbsp;</p>"): return True
    except Exception: pass
    return False

# ────────────────────── Rich typing ──────────────────────
def insert_text_like_user(driver, el, text):
    driver.execute_script("""
        const el = arguments[0];
        const txt = arguments[1];
        el.focus();
        const range = document.createRange();
        range.selectNodeContents(el);
        range.collapse(false);
        const sel = window.getSelection();
        sel.removeAllRanges();
        sel.addRange(range);
        document.execCommand('selectAll', false, null);
        document.execCommand('insertText', false, '');
        document.execCommand('insertText', false, txt);
        el.dispatchEvent(new InputEvent('input', {bubbles:true, inputType:'insertText', data: txt}));
        el.dispatchEvent(new KeyboardEvent('keyup', {key:' ', code:'Space', bubbles:true}));
        el.dispatchEvent(new Event('change', {bubbles:true}));
    """, el, text)

def light_nudge_no_clear(el):
    try:
        el.click(); el.send_keys(" "); time.sleep(0.05); el.send_keys(Keys.BACKSPACE)
    except Exception: pass

def button_is_enabled(btn):
    try:
        if not btn or not btn.is_displayed(): return False
        disabled_attr = btn.get_attribute("disabled")
        aria_disabled = btn.get_attribute("aria-disabled")
        return (not disabled_attr) and (aria_disabled not in ("true", ""))
    except Exception: return False

def wait_send_button_enabled(bubble, timeout=12):
    end = time.time() + timeout
    while time.time() < end:
        btn = get_bubble_send_button(bubble)
        if button_is_enabled(btn): return btn
        time.sleep(0.2)
    return None

def wait_sent_confirmation_in_bubble(bubble, prev_count, typed_snippet, timeout=25):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if bubble.find_elements(By.CSS_SELECTOR, SENT_TICK_SEL): return True
            now = get_bubble_msg_count(bubble)
            if now > prev_count: return True
            comp = bubble.find_element(By.CSS_SELECTOR, TEXTAREA_SEL)
            if composer_is_empty(comp): return True
            ev = bubble.find_elements(By.CSS_SELECTOR, MSG_ITEM_SEL)
            if ev:
                last = ev[-1].text or ""
                if typed_snippet.strip() and typed_snippet.strip()[:20] in last: return True
        except StaleElementReferenceException: pass
        except Exception: pass
        time.sleep(0.4)
    return False

def close_active_overlay_chat_bubble(driver):
    try:
        bubble = get_active_bubble(driver)
        if not bubble: return False
        btn = driver.execute_script(CLOSE_ICON_JS, bubble)
        if btn:
            safe_click(driver, btn)
            human_sleep(0.4, 0.9)
            return True
    except Exception: pass
    return False

def scroll_until_fully_loaded(driver, wait, scrollable_sel_candidates):
    scrollable = None
    for sel in scrollable_sel_candidates:
        try:
            scrollable = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, sel)))
            break
        except Exception:
            continue
    if not scrollable: raise TimeoutException("No scrollable conversation list found")
    stable_loops, last_height, last_count = 0, -1, -1
    for i in range(MAX_SCROLLS):
        driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scrollable)
        gentle_pause()
        try: new_height = driver.execute_script("return arguments[0].scrollHeight", scrollable)
        except NoSuchWindowException: raise
        cards = get_overlay_cards(driver); new_count = len(cards)
        changed = (new_height != last_height) or (new_count != last_count)
        stable_loops = 0 if changed else stable_loops + 1
        last_height, last_count = new_height, new_count
        if i % 6 == 0 and i > 0:
            try:
                driver.execute_script("arguments[0].scrollTop = arguments[0].scrollTop - 250", scrollable)
                human_sleep(0.7, 1.1)
                driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight", scrollable)
            except NoSuchWindowException: raise
        if stable_loops >= STABLE_CHECKS_REQUIRED:
            print(f"List stabilized after {i+1} scrolls. Cards loaded = {new_count}.")
            break
    return scrollable

def ensure_window_and_overlay(driver, wait):
    try: _ = driver.current_window_handle
    except Exception:
        handles = []
        try: handles = driver.window_handles
        except Exception: pass
        if handles:
            try: driver.switch_to.window(handles[0])
            except Exception: pass
        else:
            raise NoSuchWindowException("No browser window handles available")
    if not overlay_is_open(driver): open_overlay(driver, wait)

# ────────────────────── Message sending core ──────────────────────
def send_message_in_active_bubble(driver, wait, text):
    bubble = get_active_bubble(driver)
    if not bubble: raise TimeoutException("Active message bubble not found")
    comp = get_bubble_composer(bubble, wait)
    prev = get_bubble_msg_count(bubble)
    light_nudge_no_clear(comp)
    insert_text_like_user(driver, comp, text)
    light_nudge_no_clear(comp)
    btn = wait_send_button_enabled(bubble, timeout=12)
    if not btn:
        try: comp.send_keys("x"); comp.send_keys(Keys.BACKSPACE)
        except Exception: pass
        btn = wait_send_button_enabled(bubble, timeout=6)
    if not btn:
        print("⚠️ Send button never enabled; trying ENTER")
        try: comp.send_keys(Keys.ENTER)
        except Exception: pass
        after_send_pause()
        return wait_sent_confirmation_in_bubble(bubble, prev, text[:50], timeout=15)
    try: safe_click(driver, btn)
    except Exception: pass
    if not wait_sent_confirmation_in_bubble(bubble, prev, text[:50], timeout=8):
        try: driver.execute_script("arguments[0].click();", btn)
        except Exception: pass
        if not wait_sent_confirmation_in_bubble(bubble, prev, text[:50], timeout=8):
            try:
                form = bubble.find_element(By.CSS_SELECTOR, "form.msg-form")
                driver.execute_script("arguments[0].requestSubmit ? arguments[0].requestSubmit() : arguments[0].submit();", form)
            except Exception: pass
    after_send_pause()
    return wait_sent_confirmation_in_bubble(bubble, prev, text[:50], timeout=25)

# (test flow kept for reference but unused)
def testing_first_chat_flow(driver, wait, message):  # UNUSED
    try:
        cards = get_overlay_cards(driver)
        if not cards: print("No cards visible for testing."); return False, None
        card = cards[0]
        scroll_into_view_center(driver, card)
        name = extract_company_name_from_card(card)
        print(f"[isTesting] Trying first chat: {name}")
        safe_click(driver, card)
        after_click_pause(); accept_overlays(driver)
        ok = send_message_in_active_bubble(driver, wait, message)
        print(f"[isTesting] Send result for '{name}': {ok}")
        closed = close_active_overlay_chat_bubble(driver)
        if not closed: print("[isTesting] Could not close bubble (continue anyway)")
        return ok, name
    except Exception as e:
        print(f"[isTesting] Failed with error: {e}")
        return False, None

# ────────────────────── MAIN ──────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--istesting", action="store_true", help="Start in isTesting mode")
    parser.add_argument("--max", type=int, default=0, help="Max messages to send this run (0 = unlimited)")
    args = parser.parse_args()

    TEST = bool(args.test) if args.test is not None else TEST_DEFAULT
    HEADLESS = bool(args.headless) if args.headless is not None else HEADLESS_DEFAULT
    isTesting = bool(args.istesting) or IS_TESTING_DEFAULT

    if not EMAIL or not PASS:
        raise SystemExit("Set LI_EMAIL and LI_PASS environment variables.")

    opts = Options()
    if HEADLESS: opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox"); opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-features=CalculateNativeWinOcclusion")
    opts.add_argument("--disable-backgrounding-occluded-windows")
    opts.add_argument("--no-first-run"); opts.add_argument("--disable-notifications")
    opts.add_argument("--window-size=1400,900")

    driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=opts)
    wait = WebDriverWait(driver, 25)

    df = load_or_create_excel()
    processed = set(df["Company Name"].tolist()) if "Company Name" in df.columns else set()
    sent_counter = 0
    total_sent_this_run = 0
    max_to_send = max(0, int(args.max))

    try:
        # Login
        driver.get("https://www.linkedin.com/login")
        wait.until(EC.presence_of_element_located((By.ID, "username"))).send_keys(EMAIL)
        wait.until(EC.presence_of_element_located((By.ID, "password"))).send_keys(PASS)
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']"))).click()
        wait.until(EC.url_contains("/feed"))
        accept_overlays(driver); human_sleep(1.8, 2.6)
        wait_until_captcha_cleared(driver, "(after login)")

        # Home
        driver.get("https://www.linkedin.com/feed/")
        human_sleep(2.2, 3.6)

        # Open overlay
        if open_overlay(driver, wait):
            print("✅ Messaging overlay is open.")
        else:
            print("⚠️ Proceeding without overlay (messaging page fallback).")

        # Ensure list fully loaded, then take a bottom→top snapshot (stable order)
        scrollable = scroll_until_fully_loaded(
            driver, wait,
            scrollable_sel_candidates=[OVERLAY_SCROLL_SEL, ".msg-conversations-container__conversations-list"]
        )
        snapshot = collect_snapshot_bottom_up(driver)
        print(f"Snapshot captured: {len(snapshot)} conversations (bottom→top).")

        # Optional: top-of-list stop word
        stop_name = "Pinnacle Technology"

        for entry in snapshot:
            if max_to_send and total_sent_this_run >= max_to_send:
                print(f"Reached max send limit for this run: {max_to_send}"); break

            ensure_window_and_overlay(driver, wait)

            name = entry["name"]
            key  = entry["key"]

            if name.strip() == stop_name:
                print("Reached stopping point. Halting."); break

            if name in processed:
                print(f"Skipping already processed: {name}")
                continue

            card = find_card_by_key(driver, key, name_hint=name)
            if not card:
                print(f"Could not re-find card for: {name}. Skipping.")
                continue

            try:
                scroll_into_view_center(driver, card); human_sleep(1.0, 1.6)
                print(f"→ Sending to (bottom→up order): {name}")
                safe_click(driver, card)
                after_click_pause()
                accept_overlays(driver)
                wait_until_captcha_cleared(driver, f"(chat with {name})")

                ok = send_message_in_active_bubble(driver, wait, MESSAGE)
                if ok:
                    df = append_and_save(df, name, confirmed=True)
                    processed.add(name); sent_counter += 1; total_sent_this_run += 1
                    print(f"✅ Confirmed sent to: {name}")
                else:
                    df = append_and_save(df, name, confirmed=False)
                    print(f"⚠️ Not confirmed (logged): {name}")

                if not close_active_overlay_chat_bubble(driver):
                    print("⚠️ Could not close bubble (continuing)")

                between_chats_pause(); maybe_long_break(sent_counter)

            except (NoSuchWindowException, WebDriverException) as e:
                print(f"⚠️ Window issue on '{name}': {e}. Attempting recovery…")
                try:
                    ensure_window_and_overlay(driver, wait); time.sleep(1.5); continue
                except Exception as inner:
                    print(f"❌ Could not recover window: {inner}")
                    df.to_excel(EXCEL_FILE, index=False); break
            except (NoSuchElementException, TimeoutException, StaleElementReferenceException) as e:
                print(f"Error on '{name}': {e}. Skipping.")
                df.to_excel(EXCEL_FILE, index=False); continue

    except KeyboardInterrupt:
        print("\nInterrupted. Saving checkpoint."); df.to_excel(EXCEL_FILE, index=False)
    except Exception as e:
        print(f"Critical error: {e}"); traceback.print_exc(); df.to_excel(EXCEL_FILE, index=False)
    finally:
        try: driver.quit()
        except Exception: pass

if __name__ == "__main__":
    main()

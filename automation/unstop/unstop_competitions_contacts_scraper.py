

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unstop.com – competitions contacts scraper (Selenium)
One-command run, with hardcoded credentials and the exact DOM flow you provided:
Home → Login → enter email/pwd → Login → Competitions → Find Competitions →
Filter dropdown "Competitions" → hover "Competitions" → click "Cultural Events" →
scroll left list and click tiles → extract contacts from right pane → CSV.

Run:
  python3 unstop_competitions_contacts_scraper.py
"""

from __future__ import annotations
import csv
import os
import random
import re
import time
from typing import Dict, List, Optional, Set, Tuple

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver import ActionChains
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    WebDriverException,
    StaleElementReferenceException,
)

from webdriver_manager.chrome import ChromeDriverManager


# ───────────────────────── HARDCODED CONFIG ─────────────────────────
UNSTOP_EMAIL = "praveenzip2@gmail.com"
UNSTOP_PASSWORD = "800604133App@"

OUT_CSV = "unstop_contacts.csv"
HEADLESS = False        # set True if you want headless
SLOW_MODE = True        # human-like pacing and jitter
LIMIT: Optional[int] = None  # stop after N events that had contacts

SPEED = 1.75 if SLOW_MODE else 1.0
RAN = random.Random()

STATE_LIKE = {
    'Andhra Pradesh','Arunachal Pradesh','Assam','Bihar','Chhattisgarh','Goa','Gujarat','Haryana',
    'Himachal Pradesh','Jharkhand','Karnataka','Kerala','Madhya Pradesh','Maharashtra','Manipur',
    'Meghalaya','Mizoram','Nagaland','Odisha','Punjab','Rajasthan','Sikkim','Tamil Nadu','Telangana',
    'Tripura','Uttar Pradesh','Uttarakhand','West Bengal','Delhi','Jammu and Kashmir','Ladakh',
    'Puducherry','Chandigarh','Andaman and Nicobar Islands',
    'Dadra and Nagar Haveli and Daman and Diu','Lakshadweep'
}

HEADERS = [
    'event_id','event_title','institute','city','state','country',
    'contact_name','contact_phone','contact_email','event_url'
]


# ───────────────────────── TIMING HELPERS ─────────────────────────
def human_sleep(a=0.8, b=1.8): time.sleep(RAN.uniform(a, b) * SPEED)
def after_load(a=1.0, b=2.0): time.sleep(RAN.uniform(a, b) * SPEED)
def long_break(every_min=4, every_max=8):
    n = long_break.__dict__.setdefault("next_at", RAN.randint(every_min, every_max))
    cnt = long_break.__dict__.setdefault("count", 0) + 1
    long_break.__dict__["count"] = cnt
    if cnt >= n:
        pause = RAN.uniform(20, 45)
        print(f"⏸️  Long pacing break ~{pause:.1f}s…")
        time.sleep(pause)
        long_break.__dict__["next_at"] = cnt + RAN.randint(every_min, every_max)


# ───────────────────────── DRIVER ─────────────────────────
def make_driver(headless: bool) -> webdriver.Chrome:
    opts = ChromeOptions()
    if headless:
        opts.add_argument('--headless=new')
    opts.add_argument('--disable-gpu')
    opts.add_argument('--no-sandbox')
    opts.add_argument('--window-size=1400,1000')
    opts.add_argument('--lang=en-US')
    opts.add_experimental_option('excludeSwitches', ['enable-automation'])
    opts.add_experimental_option('useAutomationExtension', False)

    driver = webdriver.Chrome(
        service=ChromeService(ChromeDriverManager().install()),
        options=opts
    )
    try:
        driver.execute_cdp_cmd(
            "Page.addScriptToEvaluateOnNewDocument",
            {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"}
        )
    except Exception:
        pass
    driver.set_page_load_timeout(90)
    return driver


# ───────────────────────── UTILITIES ─────────────────────────
def js_click(driver: webdriver.Chrome, el) -> None:
    try:
        driver.execute_script("arguments[0].click()", el)
    except Exception:
        try: el.click()
        except Exception: pass

def safe_find(driver: webdriver.Chrome, xpath: str, timeout: int = 20):
    return WebDriverWait(driver, int(timeout * SPEED)).until(EC.presence_of_element_located((By.XPATH, xpath)))

def safe_click(driver: webdriver.Chrome, xpath: str, timeout: int = 20, scroll_into_view=True):
    el = WebDriverWait(driver, int(timeout * SPEED)).until(EC.element_to_be_clickable((By.XPATH, xpath)))
    if scroll_into_view:
        try: driver.execute_script('arguments[0].scrollIntoView({block:"center"})', el)
        except Exception: pass
    human_sleep(0.15, 0.45)
    try: el.click()
    except WebDriverException: js_click(driver, el)
    return el

def accept_overlays(driver: webdriver.Chrome):
    xpaths = [
        "//button[contains(.,'Accept') and contains(.,'cookies')]",
        "//button[contains(.,'Allow all')]",
        "//button[contains(.,'Agree')]",
        "//button[contains(.,'Consent')]",
        "//button[contains(.,'Got it')]",
        "//button[contains(.,'Close')]",
        "//span[normalize-space()='Accept']/ancestor::button",
    ]
    for xp in xpaths:
        try:
            el = WebDriverWait(driver, int(2*SPEED)).until(EC.element_to_be_clickable((By.XPATH, xp)))
            js_click(driver, el); human_sleep(0.2, 0.5)
        except Exception:
            pass

def dismiss_profile_nudge_if_any(driver: webdriver.Chrome):
    # That "What's your niche?" nudge you pasted
    try:
        cancel_btn = driver.find_elements(By.XPATH, "//div[contains(@class,'nudge')]//button[.//span[normalize-space()='Cancel']]")
        if cancel_btn:
            js_click(driver, cancel_btn[0]); after_load(0.3, 0.8)
    except Exception:
        pass


# ───────────────────────── LOGIN (matching your DOM) ─────────────────────────
def login(driver: webdriver.Chrome, email: str, password: str, timeout: int = 60):
    driver.get("https://unstop.com/")
    after_load(1.0, 1.8)
    accept_overlays(driver)

    # Click the Login DIV button in header
    # <div class="login_btn ..."> Login </div>
    safe_click(driver, "//div[contains(@class,'login_btn') and normalize-space()='Login']", timeout=30)
    after_load(0.8, 1.4)

    # Email + Password fields (exact ids you gave)
    email_el = safe_find(driver, "//input[@id='email' and @type='email' and @name='email']", timeout=30)
    email_el.clear(); email_el.send_keys(email); human_sleep(0.2, 0.5)

    pwd_el = safe_find(driver, "//input[@id='pwd' and @type='password' and @name='password']", timeout=30)
    pwd_el.clear(); pwd_el.send_keys(password); human_sleep(0.2, 0.5)

    # Login button:
    # <button type="submit" apptranslate="login" class="submit_btn ... gtm_login_btn ...">
    login_btn_xpath = ("//button[@type='submit' and contains(@class,'gtm_login_btn') "
                       "and .//span[contains(@class,'btn-content') and normalize-space()='Login']]")
    try:
        safe_click(driver, login_btn_xpath, timeout=20)
    except TimeoutException:
        # Fall back to pressing Enter in the password field
        pwd_el.send_keys(Keys.ENTER)

    # Wait for avatar or disappearance of email field
    def logged_in(d):
        try:
            if d.find_elements(By.XPATH, "//*[@id='user-avatar' or contains(@class,'user_avatar')]"):
                return True
        except Exception:
            pass
        try:
            d.find_element(By.XPATH, "//input[@id='email']")
            return False
        except NoSuchElementException:
            return True

    WebDriverWait(driver, int(40*SPEED)).until(lambda d: logged_in(d))
    after_load(1.0, 1.6)
    dismiss_profile_nudge_if_any(driver)


# ───────────────────────── NAVIGATE & APPLY FILTERS (your exact flow) ─────────────────────────
def open_competitions_and_filter(driver: webdriver.Chrome):
    # Header nav → "Competitions"
    safe_click(driver, "//nav//a[@routerlink='/compete' or @aria-label='Browse Competitions' or normalize-space()='Competitions']", timeout=40)
    after_load(1.0, 1.8)
    accept_overlays(driver)
    dismiss_profile_nudge_if_any(driver)

    # "Find Competitions"
    safe_click(driver, "//span[@role='button' and normalize-space()='Find Competitions']", timeout=25)
    after_load(1.0, 1.6)

    # Filters container must appear
    safe_find(driver, "//div[@id='filters_element']", timeout=30)

    # Click the leftmost category dropdown that displays "Competitions"
    # <div class="selected_filter round-btn filled"> Competitions <span>keyboard_arrow_down</span></div>
    cat_dropdown = safe_click(
        driver,
        "//div[@id='filters_element']//div[contains(@class,'selected_filter') and contains(@class,'filled') and contains(normalize-space(.),'Competitions')]",
        timeout=25
    )
    after_load(0.6, 1.2)

    # Hover "Competitions" item inside the dropdown list to open the sub-filter flyout
    # It’s under .core-filter-list ... .filter_item .txt contains 'Competitions'
    comp_item_txt = safe_find(
        driver,
        "//div[contains(@class,'core-filter-list')]//div[contains(@class,'filter_item')]//div[contains(@class,'txt')][normalize-space()='Competitions']",
        timeout=20
    )
    ActionChains(driver).move_to_element(comp_item_txt).pause(RAN.uniform(0.4, 0.9)).perform()
    after_load(0.6, 1.0)

    # In the sub-filter-list, click "Cultural Events"
    safe_click(
        driver,
        "//div[contains(@class,'sub-filter-list')]//div[contains(@class,'filter_item')][contains(normalize-space(.),'Cultural Events')]",
        timeout=20
    )
    after_load(1.0, 1.6)
    dismiss_profile_nudge_if_any(driver)


# ───────────────────────── LIST/SCROLL/CLICK TILES ─────────────────────────
def get_left_container(driver: webdriver.Chrome):
    try:
        return driver.find_element(By.XPATH, "//div[contains(@class,'user_list') and contains(@class,'custom-scrollbar')]")
    except Exception:
        return None

def scroll_left_lazy(driver: webdriver.Chrome, max_passes: int = 30, stagnation_rounds: int = 4):
    last_count = -1
    stagnant = 0
    for _ in range(max_passes):
        container = get_left_container(driver)
        if not container:
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            after_load(0.8, 1.4)
            continue

        try:
            tiles = container.find_elements(By.XPATH, ".//div[contains(@class,'single_profile') and starts-with(@id,'i_')]")
            count = len(tiles)
        except StaleElementReferenceException:
            human_sleep(0.3, 0.7)
            continue

        try:
            driver.execute_script('arguments[0].scrollTop = arguments[0].scrollHeight', container)
        except StaleElementReferenceException:
            pass

        after_load(0.8, 1.4)

        stagnant = stagnant + 1 if count == last_count else 0
        last_count = count if count != last_count else last_count
        if stagnant >= stagnation_rounds:
            break

def get_visible_tile_ids(driver: webdriver.Chrome) -> List[str]:
    container = get_left_container(driver)
    if not container: return []
    try:
        tiles = container.find_elements(By.XPATH, ".//div[contains(@class,'single_profile') and starts-with(@id,'i_')]")
        ids = []
        for t in tiles:
            try:
                tid = t.get_attribute('id') or ''
                if tid: ids.append(tid)
            except StaleElementReferenceException:
                continue
        return ids
    except StaleElementReferenceException:
        return []

def click_tile_by_id(driver: webdriver.Chrome, tid: str) -> bool:
    for _ in range(3):
        try:
            container = get_left_container(driver)
            if not container: return False
            el = container.find_element(By.ID, tid)
            driver.execute_script('arguments[0].scrollIntoView({block:"center"})', el)
            human_sleep(0.15, 0.4)
            try: el.click()
            except WebDriverException: js_click(driver, el)
            return True
        except (NoSuchElementException, StaleElementReferenceException):
            after_load(0.4, 0.9)
            continue
    return False


# ───────────────────────── EXTRACTORS ─────────────────────────
def parse_location_parts(text: str) -> Tuple[str, str, str]:
    parts = [p.strip() for p in text.split(',') if p.strip()]
    country = parts[-1] if parts else ''
    state = parts[-2] if len(parts) >= 2 else ''
    city = parts[-3] if len(parts) >= 3 else ''
    if country.lower() == 'india' and state and state not in STATE_LIKE:
        state = ''
    return city, state, country

def extract_current_event_info(driver: webdriver.Chrome) -> Dict[str, str]:
    title = institute = ''
    city = state = country = ''
    event_url = ''
    try:
        title = driver.find_element(
            By.XPATH, "//div[contains(@class,'right_bar')]//h2[contains(@class,'double-wrap') or contains(@class,'ttl') or self::h2]"
        ).text.strip()
    except Exception: pass

    try:
        institute = driver.find_element(
            By.XPATH, "//div[contains(@class,'right_bar')]//p[contains(@class,'')][1]"
        ).text.strip()
    except Exception: pass

    # Location text appears in the right pane around a 'location' section; fallback to any comma-triple string with 'India'
    try:
        loc = ""
        loc_candidates = driver.find_elements(By.XPATH, "//div[contains(@class,'right_bar')]//*[contains(text(),',')]")
        for c in loc_candidates:
            t = (c.text or "").strip()
            if 'India' in t and t.count(',') >= 1:
                loc = t
                break
        if loc:
            city, state, country = parse_location_parts(loc)
    except Exception:
        pass

    try:
        # the big logo link at top of right panel
        a = driver.find_element(By.XPATH, "//div[contains(@class,'right_bar')]//a[contains(@href,'/opportunity') or contains(@class,'listing_dt_logo-box')]")
        event_url = a.get_attribute('href') or ''
    except Exception:
        pass

    return {
        'event_title': title,
        'institute': institute,
        'city': city,
        'state': state,
        'country': country,
        'event_url': event_url,
    }

def extract_contacts(driver: webdriver.Chrome) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    # Right panel contacts header is typically "Contact the organisers"
    try:
        WebDriverWait(driver, int(6*SPEED)).until(EC.presence_of_element_located((
            By.XPATH, "//h3[contains(@class,'hdng') and contains(., 'Contact the organisers')]"
        )))
    except TimeoutException:
        return rows

    human_sleep(0.4, 0.9)
    try:
        items = driver.find_elements(By.XPATH, "//ul[contains(@class,'contact')]//li")
    except Exception:
        items = []

    for li in items:
        try:
            name = phone = email = ''
            try:
                name = li.find_element(By.XPATH, ".//div[contains(@class,'name')]").text.strip()
            except Exception: pass
            try:
                tel_a = li.find_element(By.XPATH, ".//a[starts-with(@href,'tel:')]")
                phone = re.sub(r"[^0-9+]", "", (tel_a.get_attribute('href') or '').replace('tel:', ''))
            except Exception: pass
            try:
                mail_a = li.find_element(By.XPATH, ".//a[starts-with(@href,'mailto:')]")
                email = (mail_a.get_attribute('href') or '').replace('mailto:', '').strip()
            except Exception: pass

            if name or phone or email:
                rows.append({'contact_name': name, 'contact_phone': phone, 'contact_email': email})
        except Exception:
            continue
    return rows


# ───────────────────────── CSV ─────────────────────────
def write_csv(path: str, rows: List[Dict[str, str]]) -> None:
    file_exists = os.path.isfile(path)
    with open(path, 'a', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=HEADERS)
        if not file_exists:
            w.writeheader()
        for r in rows:
            w.writerow(r)


# ───────────────────────── SCRAPE LOOP ─────────────────────────
def scrape_all(driver: webdriver.Chrome, out_csv: str, limit: Optional[int] = None) -> None:
    visited: Set[str] = set()
    saved_events = 0

    # ensure list visible & preloaded
    scroll_left_lazy(driver, max_passes=8, stagnation_rounds=3)

    last_seen = -1
    stagnant_cycles = 0

    while True:
        tile_ids = get_visible_tile_ids(driver)
        if not tile_ids:
            scroll_left_lazy(driver, max_passes=6, stagnation_rounds=3)
            tile_ids = get_visible_tile_ids(driver)
            if not tile_ids:
                break

        progressed = False
        for tid in tile_ids:
            if tid in visited:
                continue

            if not click_tile_by_id(driver, tid):
                visited.add(tid)
                continue

            after_load(0.8, 1.4)  # render right pane

            info = extract_current_event_info(driver)
            contacts = extract_contacts(driver)

            if contacts:
                out_rows = []
                for c in contacts:
                    row = {'event_id': tid, **info, **c}
                    out_rows.append(row)
                write_csv(out_csv, out_rows)
                saved_events += 1
                long_break()

            visited.add(tid)
            progressed = True

            if limit and saved_events >= limit:
                print(f"Reached limit {limit}.")
                return

            human_sleep(0.3, 0.8)

        if not progressed:
            scroll_left_lazy(driver, max_passes=6, stagnation_rounds=3)

        now_count = len(get_visible_tile_ids(driver))
        if now_count == last_seen:
            stagnant_cycles += 1
        else:
            stagnant_cycles = 0
            last_seen = now_count

        if stagnant_cycles >= 3:
            break


# ───────────────────────── MAIN ─────────────────────────
def main():
    driver = make_driver(HEADLESS)
    try:
        login(driver, UNSTOP_EMAIL, UNSTOP_PASSWORD)
        open_competitions_and_filter(driver)

        # Warm list
        scroll_left_lazy(driver, max_passes=8, stagnation_rounds=3)

        # Scrape
        scrape_all(driver, OUT_CSV, limit=LIMIT)
        print(f"✅ Done. Saved to {OUT_CSV}")
    finally:
        try: driver.quit()
        except Exception: pass


if __name__ == '__main__':
    main()

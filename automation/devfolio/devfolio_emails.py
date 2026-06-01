# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# """
# Devfolio – login → switch to 'hackathons' tab → read 'Open' section cards → CSV

# Run (after activating your venv and installing selenium + webdriver-manager):
#   python devfolio_hackathons_automation.py
# """

# from __future__ import annotations
# import csv
# import os
# import random
# import re
# import time
# from typing import Dict, List

# from selenium import webdriver
# from selenium.webdriver.common.by import By
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.chrome.service import Service as ChromeService
# from selenium.webdriver.chrome.options import Options as ChromeOptions
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.common.exceptions import TimeoutException, WebDriverException, StaleElementReferenceException, NoSuchElementException

# from webdriver_manager.chrome import ChromeDriverManager

# # ───────────────────────── CONFIG ─────────────────────────
# DEVFOLIO_EMAIL = os.getenv("DEVFOLIO_EMAIL", "praveenzip2@gmail.com")
# DEVFOLIO_PASSWORD = os.getenv("DEVFOLIO_PASSWORD", "800604133App@")

# OUT_CSV = "devfolio_open_hackathons.csv"
# HEADLESS = False            # Devfolio uses animations & modals; run headed for reliability
# SLOW_MODE = True           # human-like pacing & jitter
# SPEED = 1.5 if SLOW_MODE else 1.0
# RAN = random.Random()

# # ───────────────────────── TIMERS ─────────────────────────
# def nap(a=0.7, b=1.6): time.sleep(RAN.uniform(a, b) * SPEED)
# def post_load(a=0.9, b=1.8): time.sleep(RAN.uniform(a, b) * SPEED)

# # ───────────────────────── DRIVER ─────────────────────────
# def make_driver(headless: bool) -> webdriver.Chrome:
#     opts = ChromeOptions()
#     if headless:
#         opts.add_argument("--headless=new")
#     opts.add_argument("--disable-gpu")
#     opts.add_argument("--no-sandbox")
#     opts.add_argument("--window-size=1400,1000")
#     opts.add_argument("--lang=en-US")
#     opts.add_experimental_option("excludeSwitches", ["enable-automation"])
#     opts.add_experimental_option("useAutomationExtension", False)

#     driver = webdriver.Chrome(
#         service=ChromeService(ChromeDriverManager().install()),
#         options=opts
#     )
#     try:
#         driver.execute_cdp_cmd(
#             "Page.addScriptToEvaluateOnNewDocument",
#             {"source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"}
#         )
#     except Exception:
#         pass
#     driver.set_page_load_timeout(90)
#     return driver

# # ───────────────────────── UTILS ─────────────────────────
# def js_click(driver: webdriver.Chrome, el) -> None:
#     try:
#         driver.execute_script("arguments[0].click()", el)
#     except Exception:
#         try: el.click()
#         except Exception: pass

# def safe_find(driver: webdriver.Chrome, xpath: str, timeout: int = 25):
#     return WebDriverWait(driver, int(timeout*SPEED)).until(EC.presence_of_element_located((By.XPATH, xpath)))

# def safe_click(driver: webdriver.Chrome, xpath: str, timeout: int = 25, center=True):
#     el = WebDriverWait(driver, int(timeout*SPEED)).until(EC.element_to_be_clickable((By.XPATH, xpath)))
#     if center:
#         try: driver.execute_script('arguments[0].scrollIntoView({block:"center"})', el)
#         except Exception: pass
#     nap(0.15, 0.45)
#     try: el.click()
#     except WebDriverException: js_click(driver, el)
#     return el

# # ───────────────────────── FLOW ─────────────────────────
# def login_devfolio(driver: webdriver.Chrome, email: str, password: str):
#     driver.get("https://devfolio.co/")
#     post_load(1.0, 1.8)

#     # Click header Sign in link
#     # <a href="/signin">Sign in</a>
#     try:
#         safe_click(driver, "//a[@href='/signin' and normalize-space()='Sign in']", timeout=30)
#     except TimeoutException:
#         # Fallback: direct nav if header changed
#         driver.get("https://devfolio.co/signin")

#     # Wait for Sign in modal (email step)
#     safe_find(driver, "//p[normalize-space()='Sign in']", timeout=30)

#     # Email field
#     email_input = safe_find(driver, "//input[@type='text' and @placeholder='Enter your email or username']", timeout=30)
#     email_input.clear(); email_input.send_keys(email); nap(0.2, 0.5)

#     # Continue button beneath email field
#     safe_click(driver, "//button[@type='submit' and .//div[normalize-space()='Continue']]", timeout=30)
#     post_load(0.8, 1.6)

#     # Password step
#     safe_find(driver, "//p[contains(., 'You’re using') or contains(., \"You're using\")]", timeout=30)
#     pwd = safe_find(driver, "//input[@id='password' or (@name='password' and @type='password')]", timeout=30)
#     pwd.clear(); pwd.send_keys(password); nap(0.2, 0.5)

#     # Sign in submit
#     safe_click(driver, "//button[@type='submit' and .//div[normalize-space()='Sign in']]", timeout=30)

#     # 👉 NOTE: invisible reCAPTCHA may run. If an interactive challenge appears,
#     # complete it manually once. Script will continue after success.
#     # Wait for segmented control to show up on the home feed.
#     WebDriverWait(driver, int(45*SPEED)).until(EC.presence_of_element_located((
#         By.XPATH, "//ul[@role='tablist']//p[normalize-space()='discover']"
#     )))
#     post_load(1.0, 1.8)

# def go_to_hackathons_tab(driver: webdriver.Chrome):
#     # Click the "hackathons" tab in the segmented control
#     try:
#         safe_click(driver, "//button[@role='tab' and .//p[normalize-space()='hackathons']]", timeout=25)
#     except TimeoutException:
#         # mobile variant
#         safe_click(driver, "//ul[contains(@class,'StyledListMobile')]//button[.//p[normalize-space()='hackathons']]", timeout=15)
#     post_load(0.8, 1.4)

#     # Ensure "Open" section heading is present
#     safe_find(driver, "//h2[normalize-space()='Open']", timeout=30)
#     nap(0.3, 0.7)

# def extract_open_hackathons(driver: webdriver.Chrome, limit: int = 50) -> List[Dict[str, str]]:
#     """Collect visible cards under the 'Open' section on the Hackathons tab."""
#     rows: List[Dict[str, str]] = []

#     # Scroll a bit to ensure cards render
#     for _ in range(3):
#         driver.execute_script("window.scrollBy(0, 600);")
#         post_load(0.6, 1.0)

#     # Anchor for section
#     open_h2 = safe_find(driver, "//h2[normalize-space()='Open']", timeout=20)

#     # Find hackathon anchors under Open: <a href="https://something.devfolio.co/"><h3>Title</h3></a>
#     cards = driver.find_elements(
#         By.XPATH,
#         "(//h2[normalize-space()='Open'])[1]/following::a[starts-with(@href,'http') and contains(@href,'.devfolio.co')][h3][position()<=%d]" % (limit)
#     )

#     for a in cards:
#         try:
#             title = a.find_element(By.XPATH, ".//h3").text.strip()
#         except Exception:
#             title = ""

#         href = (a.get_attribute("href") or "").strip()

#         # Try to grab small metadata from the same card container (mode / status / starts)
#         mode = status = starts = ""
#         try:
#             card_root = a.find_element(By.XPATH, "./ancestor::div[contains(@class,'CompactHackathonCard')][1] | ./ancestor::div[contains(@class,'StyledCard')][1]")
#         except Exception:
#             card_root = None

#         if card_root:
#             # mode: look for 'Online' or 'Offline'
#             try:
#                 p_elems = card_root.find_elements(By.XPATH, ".//p")
#                 for p in p_elems:
#                     t = (p.text or "").strip()
#                     if t in ("Online", "Offline"):
#                         mode = t
#                     elif t in ("Open", "Live", "Closed"):
#                         status = t
#                     elif t.startswith("Starts "):
#                         starts = t.replace("Starts ", "", 1).strip()
#             except Exception:
#                 pass

#         rows.append({
#             "title": title,
#             "hackathon_url": href,
#             "mode": mode,
#             "status": status,
#             "starts": starts
#         })

#     return rows

# def write_csv(path: str, rows: List[Dict[str, str]]):
#     if not rows:
#         return
#     fieldnames = ["title", "hackathon_url", "mode", "status", "starts"]
#     write_header = not os.path.exists(path)
#     with open(path, "a", newline="", encoding="utf-8") as f:
#         w = csv.DictWriter(f, fieldnames=fieldnames)
#         if write_header:
#             w.writeheader()
#         for r in rows:
#             w.writerow(r)

# # ───────────────────────── MAIN ─────────────────────────
# def main():
#     driver = make_driver(HEADLESS)
#     try:
#         login_devfolio(driver, DEVFOLIO_EMAIL, DEVFOLIO_PASSWORD)
#         go_to_hackathons_tab(driver)
#         rows = extract_open_hackathons(driver, limit=80)
#         write_csv(OUT_CSV, rows)
#         print(f"✅ Done. Saved {len(rows)} rows to {OUT_CSV}")
#     finally:
#         try: driver.quit()
#         except Exception: pass

# if __name__ == "__main__":
#     main()




# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-

# """
# Devfolio Open Hackathons scraper (no pandas)

# - Logs in using the modal (email -> Continue -> password -> Sign in).
# - Navigates directly to https://devfolio.co/hackathons/open.
# - Infinite-scrolls until no more cards load.
# - Extracts the DETAILS PAGE URL for each hackathon card (e.g., https://xxxx.devfolio.co/).
# - Opens each details page in a new tab and scrapes:
#     * Title
#     * Any mailto: emails + emails found in the page source (regex)
#     * Social links (Discord, X/Twitter, Instagram, Facebook, LinkedIn, GitHub, Telegram, WhatsApp, Linktree)
#     * External websites (non-Devfolio links)
# - Optionally follows the external website link(s) and scrapes emails there too (toggle FOLLOW_EXTERNAL_LINKS).
# - Saves to CSV: devfolio_open_hackathons.csv (no pandas required)

# Requires:
#     pip install selenium==4.*

# Notes:
#     * For fewer CAPTCHA prompts, keep REUSE_PROFILE=True so Devfolio sees a consistent browser session.
#     * If your Chrome path/profile differs, tweak PROFILE_DIR / BINARY_LOCATION below.
# """

# import os
# import re
# import csv
# import time
# import sys
# from urllib.parse import unquote, urlparse
# from pathlib import Path
# from typing import List, Dict, Set

# from selenium import webdriver
# from selenium.webdriver.common.by import By
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.support.ui import WebDriverWait as W
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.common.exceptions import TimeoutException

# # =========================
# # ---- Configuration ------
# # =========================

# EMAIL = os.environ.get("DEVFOLIO_EMAIL", "praveenzip2@gmail.com")
# PASSWORD = os.environ.get("DEVFOLIO_PASSWORD", "800604133App@")

# OUTPUT_CSV = "devfolio_open_hackathons.csv"

# # Browser behavior
# HEADLESS = False                        # set True for headless scraping
# REUSE_PROFILE = True                    # re-use a Chrome profile to reduce reCAPTCHA / friction
# PROFILE_DIR = os.environ.get("DEVFOLIO_PROFILE_DIR", str(Path.home() / ".devfolio_chrome_profile"))
# BINARY_LOCATION = os.environ.get("CHROME_BINARY", None)  # e.g., "/usr/bin/google-chrome"

# PAGELOAD_STRATEGY = "eager"             # "normal" | "eager" | "none"
# IMPLICIT_WAIT = 0
# DEFAULT_TIMEOUT = 30

# # Scraping behavior
# SCROLL_PAUSE = 1.2
# SCROLL_MAX_IDLE_ROUNDS = 4              # stop if no new cards found after this many scroll rounds
# FOLLOW_EXTERNAL_LINKS = True            # also open external websites found on the details page to scan for emails
# EXTERNAL_SITE_TIMEOUT = 15              # per external site
# MAX_EXTERNAL_SITES_PER_HACK = 2         # safety cap

# # =========================
# # ---- WebDriver setup ----
# # =========================

# def build_driver() -> webdriver.Chrome:
#     opts = Options()
#     if HEADLESS:
#         opts.add_argument("--headless=new")
#     opts.add_argument("--window-size=1360,900")
#     opts.add_argument("--start-maximized")
#     opts.add_argument("--disable-gpu")
#     opts.add_argument("--disable-notifications")
#     opts.add_argument("--lang=en-US,en")
#     opts.add_argument("--no-sandbox")
#     opts.add_argument("--disable-dev-shm-usage")
#     # reduce "automation" fingerprints
#     opts.add_experimental_option("excludeSwitches", ["enable-automation"])
#     opts.add_experimental_option("useAutomationExtension", False)
#     opts.add_argument("--disable-blink-features=AutomationControlled")
#     # profile reuse
#     if REUSE_PROFILE:
#         Path(PROFILE_DIR).mkdir(parents=True, exist_ok=True)
#         opts.add_argument(f"--user-data-dir={PROFILE_DIR}")
#         opts.add_argument("--profile-directory=Default")
#     if BINARY_LOCATION:
#         opts.binary_location = BINARY_LOCATION

#     # Selenium 4 uses Selenium Manager to get a compatible ChromeDriver automatically
#     opts.set_capability("pageLoadStrategy", PAGELOAD_STRATEGY)
#     driver = webdriver.Chrome(options=opts)
#     driver.implicitly_wait(IMPLICIT_WAIT)
#     return driver

# # =========================
# # ---- Helper functions ---
# # =========================

# def wait_present(driver, xpath, timeout=DEFAULT_TIMEOUT):
#     return W(driver, timeout).until(EC.presence_of_element_located((By.XPATH, xpath)))

# def wait_visible(driver, xpath, timeout=DEFAULT_TIMEOUT):
#     return W(driver, timeout).until(EC.visibility_of_element_located((By.XPATH, xpath)))

# def wait_clickable(driver, xpath, timeout=DEFAULT_TIMEOUT):
#     return W(driver, timeout).until(EC.element_to_be_clickable((By.XPATH, xpath)))

# def js_click(driver, element):
#     driver.execute_script("arguments[0].click();", element)

# def safe_click(driver, xpath, timeout=DEFAULT_TIMEOUT):
#     el = wait_clickable(driver, xpath, timeout)
#     try:
#         el.click()
#     except Exception:
#         js_click(driver, el)
#     return el

# def dismiss_banners(driver):
#     # Best-effort closes for cookie/newsletter/popovers if they appear
#     candidates = [
#         "//button[normalize-space()='Accept' or normalize-space()='Accept all']",
#         "//button[contains(.,'Accept all')]",
#         "//button[contains(.,'Accept All')]",
#         "//button[contains(.,'Got it')]",
#         "//button[normalize-space()='I agree']",
#         "//div[@role='dialog']//button[normalize-space()='Close']",
#         "//button[contains(.,'Dismiss')]",
#     ]
#     for xp in candidates:
#         try:
#             driver.find_element(By.XPATH, xp).click()
#             time.sleep(0.5)
#         except Exception:
#             pass

# def scroll_to_bottom_until_stable(driver, card_xpath: str) -> None:
#     """
#     Scrolls the /hackathons/open listing until no new cards appear for a few rounds.
#     """
#     idle_rounds = 0
#     last_count = 0

#     while True:
#         cards = driver.find_elements(By.XPATH, card_xpath)
#         count = len(cards)
#         if count == last_count:
#             idle_rounds += 1
#         else:
#             idle_rounds = 0
#         last_count = count

#         if idle_rounds >= SCROLL_MAX_IDLE_ROUNDS:
#             break

#         driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
#         time.sleep(SCROLL_PAUSE)
#         driver.execute_script("window.scrollBy(0, -200);")
#         time.sleep(0.3)
#         driver.execute_script("window.scrollBy(0, 400);")
#         time.sleep(SCROLL_PAUSE)

# def open_in_new_tab(driver, url: str):
#     driver.execute_script("window.open(arguments[0], '_blank');", url)
#     driver.switch_to.window(driver.window_handles[-1])

# def close_current_tab(driver):
#     driver.close()
#     driver.switch_to.window(driver.window_handles[-1])

# def page_text(driver) -> str:
#     try:
#         return driver.find_element(By.TAG_NAME, "body").text
#     except Exception:
#         return driver.page_source or ""

# def find_emails_in_text(text: str) -> Set[str]:
#     pattern = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
#     return set(re.findall(pattern, text or ""))

# def extract_domain(href: str) -> str:
#     try:
#         return urlparse(href).netloc.lower()
#     except Exception:
#         return ""

# def is_devfolio_details_link(href: str) -> bool:
#     if not href:
#         return False
#     dom = extract_domain(href)
#     if not dom:
#         return False
#     return (dom.endswith(".devfolio.co")) and (dom != "devfolio.co")

# def uniq_keep_order(items: List[str]) -> List[str]:
#     seen = set()
#     out = []
#     for it in items:
#         if it and it not in seen:
#             seen.add(it)
#             out.append(it)
#     return out

# def clean_mailto(href: str) -> str:
#     try:
#         addr = href.split("mailto:", 1)[1]
#         addr = addr.split("?", 1)[0]
#         return unquote(addr.strip())
#     except Exception:
#         return href

# # =========================
# # ---- Login flow ---------
# # =========================

# def login(driver):
#     signin_candidates = [
#         "https://devfolio.co/signin",
#         "https://devfolio.co/sign-in",
#         "https://devfolio.co/signin?returnTo=/",
#     ]

#     email_input = None
#     for url in signin_candidates:
#         driver.get(url)
#         dismiss_banners(driver)
#         try:
#             email_input = W(driver, 20).until(
#                 EC.presence_of_element_located((
#                     By.XPATH,
#                     "//div[@role='dialog']//input[@placeholder='Enter your email or username']"
#                 ))
#             )
#             break
#         except TimeoutException:
#             continue

#     if email_input is None:
#         driver.get("https://devfolio.co/")
#         dismiss_banners(driver)
#         safe_click(driver, "//a[contains(@href,'/signin') or contains(.,'Sign in')]", timeout=25)
#         email_input = wait_present(driver, "//div[@role='dialog']//input[@placeholder='Enter your email or username']", timeout=25)

#     # Step 1: email -> Continue
#     email_input.clear()
#     email_input.send_keys(EMAIL)

#     safe_click(
#         driver,
#         "//div[@role='dialog']//button[@type='submit' and (.//div[normalize-space()='Continue'] or normalize-space()='Continue')]",
#         timeout=25
#     )

#     # Step 2: password -> Sign in
#     pwd = wait_present(driver, "//div[@role='dialog']//input[@type='password' or @data-test='password' or @id='password']", timeout=30)
#     pwd.clear()
#     pwd.send_keys(PASSWORD)

#     safe_click(
#         driver,
#         "//div[@role='dialog']//button[@type='submit' and (.//div[normalize-space()='Sign in'] or normalize-space()='Sign in')]",
#         timeout=30
#     )

#     # Confirm we’re logged in (segmented control or profile link visible)
#     W(driver, 40).until(
#         EC.any_of(
#             EC.presence_of_element_located((By.XPATH, "//nav//ul[contains(@class,'SegmentedControl')]")),
#             EC.presence_of_element_located((By.XPATH, "//a[contains(@href,'/profile') or contains(@href,'/settings')]"))
#         )
#     )

# # =========================
# # ---- Navigation ----------
# # =========================

# def go_to_open_hackathons(driver):
#     driver.get("https://devfolio.co/hackathons/open")
#     wait_present(driver, "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]", timeout=30)
#     scroll_to_bottom_until_stable(
#         driver,
#         "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]"
#     )

# def collect_cards_and_links(driver) -> List[Dict]:
#     card_xpath = "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]"
#     cards = driver.find_elements(By.XPATH, card_xpath)
#     results = []
#     for card in cards:
#         href = ""
#         name = ""
#         try:
#             anchors = card.find_elements(By.XPATH, ".//a[starts-with(@href,'http')]")
#             for a in anchors:
#                 h = a.get_attribute("href") or ""
#                 if is_devfolio_details_link(h):
#                     href = h
#                     break
#         except Exception:
#             pass
#         try:
#             h3 = card.find_element(By.XPATH, ".//h3")
#             name = h3.text.strip()
#         except Exception:
#             try:
#                 name = card.text.split("\n")[0].strip()
#             except Exception:
#                 name = ""

#         text = ""
#         try:
#             text = card.text
#         except Exception:
#             text = ""

#         mode = "Online" if "Online" in text else ("Offline" if "Offline" in text else "")
#         status = "Open" if "Open" in text else ("Closed" if "Closed" in text else "")
#         starts = ""
#         for line in text.splitlines():
#             if "Starts " in line:
#                 starts = line.strip()
#                 break
#         participants = ""
#         for line in text.splitlines():
#             if "participating" in line:
#                 participants = line.strip()
#                 break

#         if href:
#             results.append({
#                 "url": href,
#                 "name_card": name,
#                 "mode": mode,
#                 "status": status,
#                 "starts": starts,
#                 "participants": participants,
#             })

#     seen = set()
#     unique = []
#     for r in results:
#         if r["url"] not in seen:
#             seen.add(r["url"])
#             unique.append(r)
#     return unique

# # =========================
# # ---- Details scraping ----
# # =========================

# def extract_title(driver) -> str:
#     for xp in ["//h1", "//header//h1", "//div[contains(@class,'header')]//h1", "//h2"]:
#         try:
#             el = W(driver, 8).until(EC.presence_of_element_located((By.XPATH, xp)))
#             txt = el.text.strip()
#             if txt:
#                 return txt
#         except Exception:
#             pass
#     try:
#         return (driver.title or "").strip()
#     except Exception:
#         return ""

# def categorize_links(hrefs: List[str]) -> Dict[str, List[str]]:
#     out = {
#         "discord": [],
#         "twitter": [],
#         "instagram": [],
#         "facebook": [],
#         "linkedin": [],
#         "github": [],
#         "telegram": [],
#         "whatsapp": [],
#         "linktree": [],
#         "external_sites": [],
#     }
#     for h in hrefs:
#         hl = h.lower()
#         if "discord.gg" in hl or "discord.com" in hl:
#             out["discord"].append(h)
#         elif "x.com/" in hl or "twitter.com/" in hl:
#             out["twitter"].append(h)
#         elif "instagram.com" in hl:
#             out["instagram"].append(h)
#         elif "facebook.com" in hl:
#             out["facebook"].append(h)
#         elif "linkedin.com" in hl:
#             out["linkedin"].append(h)
#         elif "github.com" in hl:
#             out["github"].append(h)
#         elif "t.me/" in hl or "telegram.me/" in hl or "telegram.org/" in hl:
#             out["telegram"].append(h)
#         elif "whatsapp.com" in hl or "wa.me/" in hl:
#             out["whatsapp"].append(h)
#         elif "linktr.ee" in hl:
#             out["linktree"].append(h)
#         else:
#             dom = extract_domain(h)
#             if dom and not dom.endswith("devfolio.co"):
#                 out["external_sites"].append(h)
#     for k in out.keys():
#         out[k] = uniq_keep_order(out[k])
#     return out

# def scrape_details_page(driver) -> Dict:
#     title = extract_title(driver)

#     # Emails via mailto:
#     mailto_emails = set()
#     try:
#         mailtos = driver.find_elements(By.XPATH, "//a[starts-with(@href,'mailto:')]")
#         for m in mailtos:
#             href = m.get_attribute("href") or ""
#             if href:
#                 mailto_emails.add(clean_mailto(href))
#     except Exception:
#         pass

#     # Emails via regex on page text/source
#     all_text = page_text(driver)
#     regex_emails = find_emails_in_text(all_text)

#     # Collect all clickable external links (for socials & websites)
#     hrefs = []
#     try:
#         anchors = driver.find_elements(By.XPATH, "//a[@href]")
#         for a in anchors:
#             h = a.get_attribute("href") or ""
#             if h and h.startswith("http"):
#                 hrefs.append(h)
#     except Exception:
#         pass

#     links = categorize_links(uniq_keep_order(hrefs))

#     return {
#         "title": title,
#         "emails_on_details": sorted(uniq_keep_order(list(mailto_emails | regex_emails))),
#         "links": links
#     }

# def scrape_external_sites_for_emails(driver, urls: List[str], timeout: int = EXTERNAL_SITE_TIMEOUT) -> Set[str]:
#     found = set()
#     for i, url in enumerate(urls[:MAX_EXTERNAL_SITES_PER_HACK]):
#         try:
#             open_in_new_tab(driver, url)
#             try:
#                 W(driver, timeout).until(lambda d: d.execute_script("return document.readyState") in ("complete", "interactive"))
#             except Exception:
#                 pass
#             text = page_text(driver)
#             found |= find_emails_in_text(text)
#         except Exception:
#             pass
#         finally:
#             try:
#                 close_current_tab(driver)
#             except Exception:
#                 try:
#                     driver.switch_to.window(driver.window_handles[0])
#                 except Exception:
#                     pass
#         time.sleep(0.4)
#     return found

# # =========================
# # ---- CSV / Main ----------
# # =========================

# CSV_COLUMNS = [
#     "hackathon_name_card",
#     "hackathon_title_details",
#     "hackathon_url",
#     "mode_from_card",
#     "status_from_card",
#     "starts_from_card",
#     "participants_from_card",
#     "emails_details",
#     "emails_external_sites",
#     "website_links",
#     "discord_links",
#     "twitter_links",
#     "instagram_links",
#     "facebook_links",
#     "linkedin_links",
#     "github_links",
#     "telegram_links",
#     "whatsapp_links",
#     "linktree_links",
# ]

# def to_str_list(val) -> str:
#     if not val:
#         return ""
#     if isinstance(val, (list, tuple, set)):
#         return "; ".join([str(x) for x in val if x])
#     return str(val)

# def write_csv(path: str, rows: List[Dict[str, str]]):
#     is_new = not os.path.exists(path)
#     with open(path, "w", newline="", encoding="utf-8") as f:
#         writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
#         writer.writeheader()
#         for r in rows:
#             writer.writerow(r)

# def main():
#     driver = build_driver()
#     rows = []
#     try:
#         login(driver)
#         go_to_open_hackathons(driver)
#         cards = collect_cards_and_links(driver)

#         if not cards:
#             print("No hackathon cards found on /hackathons/open", file=sys.stderr)

#         for idx, card in enumerate(cards, 1):
#             url = card["url"]
#             try:
#                 open_in_new_tab(driver, url)
#                 _ = extract_title(driver)  # implicit waits inside
#             except Exception:
#                 try:
#                     driver.get(url)
#                 except Exception:
#                     pass

#             try:
#                 W(driver, 20).until(lambda d: is_devfolio_details_link(d.current_url))
#             except Exception:
#                 pass

#             detail_data = scrape_details_page(driver)
#             emails_details = set(detail_data.get("emails_on_details", []))
#             links = detail_data.get("links", {}) or {}

#             emails_ext = set()
#             if FOLLOW_EXTERNAL_LINKS:
#                 external_sites = links.get("external_sites", [])
#                 if external_sites:
#                     emails_ext = scrape_external_sites_for_emails(driver, external_sites, timeout=EXTERNAL_SITE_TIMEOUT)

#             row = {
#                 "hackathon_name_card": card.get("name_card", ""),
#                 "hackathon_title_details": detail_data.get("title", ""),
#                 "hackathon_url": url,
#                 "mode_from_card": card.get("mode", ""),
#                 "status_from_card": card.get("status", ""),
#                 "starts_from_card": card.get("starts", ""),
#                 "participants_from_card": card.get("participants", ""),
#                 "emails_details": to_str_list(sorted(emails_details)),
#                 "emails_external_sites": to_str_list(sorted(emails_ext)),
#                 "website_links": to_str_list(links.get("external_sites", [])),
#                 "discord_links": to_str_list(links.get("discord", [])),
#                 "twitter_links": to_str_list(links.get("twitter", [])),
#                 "instagram_links": to_str_list(links.get("instagram", [])),
#                 "facebook_links": to_str_list(links.get("facebook", [])),
#                 "linkedin_links": to_str_list(links.get("linkedin", [])),
#                 "github_links": to_str_list(links.get("github", [])),
#                 "telegram_links": to_str_list(links.get("telegram", [])),
#                 "whatsapp_links": to_str_list(links.get("whatsapp", [])),
#                 "linktree_links": to_str_list(links.get("linktree", [])),
#             }
#             rows.append(row)

#             try:
#                 if len(driver.window_handles) > 1:
#                     close_current_tab(driver)
#             except Exception:
#                 pass

#             time.sleep(0.4)

#         write_csv(OUTPUT_CSV, rows)
#         print(f"✅ Done. Saved {len(rows)} rows to {OUTPUT_CSV}")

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
Devfolio Hackathons scraper (append-only, no pandas)

What’s new:
- Clicks the "All past hackathons" button on the open page (href="/hackathons/past")
  with fallback to direct URL.
- Scrapes ONLY past hackathons this run (no open scraping).
- Handles lazy-loading on /hackathons/past with longer pauses.
- Appends to the SAME CSV (devfolio_open_hackathons.csv), deduping by hackathon_url.

Run:
  python3 devfolio_emails.py
"""

import os
import re
import csv
import time
import sys
from urllib.parse import unquote, urlparse
from pathlib import Path
from typing import List, Dict, Set

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait as W
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

# =========================
# ---- Configuration ------
# =========================

EMAIL = os.environ.get("DEVFOLIO_EMAIL", "praveenzip2@gmail.com")
PASSWORD = os.environ.get("DEVFOLIO_PASSWORD", "800604133App@")

OUTPUT_CSV = "devfolio_open_hackathons.csv"   # keep SAME file, append new rows

# Browser behavior
HEADLESS = False
REUSE_PROFILE = True
PROFILE_DIR = os.environ.get("DEVFOLIO_PROFILE_DIR", str(Path.home() / ".devfolio_chrome_profile"))
BINARY_LOCATION = os.environ.get("CHROME_BINARY", None)

PAGELOAD_STRATEGY = "eager"
IMPLICIT_WAIT = 0
DEFAULT_TIMEOUT = 30

# Scraping behavior
SCROLL_PAUSE_OPEN = 1.2
SCROLL_PAUSE_PAST = 1.8                 # slower for lazy-loaded "past" page
SCROLL_MAX_IDLE_ROUNDS = 4
FOLLOW_EXTERNAL_LINKS = True
EXTERNAL_SITE_TIMEOUT = 15
MAX_EXTERNAL_SITES_PER_HACK = 2

# Toggle segments (this run: past only)
SCRAPE_PAST = True
SCRAPE_OPEN = False

# =========================
# ---- WebDriver setup ----
# =========================

def build_driver() -> webdriver.Chrome:
    opts = Options()
    if HEADLESS:
        opts.add_argument("--headless=new")
    opts.add_argument("--window-size=1360,900")
    opts.add_argument("--start-maximized")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-notifications")
    opts.add_argument("--lang=en-US,en")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option("useAutomationExtension", False)
    opts.add_argument("--disable-blink-features=AutomationControlled")
    if REUSE_PROFILE:
        Path(PROFILE_DIR).mkdir(parents=True, exist_ok=True)
        opts.add_argument(f"--user-data-dir={PROFILE_DIR}")
        opts.add_argument("--profile-directory=Default")
    if BINARY_LOCATION:
        opts.binary_location = BINARY_LOCATION
    opts.set_capability("pageLoadStrategy", PAGELOAD_STRATEGY)
    driver = webdriver.Chrome(options=opts)
    driver.implicitly_wait(IMPLICIT_WAIT)
    return driver

# =========================
# ---- Helper functions ---
# =========================

def wait_present(driver, xpath, timeout=DEFAULT_TIMEOUT):
    return W(driver, timeout).until(EC.presence_of_element_located((By.XPATH, xpath)))

def wait_clickable(driver, xpath, timeout=DEFAULT_TIMEOUT):
    return W(driver, timeout).until(EC.element_to_be_clickable((By.XPATH, xpath)))

def js_click(driver, element):
    driver.execute_script("arguments[0].click();", element)

def safe_click(driver, xpath, timeout=DEFAULT_TIMEOUT):
    el = wait_clickable(driver, xpath, timeout)
    try:
        el.click()
    except Exception:
        js_click(driver, el)
    return el

def dismiss_banners(driver):
    for xp in [
        "//button[normalize-space()='Accept' or normalize-space()='Accept all']",
        "//button[contains(.,'Accept all')]",
        "//button[contains(.,'Got it')]",
        "//button[normalize-space()='I agree']",
        "//div[@role='dialog']//button[normalize-space()='Close']",
        "//button[contains(.,'Dismiss')]",
    ]:
        try:
            driver.find_element(By.XPATH, xp).click()
            time.sleep(0.4)
        except Exception:
            pass

def scroll_to_bottom_until_stable(driver, card_xpath: str, pause: float) -> None:
    idle_rounds = 0
    last_count = 0
    while True:
        cards = driver.find_elements(By.XPATH, card_xpath)
        count = len(cards)
        idle_rounds = idle_rounds + 1 if count == last_count else 0
        last_count = count
        if idle_rounds >= SCROLL_MAX_IDLE_ROUNDS:
            break
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(pause)          # allow lazy loading
        driver.execute_script("window.scrollBy(0, -200);")
        time.sleep(0.3)
        driver.execute_script("window.scrollBy(0, 400);")
        time.sleep(pause)

def open_in_new_tab(driver, url: str):
    driver.execute_script("window.open(arguments[0], '_blank');", url)
    driver.switch_to.window(driver.window_handles[-1])

def close_current_tab(driver):
    driver.close()
    driver.switch_to.window(driver.window_handles[-1])

def page_text(driver) -> str:
    try:
        return driver.find_element(By.TAG_NAME, "body").text
    except Exception:
        return driver.page_source or ""

def find_emails_in_text(text: str) -> Set[str]:
    return set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text or ""))

def extract_domain(href: str) -> str:
    try:
        return urlparse(href).netloc.lower()
    except Exception:
        return ""

def is_devfolio_details_link(href: str) -> bool:
    if not href:
        return False
    dom = extract_domain(href)
    return (dom.endswith(".devfolio.co")) and (dom != "devfolio.co")

def uniq_keep_order(items: List[str]) -> List[str]:
    seen, out = set(), []
    for it in items:
        if it and it not in seen:
            seen.add(it); out.append(it)
    return out

def clean_mailto(href: str) -> str:
    try:
        addr = href.split("mailto:", 1)[1]
        addr = addr.split("?", 1)[0]
        return unquote(addr.strip())
    except Exception:
        return href

# =========================
# ---- Login flow ---------
# =========================

def login(driver):
    signin_candidates = [
        "https://devfolio.co/signin",
        "https://devfolio.co/sign-in",
        "https://devfolio.co/signin?returnTo=/",
    ]
    email_input = None
    for url in signin_candidates:
        driver.get(url)
        dismiss_banners(driver)
        try:
            email_input = W(driver, 20).until(EC.presence_of_element_located((
                By.XPATH, "//div[@role='dialog']//input[@placeholder='Enter your email or username']")))
            break
        except TimeoutException:
            continue
    if email_input is None:
        driver.get("https://devfolio.co/")
        dismiss_banners(driver)
        safe_click(driver, "//a[contains(@href,'/signin') or contains(.,'Sign in')]", timeout=25)
        email_input = wait_present(driver, "//div[@role='dialog']//input[@placeholder='Enter your email or username']", timeout=25)
    email_input.clear(); email_input.send_keys(EMAIL)
    safe_click(driver, "//div[@role='dialog']//button[@type='submit' and (.//div[normalize-space()='Continue'] or normalize-space()='Continue')]", timeout=25)
    pwd = wait_present(driver, "//div[@role='dialog']//input[@type='password' or @data-test='password' or @id='password']", timeout=30)
    pwd.clear(); pwd.send_keys(PASSWORD)
    safe_click(driver, "//div[@role='dialog']//button[@type='submit' and (.//div[normalize-space()='Sign in'] or normalize-space()='Sign in')]", timeout=30)
    W(driver, 40).until(EC.any_of(
        EC.presence_of_element_located((By.XPATH, "//nav//ul[contains(@class,'SegmentedControl')]")),
        EC.presence_of_element_located((By.XPATH, "//a[contains(@href,'/profile') or contains(@href,'/settings')]"))
    ))

# =========================
# ---- Navigation ----------
# =========================

def go_to_open_hackathons(driver):
    driver.get("https://devfolio.co/hackathons/open")
    wait_present(driver, "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]", timeout=30)

def click_past_button_or_fallback(driver):
    """
    On the open page, click the 'All past hackathons' button:
      <a href='/hackathons/past'>All past hackathons</a>
    Fallback: navigate directly to /hackathons/past.
    """
    try:
        # try explicit link href
        safe_click(driver, "//a[@href='/hackathons/past' and descendant::*[contains(normalize-space(),'All past hackathons')]]", timeout=10)
        return
    except Exception:
        pass
    try:
        # try by text only (styles may differ)
        safe_click(driver, "//a[contains(@href,'/hackathons/past') and .//*[contains(normalize-space(),'All past hackathons')]]", timeout=8)
        return
    except Exception:
        pass
    # fallback direct
    driver.get("https://devfolio.co/hackathons/past")

def go_to_past_hackathons(driver):
    # Land on open page first to honor "button click", then click; fallback to direct.
    go_to_open_hackathons(driver)
    time.sleep(0.8)
    click_past_button_or_fallback(driver)
    # Wait for the past listing to render at least one card
    wait_present(driver, "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]", timeout=30)
    # Lazy load with slower cadence
    scroll_to_bottom_until_stable(
        driver,
        "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]",
        pause=SCROLL_PAUSE_PAST
    )

def collect_cards_and_links(driver) -> List[Dict]:
    card_xpath = "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]"
    cards = driver.find_elements(By.XPATH, card_xpath)
    results = []
    for card in cards:
        href = ""
        name = ""
        try:
            for a in card.find_elements(By.XPATH, ".//a[starts-with(@href,'http')]"):
                h = a.get_attribute("href") or ""
                if is_devfolio_details_link(h):
                    href = h; break
        except Exception:
            pass
        try:
            h3 = card.find_element(By.XPATH, ".//h3"); name = h3.text.strip()
        except Exception:
            try: name = card.text.split("\n")[0].strip()
            except Exception: name = ""
        text = ""
        try: text = card.text
        except Exception: pass
        mode = "Online" if "Online" in text else ("Offline" if "Offline" in text else "")
        status = "Closed" if "Closed" in text else ("Open" if "Open" in text else "")
        starts = next((ln.strip() for ln in text.splitlines() if "Starts " in ln), "")
        participants = next((ln.strip() for ln in text.splitlines() if "participating" in ln), "")
        if href:
            results.append({
                "url": href,
                "name_card": name,
                "mode": mode,
                "status": status,
                "starts": starts,
                "participants": participants,
            })
    # de-dupe by URL
    seen, unique = set(), []
    for r in results:
        if r["url"] not in seen:
            seen.add(r["url"]); unique.append(r)
    return unique

# =========================
# ---- Details scraping ----
# =========================

def extract_title(driver) -> str:
    for xp in ["//h1", "//header//h1", "//div[contains(@class,'header')]//h1", "//h2"]:
        try:
            el = W(driver, 8).until(EC.presence_of_element_located((By.XPATH, xp)))
            txt = el.text.strip()
            if txt: return txt
        except Exception:
            pass
    try: return (driver.title or "").strip()
    except Exception: return ""

def categorize_links(hrefs: List[str]) -> Dict[str, List[str]]:
    out = {k: [] for k in [
        "discord","twitter","instagram","facebook","linkedin","github","telegram","whatsapp","linktree","external_sites"
    ]}
    for h in hrefs:
        hl = h.lower()
        if "discord.gg" in hl or "discord.com" in hl: out["discord"].append(h)
        elif "x.com/" in hl or "twitter.com/" in hl: out["twitter"].append(h)
        elif "instagram.com" in hl: out["instagram"].append(h)
        elif "facebook.com" in hl: out["facebook"].append(h)
        elif "linkedin.com" in hl: out["linkedin"].append(h)
        elif "github.com" in hl: out["github"].append(h)
        elif "t.me/" in hl or "telegram.me/" in hl or "telegram.org/" in hl: out["telegram"].append(h)
        elif "whatsapp.com" in hl or "wa.me/" in hl: out["whatsapp"].append(h)
        elif "linktr.ee" in hl: out["linktree"].append(h)
        else:
            dom = extract_domain(h)
            if dom and not dom.endswith("devfolio.co"):
                out["external_sites"].append(h)
    for k in out.keys():
        out[k] = uniq_keep_order(out[k])
    return out

def scrape_details_page(driver) -> Dict:
    title = extract_title(driver)
    mailto_emails = set()
    try:
        for m in driver.find_elements(By.XPATH, "//a[starts-with(@href,'mailto:')]"):
            href = m.get_attribute("href") or ""
            if href: mailto_emails.add(clean_mailto(href))
    except Exception:
        pass
    all_text = page_text(driver)
    regex_emails = find_emails_in_text(all_text)
    hrefs = []
    try:
        for a in driver.find_elements(By.XPATH, "//a[@href]"):
            h = a.get_attribute("href") or ""
            if h and h.startswith("http"): hrefs.append(h)
    except Exception:
        pass
    links = categorize_links(uniq_keep_order(hrefs))
    return {
        "title": title,
        "emails_on_details": sorted(uniq_keep_order(list(mailto_emails | regex_emails))),
        "links": links
    }

def scrape_external_sites_for_emails(driver, urls: List[str], timeout: int = EXTERNAL_SITE_TIMEOUT) -> Set[str]:
    found = set()
    for url in urls[:MAX_EXTERNAL_SITES_PER_HACK]:
        try:
            open_in_new_tab(driver, url)
            try:
                W(driver, timeout).until(lambda d: d.execute_script("return document.readyState") in ("complete", "interactive"))
            except Exception:
                pass
            found |= find_emails_in_text(page_text(driver))
        except Exception:
            pass
        finally:
            try: close_current_tab(driver)
            except Exception:
                try: driver.switch_to.window(driver.window_handles[0])
                except Exception: pass
        time.sleep(0.4)
    return found

# =========================
# ---- CSV (append) --------
# =========================

CSV_COLUMNS = [
    "hackathon_name_card",
    "hackathon_title_details",
    "hackathon_url",
    "mode_from_card",
    "status_from_card",
    "starts_from_card",
    "participants_from_card",
    "emails_details",
    "emails_external_sites",
    "website_links",
    "discord_links",
    "twitter_links",
    "instagram_links",
    "facebook_links",
    "linkedin_links",
    "github_links",
    "telegram_links",
    "whatsapp_links",
    "linktree_links",
]

def to_str_list(val) -> str:
    if not val: return ""
    if isinstance(val, (list, tuple, set)):
        return "; ".join([str(x) for x in val if x])
    return str(val)

def read_existing_urls(path: str) -> Set[str]:
    urls = set()
    if not os.path.exists(path):
        return urls
    try:
        with open(path, "r", newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            for row in r:
                u = (row.get("hackathon_url") or "").strip()
                if u: urls.add(u)
    except Exception:
        pass
    return urls

def append_rows_dedup(path: str, rows: List[Dict[str, str]]) -> int:
    """
    Appends only new rows (by hackathon_url). Creates file with header if missing.
    Returns number of newly written rows.
    """
    existing = read_existing_urls(path)
    is_new_file = not os.path.exists(path)
    new_rows = [r for r in rows if (r.get("hackathon_url") or "") not in existing]
    mode = "a" if not is_new_file else "w"
    with open(path, mode, newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        if is_new_file:
            w.writeheader()
        for r in new_rows:
            w.writerow(r)
    return len(new_rows)

# =========================
# -------- Main -----------
# =========================

def main():
    driver = build_driver()
    all_rows: List[Dict[str, str]] = []
    try:
        login(driver)

        if SCRAPE_PAST:
            go_to_past_hackathons(driver)
            past_cards = collect_cards_and_links(driver)
            if not past_cards:
                print("No hackathon cards found on /hackathons/past", file=sys.stderr)

            for card in past_cards:
                url = card["url"]
                # open details
                try:
                    open_in_new_tab(driver, url)
                    _ = extract_title(driver)
                except Exception:
                    try: driver.get(url)
                    except Exception: pass
                try:
                    W(driver, 20).until(lambda d: is_devfolio_details_link(d.current_url))
                except Exception:
                    pass

                detail = scrape_details_page(driver)
                emails_details = set(detail.get("emails_on_details", []))
                links = detail.get("links", {}) or {}
                emails_ext = set()
                if FOLLOW_EXTERNAL_LINKS:
                    external_sites = links.get("external_sites", [])
                    if external_sites:
                        emails_ext = scrape_external_sites_for_emails(driver, external_sites, timeout=EXTERNAL_SITE_TIMEOUT)

                row = {
                    "hackathon_name_card": card.get("name_card", ""),
                    "hackathon_title_details": detail.get("title", ""),
                    "hackathon_url": url,
                    "mode_from_card": card.get("mode", ""),
                    "status_from_card": card.get("status", ""),
                    "starts_from_card": card.get("starts", ""),
                    "participants_from_card": card.get("participants", ""),
                    "emails_details": to_str_list(sorted(emails_details)),
                    "emails_external_sites": to_str_list(sorted(emails_ext)),
                    "website_links": to_str_list(links.get("external_sites", [])),
                    "discord_links": to_str_list(links.get("discord", [])),
                    "twitter_links": to_str_list(links.get("twitter", [])),
                    "instagram_links": to_str_list(links.get("instagram", [])),
                    "facebook_links": to_str_list(links.get("facebook", [])),
                    "linkedin_links": to_str_list(links.get("linkedin", [])),
                    "github_links": to_str_list(links.get("github", [])),
                    "telegram_links": to_str_list(links.get("telegram", [])),
                    "whatsapp_links": to_str_list(links.get("whatsapp", [])),
                    "linktree_links": to_str_list(links.get("linktree", [])),
                }
                all_rows.append(row)

                try:
                    if len(driver.window_handles) > 1:
                        close_current_tab(driver)
                except Exception:
                    pass
                time.sleep(0.4)

        # Append de-duped to SAME CSV
        written = append_rows_dedup(OUTPUT_CSV, all_rows)
        print(f"✅ Past hackathons: scraped {len(all_rows)} rows, appended {written} new rows to {OUTPUT_CSV}")

    finally:
        try: driver.quit()
        except Exception: pass


if __name__ == "__main__":
    main()

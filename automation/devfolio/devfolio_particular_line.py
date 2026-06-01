# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-

# """
# Devfolio Hackathons scraper (append + resume/enrich).

# NEW:
# - ENRICH_FROM_CSV mode: reads your existing CSV and *continues* from a
#   given line number (1-based, header is line 1), visiting each hackathon_url,
#   scraping details + external sites, and writing updates back atomically.
# - Merges values by default (dedup); set FORCE_OVERWRITE=true to replace.
# - Smarter external-site discovery: prioritizes /contact, /about, /team,
#   and scans those pages too (within a time budget).
# - More resilient waits + scrolls on SPA pages.

# Run examples:
#   MODE=SCRAPE_PAST python3 devfolio_emails.py
#   MODE=ENRICH_FROM_CSV RESUME_FROM_ROW=553 python3 devfolio_emails.py
# """

# import os
# import re
# import csv
# import time
# import sys
# from urllib.parse import unquote, urlparse, urljoin
# from pathlib import Path
# from typing import List, Dict, Set, Tuple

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

# OUTPUT_CSV = "devfolio_open_hackathons.csv"   # same file, updated atomically

# # Modes
# MODE = os.environ.get("MODE", "ENRICH_FROM_CSV").upper()  # SCRAPE_PAST | ENRICH_FROM_CSV
# RESUME_FROM_ROW = int(os.environ.get("RESUME_FROM_ROW", "553"))  # 1-based, header = 1
# FORCE_OVERWRITE = os.environ.get("FORCE_OVERWRITE", "false").lower() in ("1","true","yes")

# # Browser behavior
# HEADLESS = os.environ.get("HEADLESS", "false").lower() in ("1","true","yes")
# REUSE_PROFILE = True
# PROFILE_DIR = os.environ.get("DEVFOLIO_PROFILE_DIR", str(Path.home() / ".devfolio_chrome_profile"))
# BINARY_LOCATION = os.environ.get("CHROME_BINARY", None)

# PAGELOAD_STRATEGY = "eager"
# IMPLICIT_WAIT = 0
# DEFAULT_TIMEOUT = 30

# # Scraping behavior
# SCROLL_PAUSE_OPEN = 1.2
# SCROLL_PAUSE_PAST = 1.8
# SCROLL_MAX_IDLE_ROUNDS = 4

# FOLLOW_EXTERNAL_LINKS = True
# EXTERNAL_SITE_TIMEOUT = 18
# MAX_EXTERNAL_SITES_PER_HACK = 3
# CONTACT_LINK_KEYWORDS = ("contact", "support", "about", "team", "privacy", "terms")

# # Toggle segments (when MODE=SCRAPE_PAST)
# SCRAPE_PAST = True
# SCRAPE_OPEN = False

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
#     opts.add_experimental_option("excludeSwitches", ["enable-automation"])
#     opts.add_experimental_option("useAutomationExtension", False)
#     opts.add_argument("--disable-blink-features=AutomationControlled")
#     if REUSE_PROFILE:
#         Path(PROFILE_DIR).mkdir(parents=True, exist_ok=True)
#         opts.add_argument(f"--user-data-dir={PROFILE_DIR}")
#         opts.add_argument("--profile-directory=Default")
#     if BINARY_LOCATION:
#         opts.binary_location = BINARY_LOCATION
#     opts.set_capability("pageLoadStrategy", PAGELOAD_STRATEGY)
#     driver = webdriver.Chrome(options=opts)
#     driver.implicitly_wait(IMPLICIT_WAIT)
#     return driver

# # =========================
# # ---- Helper functions ---
# # =========================

# def wait_present(driver, xpath, timeout=DEFAULT_TIMEOUT):
#     return W(driver, timeout).until(EC.presence_of_element_located((By.XPATH, xpath)))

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
#     for xp in [
#         "//button[normalize-space()='Accept' or normalize-space()='Accept all']",
#         "//button[contains(.,'Accept all')]",
#         "//button[contains(.,'Got it')]",
#         "//button[normalize-space()='I agree']",
#         "//div[@role='dialog']//button[normalize-space()='Close']",
#         "//button[contains(.,'Dismiss')]",
#     ]:
#         try:
#             driver.find_element(By.XPATH, xp).click()
#             time.sleep(0.4)
#         except Exception:
#             pass

# def scroll_to_bottom_until_stable(driver, card_xpath: str, pause: float) -> None:
#     idle_rounds = 0
#     last_count = 0
#     while True:
#         cards = driver.find_elements(By.XPATH, card_xpath)
#         count = len(cards)
#         idle_rounds = idle_rounds + 1 if count == last_count else 0
#         last_count = count
#         if idle_rounds >= SCROLL_MAX_IDLE_ROUNDS:
#             break
#         driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
#         time.sleep(pause)
#         driver.execute_script("window.scrollBy(0, -200);")
#         time.sleep(0.25)
#         driver.execute_script("window.scrollBy(0, 400);")
#         time.sleep(pause)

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
#     # also catch obfuscated "[at]" / "(at)" styles
#     emails = set(re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text or ""))
#     text2 = (text or "").replace("[at]", "@").replace("(at)", "@").replace(" at ", "@")
#     emails |= set(re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text2))
#     return emails

# def extract_domain(href: str) -> str:
#     try:
#         return urlparse(href).netloc.lower()
#     except Exception:
#         return ""

# def is_devfolio_details_link(href: str) -> bool:
#     if not href:
#         return False
#     dom = extract_domain(href)
#     return (dom.endswith(".devfolio.co")) and (dom != "devfolio.co")

# def uniq_keep_order(items: List[str]) -> List[str]:
#     seen, out = set(), []
#     for it in items:
#         if it and it not in seen:
#             seen.add(it); out.append(it)
#     return out

# def clean_mailto(href: str) -> str:
#     try:
#         addr = href.split("mailto:", 1)[1]
#         addr = addr.split("?", 1)[0]
#         return unquote(addr.strip())
#     except Exception:
#         return href

# def split_str_list(s: str) -> List[str]:
#     if not s:
#         return []
#     return [x.strip() for x in s.split(";") if x.strip()]

# def merge_field(existing: str, new_values: List[str]) -> str:
#     if FORCE_OVERWRITE:
#         return "; ".join(uniq_keep_order(new_values))
#     merged = uniq_keep_order(split_str_list(existing) + list(new_values))
#     return "; ".join(merged)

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
#             email_input = W(driver, 20).until(EC.presence_of_element_located((
#                 By.XPATH, "//div[@role='dialog']//input[@placeholder='Enter your email or username']")))
#             break
#         except TimeoutException:
#             continue
#     if email_input is None:
#         driver.get("https://devfolio.co/")
#         dismiss_banners(driver)
#         safe_click(driver, "//a[contains(@href,'/signin') or contains(.,'Sign in')]", timeout=25)
#         email_input = wait_present(driver, "//div[@role='dialog']//input[@placeholder='Enter your email or username']", timeout=25)
#     email_input.clear(); email_input.send_keys(EMAIL)
#     safe_click(driver, "//div[@role='dialog']//button[@type='submit' and (.//div[normalize-space()='Continue'] or normalize-space()='Continue')]", timeout=25)
#     pwd = wait_present(driver, "//div[@role='dialog']//input[@type='password' or @data-test='password' or @id='password']", timeout=30)
#     pwd.clear(); pwd.send_keys(PASSWORD)
#     safe_click(driver, "//div[@role='dialog']//button[@type='submit' and (.//div[normalize-space()='Sign in'] or normalize-space()='Sign in')]", timeout=30)
#     W(driver, 40).until(EC.any_of(
#         EC.presence_of_element_located((By.XPATH, "//nav//ul[contains(@class,'SegmentedControl')]")),
#         EC.presence_of_element_located((By.XPATH, "//a[contains(@href,'/profile') or contains(@href,'/settings')]"))
#     ))

# # =========================
# # ---- Navigation (list) ---
# # =========================

# def go_to_open_hackathons(driver):
#     driver.get("https://devfolio.co/hackathons/open")
#     wait_present(driver, "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]", timeout=30)

# def click_past_button_or_fallback(driver):
#     try:
#         safe_click(driver, "//a[@href='/hackathons/past' and descendant::*[contains(normalize-space(),'All past hackathons')]]", timeout=10)
#         return
#     except Exception:
#         pass
#     try:
#         safe_click(driver, "//a[contains(@href,'/hackathons/past') and .//*[contains(normalize-space(),'All past hackathons')]]", timeout=8)
#         return
#     except Exception:
#         pass
#     driver.get("https://devfolio.co/hackathons/past")

# def go_to_past_hackathons(driver):
#     go_to_open_hackathons(driver)
#     time.sleep(0.8)
#     click_past_button_or_fallback(driver)
#     wait_present(driver, "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]", timeout=30)
#     scroll_to_bottom_until_stable(
#         driver,
#         "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]",
#         pause=SCROLL_PAUSE_PAST
#     )

# def collect_cards_and_links(driver) -> List[Dict]:
#     card_xpath = "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]"
#     cards = driver.find_elements(By.XPATH, card_xpath)
#     results = []
#     for card in cards:
#         href = ""
#         name = ""
#         try:
#             for a in card.find_elements(By.XPATH, ".//a[starts-with(@href,'http')]"):
#                 h = a.get_attribute("href") or ""
#                 if is_devfolio_details_link(h):
#                     href = h; break
#         except Exception:
#             pass
#         try:
#             h3 = card.find_element(By.XPATH, ".//h3"); name = h3.text.strip()
#         except Exception:
#             try: name = card.text.split("\n")[0].strip()
#             except Exception: name = ""
#         text = ""
#         try: text = card.text
#         except Exception: pass
#         mode = "Online" if "Online" in text else ("Offline" if "Offline" in text else "")
#         status = "Closed" if "Closed" in text else ("Open" if "Open" in text else "")
#         starts = next((ln.strip() for ln in text.splitlines() if "Starts " in ln), "")
#         participants = next((ln.strip() for ln in text.splitlines() if "participating" in ln), "")
#         if href:
#             results.append({
#                 "url": href,
#                 "name_card": name,
#                 "mode": mode,
#                 "status": status,
#                 "starts": starts,
#                 "participants": participants,
#             })
#     # de-dup
#     seen, unique = set(), []
#     for r in results:
#         if r["url"] not in seen:
#             seen.add(r["url"]); unique.append(r)
#     return unique

# # =========================
# # ---- Details scraping ----
# # =========================

# def extract_title(driver) -> str:
#     for xp in ["//h1", "//header//h1", "//div[contains(@class,'header')]//h1", "//h2"]:
#         try:
#             el = W(driver, 8).until(EC.presence_of_element_located((By.XPATH, xp)))
#             txt = el.text.strip()
#             if txt: return txt
#         except Exception:
#             pass
#     try: return (driver.title or "").strip()
#     except Exception: return ""

# def categorize_links(hrefs: List[str]) -> Dict[str, List[str]]:
#     out = {k: [] for k in [
#         "discord","twitter","instagram","facebook","linkedin","github","telegram","whatsapp","linktree","external_sites"
#     ]}
#     for h in hrefs:
#         hl = h.lower()
#         if "discord.gg" in hl or "discord.com" in hl: out["discord"].append(h)
#         elif "x.com/" in hl or "twitter.com/" in hl: out["twitter"].append(h)
#         elif "instagram.com" in hl: out["instagram"].append(h)
#         elif "facebook.com" in hl: out["facebook"].append(h)
#         elif "linkedin.com" in hl: out["linkedin"].append(h)
#         elif "github.com" in hl: out["github"].append(h)
#         elif "t.me/" in hl or "telegram.me/" in hl or "telegram.org/" in hl: out["telegram"].append(h)
#         elif "whatsapp.com" in hl or "wa.me/" in hl: out["whatsapp"].append(h)
#         elif "linktr.ee" in hl: out["linktree"].append(h)
#         else:
#             dom = extract_domain(h)
#             if dom and not dom.endswith("devfolio.co"):
#                 out["external_sites"].append(h)
#     for k in out.keys():
#         out[k] = uniq_keep_order(out[k])
#     return out

# def scrape_details_page(driver) -> Dict:
#     title = extract_title(driver)
#     mailto_emails = set()
#     try:
#         for m in driver.find_elements(By.XPATH, "//a[starts-with(@href,'mailto:')]"):
#             href = m.get_attribute("href") or ""
#             if href: mailto_emails.add(clean_mailto(href))
#     except Exception:
#         pass
#     all_text = page_text(driver)
#     regex_emails = find_emails_in_text(all_text)
#     hrefs = []
#     try:
#         for a in driver.find_elements(By.XPATH, "//a[@href]"):
#             h = a.get_attribute("href") or ""
#             if h and h.startswith("http"): hrefs.append(h)
#     except Exception:
#         pass
#     links = categorize_links(uniq_keep_order(hrefs))
#     return {
#         "title": title,
#         "emails_on_details": sorted(uniq_keep_order(list(mailto_emails | regex_emails))),
#         "links": links
#     }

# def discover_contactish_urls(root_url: str, hrefs: List[str]) -> List[str]:
#     base = f"{urlparse(root_url).scheme}://{urlparse(root_url).netloc}"
#     picks = []
#     for h in hrefs:
#         hl = h.lower()
#         if any(k in hl for k in CONTACT_LINK_KEYWORDS):
#             picks.append(h)
#     # add obvious paths if same domain
#     for k in ("/contact", "/contact-us", "/about", "/team", "/support"):
#         try:
#             cand = urljoin(base, k)
#             picks.append(cand)
#         except Exception:
#             pass
#     return uniq_keep_order(picks)

# def scrape_external_sites_for_emails(driver, urls: List[str], timeout: int = EXTERNAL_SITE_TIMEOUT) -> Tuple[Set[str], List[str]]:
#     found = set()
#     visited = []
#     for url in urls[:MAX_EXTERNAL_SITES_PER_HACK]:
#         try:
#             open_in_new_tab(driver, url)
#             try:
#                 W(driver, timeout).until(lambda d: d.execute_script("return document.readyState") in ("complete", "interactive"))
#             except Exception:
#                 pass
#             txt = page_text(driver)
#             found |= find_emails_in_text(txt)
#             # grab links on this page and hit "contactish" ones quickly
#             inner_hrefs = []
#             try:
#                 for a in driver.find_elements(By.XPATH, "//a[@href]"):
#                     h = a.get_attribute("href") or ""
#                     if h.startswith("http"): inner_hrefs.append(h)
#             except Exception:
#                 pass
#             for cu in discover_contactish_urls(url, uniq_keep_order(inner_hrefs))[:2]:
#                 try:
#                     open_in_new_tab(driver, cu)
#                     try:
#                         W(driver, int(timeout/2)).until(lambda d: d.execute_script("return document.readyState") in ("complete", "interactive"))
#                     except Exception:
#                         pass
#                     found |= find_emails_in_text(page_text(driver))
#                 except Exception:
#                     pass
#                 finally:
#                     try: close_current_tab(driver)
#                     except Exception: pass
#             visited.append(url)
#         except Exception:
#             pass
#         finally:
#             try: close_current_tab(driver)
#             except Exception:
#                 try: driver.switch_to.window(driver.window_handles[0])
#                 except Exception: pass
#         time.sleep(0.4)
#     return found, visited

# # =========================
# # ---- CSV helpers --------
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
#     if not val: return ""
#     if isinstance(val, (list, tuple, set)):
#         return "; ".join([str(x) for x in val if x])
#     return str(val)

# def read_existing_urls(path: str) -> Set[str]:
#     urls = set()
#     if not os.path.exists(path):
#         return urls
#     try:
#         with open(path, "r", newline="", encoding="utf-8") as f:
#             r = csv.DictReader(f)
#             for row in r:
#                 u = (row.get("hackathon_url") or "").strip()
#                 if u: urls.add(u)
#     except Exception:
#         pass
#     return urls

# def append_rows_dedup(path: str, rows: List[Dict[str, str]]) -> int:
#     existing = read_existing_urls(path)
#     is_new_file = not os.path.exists(path)
#     new_rows = [r for r in rows if (r.get("hackathon_url") or "") not in existing]
#     mode = "a" if not is_new_file else "w"
#     with open(path, mode, newline="", encoding="utf-8") as f:
#         w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
#         if is_new_file:
#             w.writeheader()
#         for r in new_rows:
#             w.writerow(r)
#     return len(new_rows)

# def read_csv_rows(path: str) -> List[Dict[str, str]]:
#     if not os.path.exists(path):
#         return []
#     with open(path, "r", newline="", encoding="utf-8") as f:
#         r = csv.DictReader(f)
#         rows = [dict(row) for row in r]
#     # ensure columns
#     for row in rows:
#         for col in CSV_COLUMNS:
#             row.setdefault(col, "")
#     return rows

# def write_csv_rows_atomic(path: str, rows: List[Dict[str, str]]):
#     tmp = path + ".tmp"
#     with open(tmp, "w", newline="", encoding="utf-8") as f:
#         w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
#         w.writeheader()
#         for r in rows:
#             w.writerow({k: r.get(k, "") for k in CSV_COLUMNS})
#     os.replace(tmp, path)

# # =========================
# # -------- Modes ----------
# # =========================

# def mode_scrape_past(driver):
#     all_rows: List[Dict[str, str]] = []
#     if SCRAPE_PAST:
#         go_to_past_hackathons(driver)
#         past_cards = collect_cards_and_links(driver)
#         if not past_cards:
#             print("No hackathon cards found on /hackathons/past", file=sys.stderr)

#         for card in past_cards:
#             url = card["url"]
#             try:
#                 open_in_new_tab(driver, url)
#                 _ = extract_title(driver)
#             except Exception:
#                 try: driver.get(url)
#                 except Exception: pass
#             try:
#                 W(driver, 20).until(lambda d: is_devfolio_details_link(d.current_url))
#             except Exception:
#                 pass

#             detail = scrape_details_page(driver)
#             emails_details = set(detail.get("emails_on_details", []))
#             links = detail.get("links", {}) or {}
#             emails_ext = set()
#             if FOLLOW_EXTERNAL_LINKS:
#                 external_sites = links.get("external_sites", [])
#                 if external_sites:
#                     ext_found, _visited = scrape_external_sites_for_emails(driver, external_sites, timeout=EXTERNAL_SITE_TIMEOUT)
#                     emails_ext = ext_found

#             row = {
#                 "hackathon_name_card": card.get("name_card", ""),
#                 "hackathon_title_details": detail.get("title", ""),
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
#             all_rows.append(row)

#             try:
#                 if len(driver.window_handles) > 1:
#                     close_current_tab(driver)
#             except Exception:
#                 pass
#             time.sleep(0.35)

#     written = append_rows_dedup(OUTPUT_CSV, all_rows)
#     print(f"✅ Past hackathons: scraped {len(all_rows)} rows, appended {written} new rows to {OUTPUT_CSV}")

# def mode_enrich_from_csv(driver, start_line: int):
#     """
#     Enrich existing CSV rows by visiting hackathon_url and external sites.
#     start_line: 1-based index of CSV file (header is line 1).
#     """
#     rows = read_csv_rows(OUTPUT_CSV)
#     if not rows:
#         print(f"No CSV found at {OUTPUT_CSV} to enrich.", file=sys.stderr)
#         return

#     # line numbers: header=1, first data row=2
#     first_data_line = 2
#     processed = 0
#     total = 0

#     for idx, row in enumerate(rows, start=first_data_line):
#         total += 1
#         if idx < start_line:
#             continue  # before resume line

#         url = (row.get("hackathon_url") or "").strip()
#         if not url:
#             continue

#         # Open details page
#         try:
#             try:
#                 open_in_new_tab(driver, url)
#             except Exception:
#                 driver.get(url)
#             try:
#                 W(driver, 20).until(lambda d: is_devfolio_details_link(d.current_url))
#             except Exception:
#                 pass
#             detail = scrape_details_page(driver)
#             emails_details = set(detail.get("emails_on_details", []))
#             links = detail.get("links", {}) or {}

#             # External sites → emails
#             emails_ext = set()
#             visited_sites = []
#             if FOLLOW_EXTERNAL_LINKS:
#                 external_sites = links.get("external_sites", [])
#                 if external_sites:
#                     emails_ext, visited_sites = scrape_external_sites_for_emails(
#                         driver, external_sites, timeout=EXTERNAL_SITE_TIMEOUT
#                     )

#             # Merge / overwrite per setting
#             if FORCE_OVERWRITE or not row.get("hackathon_title_details"):
#                 row["hackathon_title_details"] = detail.get("title", "") or row.get("hackathon_title_details","")

#             row["emails_details"] = merge_field(row.get("emails_details",""), sorted(emails_details))
#             row["emails_external_sites"] = merge_field(row.get("emails_external_sites",""), sorted(emails_ext))

#             # socials / sites
#             for key, csv_key in [
#                 ("external_sites","website_links"),
#                 ("discord","discord_links"),
#                 ("twitter","twitter_links"),
#                 ("instagram","instagram_links"),
#                 ("facebook","facebook_links"),
#                 ("linkedin","linkedin_links"),
#                 ("github","github_links"),
#                 ("telegram","telegram_links"),
#                 ("whatsapp","whatsapp_links"),
#                 ("linktree","linktree_links"),
#             ]:
#                 row[csv_key] = merge_field(row.get(csv_key,""), links.get(key, []))

#             processed += 1
#         except Exception as e:
#             # keep row as-is on failure
#             print(f"[WARN] Row {idx}: failed to enrich {url}: {e}", file=sys.stderr)
#         finally:
#             try:
#                 if len(driver.window_handles) > 1:
#                     close_current_tab(driver)
#             except Exception:
#                 pass
#             time.sleep(0.3)

#     write_csv_rows_atomic(OUTPUT_CSV, rows)
#     print(f"✅ Enriched {processed} rows starting from line {start_line} (out of {total} considered). Updated {OUTPUT_CSV} atomically.")

# # =========================
# # -------- Main -----------
# # =========================

# def main():
#     driver = build_driver()
#     try:
#         login(driver)
#         if MODE == "SCRAPE_PAST":
#             mode_scrape_past(driver)
#         elif MODE == "ENRICH_FROM_CSV":
#             mode_enrich_from_csv(driver, RESUME_FROM_ROW)
#         else:
#             print(f"Unknown MODE={MODE}. Use SCRAPE_PAST or ENRICH_FROM_CSV.", file=sys.stderr)
#     finally:
#         try: driver.quit()
#         except Exception: pass

# if __name__ == "__main__":
#     main()


#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Devfolio Hackathons scraper (append + resume/enrich).

NEW:
- ENRICH_FROM_CSV mode: reads your existing CSV and *continues* from a
  given line number (1-based, header is line 1), visiting each hackathon_url,
  scraping details + external sites, and writing updates back atomically.
- Merges values by default (dedup); set FORCE_OVERWRITE=true to replace.
- Smarter external-site discovery: prioritizes /contact, /about, /team,
  and scans those pages too (within a time budget).
- More resilient waits + scrolls on SPA pages.
- Incremental saving: saves data after each row to prevent data loss.
- Fallback mechanism: uses temporary file to ensure data resilience on interruption.

Run examples:
  MODE=SCRAPE_PAST python3 devfolio_emails.py
  MODE=ENRICH_FROM_CSV RESUME_FROM_ROW=553 python3 devfolio_emails.py
"""

import os
import re
import csv
import time
import sys
import tempfile
import shutil
from urllib.parse import unquote, urlparse, urljoin
from pathlib import Path
from typing import List, Dict, Set, Tuple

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

OUTPUT_CSV = "devfolio_open_hackathons.csv"   # same file, updated atomically

# Modes
MODE = os.environ.get("MODE", "ENRICH_FROM_CSV").upper()  # SCRAPE_PAST | ENRICH_FROM_CSV
RESUME_FROM_ROW = int(os.environ.get("RESUME_FROM_ROW", "851"))  # 1-based, header = 1
FORCE_OVERWRITE = os.environ.get("FORCE_OVERWRITE", "false").lower() in ("1","true","yes")

# Browser behavior
HEADLESS = os.environ.get("HEADLESS", "false").lower() in ("1","true","yes")
REUSE_PROFILE = True
PROFILE_DIR = os.environ.get("DEVFOLIO_PROFILE_DIR", str(Path.home() / ".devfolio_chrome_profile"))
BINARY_LOCATION = os.environ.get("CHROME_BINARY", None)

PAGELOAD_STRATEGY = "eager"
IMPLICIT_WAIT = 0
DEFAULT_TIMEOUT = 30

# Scraping behavior
SCROLL_PAUSE_OPEN = 1.2
SCROLL_PAUSE_PAST = 1.8
SCROLL_MAX_IDLE_ROUNDS = 4

FOLLOW_EXTERNAL_LINKS = True
EXTERNAL_SITE_TIMEOUT = 18
MAX_EXTERNAL_SITES_PER_HACK = 3
CONTACT_LINK_KEYWORDS = ("contact", "support", "about", "team", "privacy", "terms")

# Toggle segments (when MODE=SCRAPE_PAST)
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
        time.sleep(pause)
        driver.execute_script("window.scrollBy(0, -200);")
        time.sleep(0.25)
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
    # also catch obfuscated "[at]" / "(at)" styles
    emails = set(re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text or ""))
    text2 = (text or "").replace("[at]", "@").replace("(at)", "@").replace(" at ", "@")
    emails |= set(re.findall(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text2))
    return emails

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

def split_str_list(s: str) -> List[str]:
    if not s:
        return []
    return [x.strip() for x in s.split(";") if x.strip()]

def merge_field(existing: str, new_values: List[str]) -> str:
    if FORCE_OVERWRITE:
        return "; ".join(uniq_keep_order(new_values))
    merged = uniq_keep_order(split_str_list(existing) + list(new_values))
    return "; ".join(merged)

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
# ---- Navigation (list) ---
# =========================

def go_to_open_hackathons(driver):
    driver.get("https://devfolio.co/hackathons/open")
    wait_present(driver, "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]", timeout=30)

def click_past_button_or_fallback(driver):
    try:
        safe_click(driver, "//a[@href='/hackathons/past' and descendant::*[contains(normalize-space(),'All past hackathons')]]", timeout=10)
        return
    except Exception:
        pass
    try:
        safe_click(driver, "//a[contains(@href,'/hackathons/past') and .//*[contains(normalize-space(),'All past hackathons')]]", timeout=8)
        return
    except Exception:
        pass
    driver.get("https://devfolio.co/hackathons/past")

def go_to_past_hackathons(driver):
    go_to_open_hackathons(driver)
    time.sleep(0.8)
    click_past_button_or_fallback(driver)
    wait_present(driver, "//div[contains(@class,'CompactHackathonCard') or contains(@class,'CompactHackathonCard__StyledCard')]", timeout=30)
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
    # de-dup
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

def discover_contactish_urls(root_url: str, hrefs: List[str]) -> List[str]:
    base = f"{urlparse(root_url).scheme}://{urlparse(root_url).netloc}"
    picks = []
    for h in hrefs:
        hl = h.lower()
        if any(k in hl for k in CONTACT_LINK_KEYWORDS):
            picks.append(h)
    # add obvious paths if same domain
    for k in ("/contact", "/contact-us", "/about", "/team", "/support"):
        try:
            cand = urljoin(base, k)
            picks.append(cand)
        except Exception:
            pass
    return uniq_keep_order(picks)

def scrape_external_sites_for_emails(driver, urls: List[str], timeout: int = EXTERNAL_SITE_TIMEOUT) -> Tuple[Set[str], List[str]]:
    found = set()
    visited = []
    for url in urls[:MAX_EXTERNAL_SITES_PER_HACK]:
        try:
            open_in_new_tab(driver, url)
            try:
                W(driver, timeout).until(lambda d: d.execute_script("return document.readyState") in ("complete", "interactive"))
            except Exception:
                pass
            txt = page_text(driver)
            found |= find_emails_in_text(txt)
            # grab links on this page and hit "contactish" ones quickly
            inner_hrefs = []
            try:
                for a in driver.find_elements(By.XPATH, "//a[@href]"):
                    h = a.get_attribute("href") or ""
                    if h.startswith("http"): inner_hrefs.append(h)
            except Exception:
                pass
            for cu in discover_contactish_urls(url, uniq_keep_order(inner_hrefs))[:2]:
                try:
                    open_in_new_tab(driver, cu)
                    try:
                        W(driver, int(timeout/2)).until(lambda d: d.execute_script("return document.readyState") in ("complete", "interactive"))
                    except Exception:
                        pass
                    found |= find_emails_in_text(page_text(driver))
                except Exception:
                    pass
                finally:
                    try: close_current_tab(driver)
                    except Exception: pass
            visited.append(url)
        except Exception:
            pass
        finally:
            try: close_current_tab(driver)
            except Exception:
                try: driver.switch_to.window(driver.window_handles[0])
                except Exception: pass
        time.sleep(0.4)
    return found, visited

# =========================
# ---- CSV helpers --------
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

def read_csv_rows(path: str) -> List[Dict[str, str]]:
    if not os.path.exists(path):
        return []
    with open(path, "r", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        rows = [dict(row) for row in r]
    # ensure columns
    for row in rows:
        for col in CSV_COLUMNS:
            row.setdefault(col, "")
    return rows

def write_csv_rows_atomic(path: str, rows: List[Dict[str, str]]):
    tmp = path + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CSV_COLUMNS})
    os.replace(tmp, path)

def save_incremental(path: str, rows: List[Dict[str, str]], temp_file: str):
    """
    Save rows incrementally to a temporary file and periodically merge to the main CSV.
    """
    # Write to temporary file
    with open(temp_file, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in CSV_COLUMNS})
    
    # Atomically merge to main CSV
    write_csv_rows_atomic(path, rows)

# =========================
# -------- Modes ----------
# =========================

def mode_scrape_past(driver):
    all_rows: List[Dict[str, str]] = []
    if SCRAPE_PAST:
        go_to_past_hackathons(driver)
        past_cards = collect_cards_and_links(driver)
        if not past_cards:
            print("No hackathon cards found on /hackathons/past", file=sys.stderr)

        for card in past_cards:
            url = card["url"]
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
                    ext_found, _visited = scrape_external_sites_for_emails(driver, external_sites, timeout=EXTERNAL_SITE_TIMEOUT)
                    emails_ext = ext_found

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
            time.sleep(0.35)

    written = append_rows_dedup(OUTPUT_CSV, all_rows)
    print(f"✅ Past hackathons: scraped {len(all_rows)} rows, appended {written} new rows to {OUTPUT_CSV}")

def mode_enrich_from_csv(driver, start_line: int):
    """
    Enrich existing CSV rows by visiting hackathon_url and external sites.
    start_line: 1-based index of CSV file (header is line 1).
    Saves incrementally after each row to prevent data loss.
    """
    rows = read_csv_rows(OUTPUT_CSV)
    if not rows:
        print(f"No CSV found at {OUTPUT_CSV} to enrich.", file=sys.stderr)
        return

    # Create a temporary file for incremental saving
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as temp_file:
        temp_file_path = temp_file.name

    try:
        # line numbers: header=1, first data row=2
        first_data_line = 2
        processed = 0
        total = 0

        for idx, row in enumerate(rows, start=first_data_line):
            total += 1
            if idx < start_line:
                continue  # before resume line

            url = (row.get("hackathon_url") or "").strip()
            if not url:
                continue

            # Open details page
            try:
                try:
                    open_in_new_tab(driver, url)
                except Exception:
                    driver.get(url)
                try:
                    W(driver, 20).until(lambda d: is_devfolio_details_link(d.current_url))
                except Exception:
                    pass
                detail = scrape_details_page(driver)
                emails_details = set(detail.get("emails_on_details", []))
                links = detail.get("links", {}) or {}

                # External sites → emails
                emails_ext = set()
                visited_sites = []
                if FOLLOW_EXTERNAL_LINKS:
                    external_sites = links.get("external_sites", [])
                    if external_sites:
                        emails_ext, visited_sites = scrape_external_sites_for_emails(
                            driver, external_sites, timeout=EXTERNAL_SITE_TIMEOUT
                        )

                # Merge / overwrite per setting
                if FORCE_OVERWRITE or not row.get("hackathon_title_details"):
                    row["hackathon_title_details"] = detail.get("title", "") or row.get("hackathon_title_details","")

                row["emails_details"] = merge_field(row.get("emails_details",""), sorted(emails_details))
                row["emails_external_sites"] = merge_field(row.get("emails_external_sites",""), sorted(emails_ext))

                # socials / sites
                for key, csv_key in [
                    ("external_sites","website_links"),
                    ("discord","discord_links"),
                    ("twitter","twitter_links"),
                    ("instagram","instagram_links"),
                    ("facebook","facebook_links"),
                    ("linkedin","linkedin_links"),
                    ("github","github_links"),
                    ("telegram","telegram_links"),
                    ("whatsapp","whatsapp_links"),
                    ("linktree","linktree_links"),
                ]:
                    row[csv_key] = merge_field(row.get(csv_key,""), links.get(key, []))

                processed += 1
                # Save incrementally after each row
                save_incremental(OUTPUT_CSV, rows, temp_file_path)
                print(f"✅ Processed row {idx}, saved incrementally to {OUTPUT_CSV}")
            except Exception as e:
                # keep row as-is on failure
                print(f"[WARN] Row {idx}: failed to enrich {url}: {e}", file=sys.stderr)
            finally:
                try:
                    if len(driver.window_handles) > 1:
                        close_current_tab(driver)
                except Exception:
                    pass
                time.sleep(0.3)

        print(f"✅ Enriched {processed} rows starting from line {start_line} (out of {total} considered). Updated {OUTPUT_CSV} atomically.")
    except KeyboardInterrupt:
        print(f"\n[INFO] Interrupted by user. Saving current progress to {OUTPUT_CSV}...")
        save_incremental(OUTPUT_CSV, rows, temp_file_path)
        print(f"✅ Progress saved to {OUTPUT_CSV}")
        raise
    finally:
        # Clean up temporary file
        try:
            os.unlink(temp_file_path)
        except Exception:
            pass

# =========================
# -------- Main -----------
# =========================

def main():
    driver = build_driver()
    try:
        login(driver)
        if MODE == "SCRAPE_PAST":
            mode_scrape_past(driver)
        elif MODE == "ENRICH_FROM_CSV":
            mode_enrich_from_csv(driver, RESUME_FROM_ROW)
        else:
            print(f"Unknown MODE={MODE}. Use SCRAPE_PAST or ENRICH_FROM_CSV.", file=sys.stderr)
    finally:
        try: driver.quit()
        except Exception: pass

if __name__ == "__main__":
    main()
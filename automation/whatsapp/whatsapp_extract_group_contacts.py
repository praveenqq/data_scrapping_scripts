# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-

# """
# WhatsApp Web – Group/Community participants extractor (Zero-argument)

# Run:
#   python3 whatsapp_extract_group_contacts.py

# Preset:
#   GROUP_NAME = "VØID:v1 Community"
#   CSV_PATH   = "contacts.csv"

# Changes for your DOM:
# - To open the info drawer we click the avatar inside the chat header:
#     //*[@id='main']//header//*[@title='Profile details' and @role='button']
# - We then wait for either "Community info" or "Group info".
# - When scraping, we accept either "Participants" or "Members".
# """

# import csv
# import os
# import re
# import time
# from dataclasses import dataclass
# from typing import List, Optional

# from selenium import webdriver
# from selenium.common.exceptions import TimeoutException, JavascriptException, NoSuchElementException
# from selenium.webdriver import ActionChains
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.common.by import By
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC

# # ===================== PRESETS (edit if needed) =====================
# GROUP_NAME    = "VØID:v1 Community"
# CSV_PATH      = "contacts.csv"
# HEADLESS      = False
# USER_DATA_DIR = None  # e.g. os.path.expanduser("~/.config/whatsapp-profile")
# # ===================================================================

# HOME_WAIT = 60
# SEARCH_RESULT_WAIT = 25
# OPEN_CHAT_WAIT = 20
# INFO_PANEL_WAIT = 20
# SCROLL_PAUSE = 0.25
# PARTICIPANT_SCROLL_LIMIT = 200

# def ts() -> str:
#     return time.strftime("%Y-%m-%d %H:%M:%S  ")

# def log(msg: str):
#     print(f"{ts()}· {msg}", flush=True)

# def warn(msg: str):
#     print(f"{ts()}WARNING: {msg}", flush=True)

# def err(msg: str):
#     print(f"{ts()}ERROR: {msg}", flush=True)

# def build_driver() -> webdriver.Chrome:
#     opts = Options()
#     if HEADLESS:
#         opts.add_argument("--headless=new")
#     opts.add_argument("--disable-gpu")
#     opts.add_argument("--no-sandbox")
#     opts.add_argument("--disable-dev-shm-usage")
#     opts.add_argument("--window-size=1280,1000")
#     if USER_DATA_DIR:
#         opts.add_argument(f"--user-data-dir={USER_DATA_DIR}")
#     driver = webdriver.Chrome(options=opts)
#     driver.set_page_load_timeout(120)
#     return driver

# def wait_for_home(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "side")))
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "pane-side")))
#         return True
#     except TimeoutException:
#         return False

# def find_search_box(wait: WebDriverWait):
#     d = wait._driver
#     selectors = [
#         "//div[@role='textbox' and @contenteditable='true' and contains(@aria-label,'Search input')]",
#         "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true']",
#         "//div[@role='textbox' and @contenteditable='true' and contains(@aria-label,'Search')]",
#         "//div[@id='side']//div[@role='textbox' and @contenteditable='true']",
#     ]
#     for xp in selectors:
#         try:
#             el = WebDriverWait(d, 12).until(EC.presence_of_element_located((By.XPATH, xp)))
#             WebDriverWait(d, 6).until(EC.visibility_of(el))
#             return el
#         except TimeoutException:
#             continue
#     return None

# def clear_and_type(el, text: str):
#     try:
#         el.click()
#         time.sleep(0.05)
#         el.send_keys(Keys.CONTROL + "a")
#         time.sleep(0.05)
#         el.send_keys(Keys.BACK_SPACE)
#         time.sleep(0.05)
#         el.send_keys(text)
#     except Exception as e:
#         warn(f"Typing failed (will try JS): {e}")
#         try:
#             el._parent.execute_script("arguments[0].innerText = arguments[1];", el, text)
#         except Exception as e2:
#             err(f"JS set text failed: {e2}")
#             raise

# def click_row_container_for_label(wait: WebDriverWait, group_name: str, search_el) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, SEARCH_RESULT_WAIT).until(
#             EC.presence_of_element_located((
#                 By.XPATH,
#                 "//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]"
#             ))
#         )
#     except TimeoutException:
#         err("Search results grid did not appear.")
#         return False

#     try:
#         label = WebDriverWait(d, 12).until(
#             EC.presence_of_element_located((
#                 By.XPATH,
#                 f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]"
#                 f"//span[@title={repr(group_name)}]"
#             ))
#         )
#     except TimeoutException:
#         err(f"No search result label found for {group_name!r}.")
#         return False

#     row = None
#     for xp in [
#         "./ancestor::*[@tabindex and (@tabindex='0' or @tabindex='-1')][1]",
#         "./ancestor::*[@aria-selected][1]",
#         "./ancestor::*[@role='listitem'][1]",
#         "./ancestor::div[contains(@class,'_ak72') or contains(@class,'_ak7d')][1]",
#     ]:
#         try:
#             row = label.find_element(By.XPATH, xp)
#             break
#         except Exception:
#             row = None

#     if row is None:
#         try:
#             row = d.find_element(
#                 By.XPATH,
#                 f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]"
#                 f"//*[self::*[@role='listitem'] or self::*[@tabindex] or self::*[@aria-selected]]"
#                 f"[.//span[@title={repr(group_name)}]][1]"
#             )
#         except NoSuchElementException:
#             err(f"Could not resolve a clickable row for {group_name!r}.")
#             return False

#     try:
#         d.execute_script("arguments[0].scrollIntoView({block:'center'});", row)
#     except JavascriptException:
#         pass
#     time.sleep(0.15)

#     clicked = False
#     try:
#         d.execute_script("arguments[0].click();", row)
#         clicked = True
#     except Exception as e:
#         warn(f"JS click failed: {e}")
#         try:
#             ActionChains(d).move_to_element(row).pause(0.05).click(row).perform()
#             clicked = True
#         except Exception as e2:
#             warn(f"ActionChains click failed: {e2}")
#             try:
#                 row.click()
#                 clicked = True
#             except Exception as e3:
#                 warn(f"Native click failed: {e3}")
#                 clicked = False

#     if clicked and wait_for_chat_open(wait, group_name):
#         return True

#     # Fallback via keyboard
#     try:
#         d.execute_script("arguments[0].focus();", row)
#         time.sleep(0.05)
#         row.send_keys(Keys.ENTER)
#         if wait_for_chat_open(wait, group_name):
#             return True
#     except Exception as e:
#         warn(f"Focus+Enter on row failed: {e}")

#     try:
#         search_el.send_keys(Keys.DOWN)
#         time.sleep(0.05)
#         search_el.send_keys(Keys.ENTER)
#         if wait_for_chat_open(wait, group_name):
#             return True
#     except Exception as e:
#         warn(f"Down+Enter from search failed: {e}")

#     return False

# def wait_for_chat_open(wait: WebDriverWait, group_name: str) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, OPEN_CHAT_WAIT).until(EC.presence_of_element_located((By.ID, "main")))
#     except TimeoutException:
#         return False

#     title_xpaths = [
#         f"//div[@id='main']//header//*[@title={repr(group_name)}]",
#         f"//div[@id='main']//header//*[normalize-space(text())={repr(group_name)}]",
#     ]
#     deadline = time.time() + OPEN_CHAT_WAIT
#     while time.time() < deadline:
#         for xp in title_xpaths:
#             try:
#                 el = d.find_element(By.XPATH, xp)
#                 if el.is_displayed():
#                     return True
#             except Exception:
#                 pass
#         time.sleep(0.2)
#     return False

# def open_info_panel_from_header(wait: WebDriverWait) -> bool:
#     """
#     Clicks the avatar inside the chat header (per your DOM)
#     and waits for either 'Community info' or 'Group info' panel.
#     """
#     d = wait._driver
#     # 1) Get the header
#     try:
#         header = WebDriverWait(d, 10).until(
#             EC.presence_of_element_located((By.XPATH, "//div[@id='main']//header"))
#         )
#     except TimeoutException:
#         err("Chat header not found.")
#         return False

#     # 2) Click the specific avatar/button in header (title='Profile details')
#     targets = [
#         ".//*[@title='Profile details' and @role='button']",
#         ".//img[contains(@class,'_ao3e') or @alt='']",
#         ".",  # fallback: header itself
#     ]
#     clicked = False
#     for sub in targets:
#         try:
#             el = header if sub == "." else header.find_element(By.XPATH, sub)
#             try:
#                 d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
#             except Exception:
#                 pass
#             time.sleep(0.05)
#             try:
#                 d.execute_script("arguments[0].click();", el)
#                 clicked = True
#             except Exception:
#                 ActionChains(d).move_to_element(el).click(el).perform()
#                 clicked = True
#             if clicked:
#                 break
#         except Exception:
#             continue

#     if not clicked:
#         err("Could not click header avatar.")
#         return False

#     # 3) Wait for the info drawer to show either label
#     try:
#         WebDriverWait(d, INFO_PANEL_WAIT).until(
#             EC.presence_of_element_located((
#                 By.XPATH,
#                 "//*[self::h1 or self::div or self::span][contains(normalize-space(.),'Group info') or contains(normalize-space(.),'Community info')]"
#             ))
#         )
#         return True
#     except TimeoutException:
#         err("Info drawer did not appear after clicking header avatar.")
#         return False

# name_phone_re = re.compile(r"(\+\d[\d\s\-()]{5,}|\b\d{6,}\b)")

# @dataclass
# class Participant:
#     display_name: str
#     phone_hint: str

# def maybe_expand_members_section(wait: WebDriverWait):
#     """
#     On some UIs (communities), 'Members' may be a collapsed row.
#     Try to click it so listitems are rendered.
#     """
#     d = wait._driver
#     candidates = [
#         "//*[self::div or self::span or self::button][contains(translate(., 'PMBERSATIC', 'pmbersatic'), 'members')]",
#         "//*[self::div or self::span or self::button][contains(translate(., 'PMBERSATIC', 'pmbersatic'), 'participants')]",
#     ]
#     for xp in candidates:
#         try:
#             el = d.find_element(By.XPATH, xp)
#             # If it's a button-like container, click to expand
#             anc = el
#             for _ in range(3):
#                 role = anc.get_attribute("role") or ""
#                 if role in ("button", "tab") or anc.tag_name in ("button", "summary"):
#                     try:
#                         d.execute_script("arguments[0].click();", anc)
#                     except Exception:
#                         try:
#                             ActionChains(d).move_to_element(anc).click(anc).perform()
#                         except Exception:
#                             pass
#                     time.sleep(0.25)
#                     break
#                 try:
#                     anc = anc.find_element(By.XPATH, "./parent::*")
#                 except Exception:
#                     break
#         except Exception:
#             continue

# def scrape_participants(wait: WebDriverWait) -> List[Participant]:
#     d = wait._driver
#     participants: List[Participant] = []

#     # Try to ensure members section is visible (for communities)
#     maybe_expand_members_section(wait)

#     # Look for a scroller/list near a label that says Participants or Members
#     container_xpaths = [
#         # Typical "Participants" list container
#         "//*[contains(translate(., 'PMBERSATIC', 'pmbersatic'),'participants') or contains(translate(., 'PMBERSATIC', 'pmbersatic'),'members')]/following::*[@role='list' or @role='grid'][1]",
#         # Any region that has listitems
#         "//*[@role='region' or @aria-label][.//span[contains(translate(., 'PMBERSATIC', 'pmbersatic'),'participants') or contains(translate(., 'PMBERSATIC', 'pmbersatic'),'members')]]//*[self::div or self::section][descendant::*[@role='listitem']]",
#     ]

#     list_container = None
#     for xp in container_xpaths:
#         try:
#             list_container = d.find_element(By.XPATH, xp)
#             break
#         except Exception:
#             continue

#     if list_container is not None:
#         try:
#             list_items = list_container.find_elements(By.XPATH, ".//*[@role='listitem']")
#         except Exception:
#             list_items = []
#     else:
#         # Fallback: any listitem in the drawer
#         try:
#             list_items = d.find_elements(By.XPATH, "//*[@role='listitem']")
#         except Exception:
#             list_items = []

#     seen = set()

#     def parse_item(item) -> Optional[Participant]:
#         try:
#             # Pick visible text spans; first is usually display name
#             spans = item.find_elements(By.XPATH, ".//span[@dir='auto' and normalize-space(string())!='']")
#             text_candidates = [s.text.strip() for s in spans if s.is_displayed()]
#             if not text_candidates:
#                 txt = item.text.strip()
#                 text_candidates = [txt] if txt else []

#             if not text_candidates:
#                 return None

#             disp = text_candidates[0]
#             phone = ""
#             for t in text_candidates:
#                 m = name_phone_re.search(t)
#                 if m:
#                     phone = m.group(0)
#                     break

#             key = (disp, phone)
#             if key in seen:
#                 return None
#             seen.add(key)
#             return Participant(display_name=disp, phone_hint=phone)
#         except Exception:
#             return None

#     for li in list_items:
#         p = parse_item(li)
#         if p:
#             participants.append(p)

#     # Try to scroll the drawer to load more items
#     try:
#         scroll_hosts = d.find_elements(By.XPATH, "//*[@id='app']//div[contains(@style,'overflow') or contains(@class,'scroll')]")
#     except Exception:
#         scroll_hosts = []

#     for scroll_host in scroll_hosts[:2]:  # try a couple of likely scrollers
#         last_count = len(participants)
#         steps = 0
#         while steps < PARTICIPANT_SCROLL_LIMIT:
#             steps += 1
#             try:
#                 d.execute_script("arguments[0].scrollBy(0, 600);", scroll_host)
#             except Exception:
#                 break
#             time.sleep(SCROLL_PAUSE)
#             more_items = d.find_elements(By.XPATH, "//*[@role='listitem']")
#             for li in more_items:
#                 p = parse_item(li)
#                 if p:
#                     participants.append(p)
#             if len(participants) - last_count < 3 and steps > 6:
#                 break
#             last_count = len(participants)

#     return participants

# def save_csv(rows: List[Participant], path: str):
#     os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
#     with open(path, "w", newline="", encoding="utf-8") as f:
#         w = csv.writer(f)
#         w.writerow(["display_name", "phone_hint"])
#         for r in rows:
#             w.writerow([r.display_name, r.phone_hint])

# def process_group(wait: WebDriverWait, group_name: str) -> List[Participant]:
#     d = wait._driver
#     log(f"Processing chat: {group_name!r}")

#     search = find_search_box(wait)
#     if not search:
#         raise RuntimeError("Search box not found.")

#     log("Searching for chat…")
#     clear_and_type(search, group_name)
#     time.sleep(0.5)

#     ok = click_row_container_for_label(wait, group_name, search)
#     if not ok:
#         raise RuntimeError(f"Could not open chat for {group_name!r}")

#     log("Chat opened. Opening info drawer from header avatar…")
#     if not open_info_panel_from_header(wait):
#         raise RuntimeError("Failed to open info drawer.")

#     log("Scraping participants/members…")
#     members = scrape_participants(wait)
#     log(f"Found {len(members)} entries.")
#     return members

# def main():
#     print(f"{ts()}Opening WhatsApp Web… Scan the QR if prompted.")
#     driver = build_driver()
#     wait = WebDriverWait(driver, 30)

#     try:
#         driver.get("https://web.whatsapp.com/")
#         if not wait_for_home(wait):
#             raise RuntimeError("Home screen did not load (pane-side missing).")

#         print(f"{ts()}Logged in, chat list visible.")
#         participants = process_group(wait, GROUP_NAME)

#         if participants:
#             save_csv(participants, CSV_PATH)
#             print(f"{ts()}Saved CSV → {os.path.abspath(CSV_PATH)}")
#         else:
#             warn("No participants parsed. If this is a Community, the member list may be elsewhere in the drawer.")

#         print(f"{ts()}Done.")
#     except Exception as e:
#         err(f"{e}")
#     finally:
#         time.sleep(2)
#         driver.quit()

# if __name__ == "__main__":
#     main()




# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-

# """
# WhatsApp Web – Group/Community participants extractor (Community tab-aware)

# Run:
#   python3 whatsapp_extract_group_contacts.py

# Preset:
#   GROUP_NAME = "VØID:v1 Community"
#   CSV_PATH   = "contacts.csv"

# Notes:
# - Opens group/community chat, clicks header avatar to open info drawer.
# - If an Announcements/Community tablist exists, switches to the Community tab.
# - Clicks the "Community members" search header (magnifier bubble), then scrolls
#   the members list (and clicks "View all" if present) to load/parse all.
# - Falls back to generic Participants/Members scraping when needed.
# - Avoids brittle classnames; uses roles, titles, visible text.
# """

# import csv
# import os
# import re
# import time
# from dataclasses import dataclass
# from typing import List, Optional

# from selenium import webdriver
# from selenium.common.exceptions import TimeoutException, JavascriptException, NoSuchElementException
# from selenium.webdriver import ActionChains
# from selenium.webdriver.chrome.options import Options
# from selenium.webdriver.common.by import By
# from selenium.webdriver.common.keys import Keys
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC

# # ===================== PRESETS (edit if needed) =====================
# GROUP_NAME    = "VØID:v1 Community"
# CSV_PATH      = "contacts.csv"
# HEADLESS      = False
# USER_DATA_DIR = None  # e.g. os.path.expanduser("~/.config/whatsapp-profile")
# # ===================================================================

# HOME_WAIT = 60
# SEARCH_RESULT_WAIT = 25
# OPEN_CHAT_WAIT = 20
# INFO_PANEL_WAIT = 20
# TABLIST_WAIT = 15
# MEMBERS_LIST_WAIT = 25
# SCROLL_PAUSE = 0.25
# PARTICIPANT_SCROLL_LIMIT = 600
# VIEW_ALL_WAIT = 8


# def ts() -> str:
#     return time.strftime("%Y-%m-%d %H:%M:%S  ")


# def log(msg: str):
#     print(f"{ts()}· {msg}", flush=True)


# def warn(msg: str):
#     print(f"{ts()}WARNING: {msg}", flush=True)


# def err(msg: str):
#     print(f"{ts()}ERROR: {msg}", flush=True)


# def build_driver() -> webdriver.Chrome:
#     opts = Options()
#     if HEADLESS:
#         opts.add_argument("--headless=new")
#     opts.add_argument("--disable-gpu")
#     opts.add_argument("--no-sandbox")
#     opts.add_argument("--disable-dev-shm-usage")
#     opts.add_argument("--window-size=1280,1000")
#     if USER_DATA_DIR:
#         opts.add_argument(f"--user-data-dir={USER_DATA_DIR}")
#     driver = webdriver.Chrome(options=opts)
#     driver.set_page_load_timeout(120)
#     return driver


# def wait_for_home(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "side")))
#         WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "pane-side")))
#         return True
#     except TimeoutException:
#         return False


# def find_search_box(wait: WebDriverWait):
#     d = wait._driver
#     selectors = [
#         "//div[@role='textbox' and @contenteditable='true' and contains(@aria-label,'Search input')]",
#         "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true']",
#         "//div[@role='textbox' and @contenteditable='true' and contains(@aria-label,'Search')]",
#         "//div[@id='side']//div[@role='textbox' and @contenteditable='true']",
#     ]
#     for xp in selectors:
#         try:
#             el = WebDriverWait(d, 12).until(EC.presence_of_element_located((By.XPATH, xp)))
#             WebDriverWait(d, 6).until(EC.visibility_of(el))
#             return el
#         except TimeoutException:
#             continue
#     return None


# def clear_and_type(el, text: str):
#     try:
#         el.click(); time.sleep(0.05)
#         el.send_keys(Keys.CONTROL + "a"); time.sleep(0.05)
#         el.send_keys(Keys.BACK_SPACE); time.sleep(0.05)
#         el.send_keys(text)
#     except Exception as e:
#         warn(f"Typing failed (will try JS): {e}")
#         try:
#             el._parent.execute_script("arguments[0].innerText = arguments[1];", el, text)
#         except Exception as e2:
#             err(f"JS set text failed: {e2}")
#             raise


# def click_row_container_for_label(wait: WebDriverWait, group_name: str, search_el) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, SEARCH_RESULT_WAIT).until(
#             EC.presence_of_element_located((
#                 By.XPATH,
#                 "//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]"
#             ))
#         )
#     except TimeoutException:
#         err("Search results grid did not appear.")
#         return False

#     try:
#         label = WebDriverWait(d, 12).until(
#             EC.presence_of_element_located((
#                 By.XPATH,
#                 f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]//span[@title={repr(group_name)}]"
#             ))
#         )
#     except TimeoutException:
#         err(f"No search result label found for {group_name!r}.")
#         return False

#     row = None
#     for xp in [
#         "./ancestor::*[@tabindex and (@tabindex='0' or @tabindex='-1')][1]",
#         "./ancestor::*[@aria-selected][1]",
#         "./ancestor::*[@role='listitem'][1]",
#         "./ancestor::div[contains(@class,'_ak72') or contains(@class,'_ak7d')][1]",
#     ]:
#         try:
#             row = label.find_element(By.XPATH, xp)
#             break
#         except Exception:
#             row = None

#     if row is None:
#         try:
#             row = d.find_element(
#                 By.XPATH,
#                 f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]//*[self::*[@role='listitem'] or self::*[@tabindex] or self::*[@aria-selected]][.//span[@title={repr(group_name)}]][1]"
#             )
#         except NoSuchElementException:
#             err(f"Could not resolve a clickable row for {group_name!r}.")
#             return False

#     try:
#         d.execute_script("arguments[0].scrollIntoView({block:'center'});", row)
#     except JavascriptException:
#         pass
#     time.sleep(0.15)

#     clicked = False
#     try:
#         d.execute_script("arguments[0].click();", row); clicked = True
#     except Exception as e:
#         warn(f"JS click failed: {e}")
#         try:
#             ActionChains(d).move_to_element(row).pause(0.05).click(row).perform(); clicked = True
#         except Exception as e2:
#             warn(f"ActionChains click failed: {e2}")
#             try:
#                 row.click(); clicked = True
#             except Exception as e3:
#                 warn(f"Native click failed: {e3}")
#                 clicked = False

#     if clicked and wait_for_chat_open(wait, group_name):
#         return True

#     # Fallback via keyboard
#     try:
#         d.execute_script("arguments[0].focus();", row); time.sleep(0.05)
#         row.send_keys(Keys.ENTER)
#         if wait_for_chat_open(wait, group_name):
#             return True
#     except Exception as e:
#         warn(f"Focus+Enter on row failed: {e}")

#     try:
#         search_el.send_keys(Keys.DOWN); time.sleep(0.05)
#         search_el.send_keys(Keys.ENTER)
#         if wait_for_chat_open(wait, group_name):
#             return True
#     except Exception as e:
#         warn(f"Down+Enter from search failed: {e}")

#     return False


# def wait_for_chat_open(wait: WebDriverWait, group_name: str) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, OPEN_CHAT_WAIT).until(EC.presence_of_element_located((By.ID, "main")))
#     except TimeoutException:
#         return False

#     title_xpaths = [
#         f"//div[@id='main']//header//*[@title={repr(group_name)}]",
#         f"//div[@id='main']//header//*[normalize-space(text())={repr(group_name)}]",
#     ]
#     deadline = time.time() + OPEN_CHAT_WAIT
#     while time.time() < deadline:
#         for xp in title_xpaths:
#             try:
#                 el = d.find_element(By.XPATH, xp)
#                 if el.is_displayed():
#                     return True
#             except Exception:
#                 pass
#         time.sleep(0.2)
#     return False


# def open_info_panel_from_header(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         header = WebDriverWait(d, 10).until(
#             EC.presence_of_element_located((By.XPATH, "//div[@id='main']//header"))
#         )
#     except TimeoutException:
#         err("Chat header not found.")
#         return False

#     targets = [
#         ".//*[@title='Profile details' and @role='button']",
#         ".//img[contains(@class,'_ao3e') or @alt='']",
#         ".",
#     ]
#     clicked = False
#     for sub in targets:
#         try:
#             el = header if sub == "." else header.find_element(By.XPATH, sub)
#             try:
#                 d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
#             except Exception:
#                 pass
#             time.sleep(0.05)
#             try:
#                 d.execute_script("arguments[0].click();", el); clicked = True
#             except Exception:
#                 ActionChains(d).move_to_element(el).click(el).perform(); clicked = True
#             if clicked:
#                 break
#         except Exception:
#             continue

#     if not clicked:
#         err("Could not click header avatar.")
#         return False

#     try:
#         WebDriverWait(d, INFO_PANEL_WAIT).until(
#             EC.presence_of_element_located((
#                 By.XPATH,
#                 "//*[self::h1 or self::div or self::span][contains(normalize-space(.),'Group info') or contains(normalize-space(.),'Community info')]"
#             ))
#         )
#         return True
#     except TimeoutException:
#         err("Info drawer did not appear after clicking header avatar.")
#         return False


# # ===================== Community tab helpers =====================

# def switch_to_community_tab(wait: WebDriverWait) -> bool:
#     """If a tablist exists, activate the 'Community' tab."""
#     d = wait._driver
#     try:
#         tablist = WebDriverWait(d, TABLIST_WAIT).until(
#             EC.presence_of_element_located((By.XPATH, "//div[@role='tablist']"))
#         )
#     except TimeoutException:
#         return False

#     # Try by title first
#     candidates = [
#         ".//button[@role='tab' and (@title='Community' or .//div[normalize-space(text())='Community'])]",
#         "//button[@role='tab' and .//*[normalize-space(text())='Community']]",
#     ]
#     btn = None
#     for xp in candidates:
#         try:
#             btn = d.find_element(By.XPATH, xp)
#             break
#         except Exception:
#             continue
#     if not btn:
#         return False

#     try:
#         d.execute_script("arguments[0].click();", btn)
#     except Exception:
#         try:
#             ActionChains(d).move_to_element(btn).click(btn).perform()
#         except Exception:
#             warn("Community tab click failed")
#             return False

#     # Wait for the Community members header or members list to show
#     try:
#         WebDriverWait(d, MEMBERS_LIST_WAIT).until(EC.presence_of_element_located((
#             By.XPATH,
#             "//span[normalize-space(text())='Community members'] | //div[starts-with(@aria-label,'Members list:')]"
#         )))
#         log("Switched to Community tab.")
#         return True
#     except TimeoutException:
#         warn("Community tab did not reveal members header.")
#         return False


# def click_community_members_search(wait: WebDriverWait) -> None:
#     """Clicks the search icon in the 'Community members' header, if present."""
#     d = wait._driver
#     try:
#         header_btn = d.find_element(By.XPATH,
#             "//div[.//span[normalize-space(text())='Community members'] and @role='button']"
#         )
#         try:
#             d.execute_script("arguments[0].click();", header_btn)
#         except Exception:
#             ActionChains(d).move_to_element(header_btn).click(header_btn).perform()
#         time.sleep(0.2)
#         log("Clicked Community members search bubble.")
#     except Exception:
#         # Non-fatal: header might not be clickable on some UIs
#         pass


# def click_view_all_if_present(wait: WebDriverWait) -> None:
#     d = wait._driver
#     try:
#         view_all = WebDriverWait(d, VIEW_ALL_WAIT).until(EC.presence_of_element_located((
#             By.XPATH, "//div[@role='button' and .//div[contains(normalize-space(.),'View all')]]"
#         )))
#         try:
#             d.execute_script("arguments[0].click();", view_all)
#         except Exception:
#             ActionChains(d).move_to_element(view_all).click(view_all).perform()
#         time.sleep(0.3)
#         log("Clicked 'View all' to expand members list.")
#     except TimeoutException:
#         pass


# def find_members_scroll_host(wait: WebDriverWait):
#     d = wait._driver
#     # Prefer aria-labeled list if present
#     xps = [
#         "//div[starts-with(@aria-label,'Members list')]",
#         "//div[@id='pane-side']//div[@role='list']",
#     ]
#     el = None
#     for xp in xps:
#         try:
#             el = d.find_element(By.XPATH, xp)
#             break
#         except Exception:
#             continue
#     if not el:
#         return None

#     # Find a scrollable parent
#     try:
#         return d.execute_script(
#             "let e=arguments[0]; while(e){ if(e.scrollHeight>e.clientHeight+4) return e; e=e.parentElement;} return arguments[0];",
#             el,
#         )
#     except Exception:
#         return el


# name_phone_re = re.compile(r"(\+\d[\d\s\-()]{5,}|\b\d{6,}\b)")


# @dataclass
# class Participant:
#     display_name: str
#     phone_hint: str


# def parse_list_items(d) -> List[Participant]:
#     participants: List[Participant] = []
#     seen = set()

#     def parse_item(item) -> Optional[Participant]:
#         try:
#             spans = item.find_elements(By.XPATH, ".//span[@dir='auto' and normalize-space(string())!='']")
#             text_candidates = [s.text.strip() for s in spans if s.is_displayed()]
#             if not text_candidates:
#                 txt = item.text.strip()
#                 text_candidates = [txt] if txt else []
#             if not text_candidates:
#                 return None
#             disp = text_candidates[0]
#             phone = ""
#             for t in text_candidates:
#                 m = name_phone_re.search(t)
#                 if m:
#                     phone = m.group(0)
#                     break
#             key = (disp, phone)
#             if key in seen:
#                 return None
#             seen.add(key)
#             return Participant(display_name=disp, phone_hint=phone)
#         except Exception:
#             return None

#     try:
#         items = d.find_elements(By.XPATH, "//*[@role='listitem']")
#     except Exception:
#         items = []

#     for li in items:
#         p = parse_item(li)
#         if p:
#             participants.append(p)
#     return participants


# def scroll_and_collect(wait: WebDriverWait) -> List[Participant]:
#     d = wait._driver
#     host = find_members_scroll_host(wait)
#     if not host:
#         warn("Members scroll host not found; collecting visible only.")
#         return parse_list_items(d)

#     click_view_all_if_present(wait)

#     participants: List[Participant] = []
#     last_count = 0
#     stagnant_steps = 0

#     for step in range(PARTICIPANT_SCROLL_LIMIT):
#         # Collect on each step
#         new = parse_list_items(d)
#         # Merge uniques
#         seen = {(p.display_name, p.phone_hint) for p in participants}
#         for p in new:
#             if (p.display_name, p.phone_hint) not in seen:
#                 participants.append(p)
#                 seen.add((p.display_name, p.phone_hint))
#         # Scroll down
#         try:
#             d.execute_script("arguments[0].scrollTop = arguments[0].scrollTop + 650;", host)
#         except Exception:
#             try:
#                 ActionChains(d).move_to_element(host).click().send_keys(Keys.PAGE_DOWN).perform()
#             except Exception:
#                 break
#         time.sleep(SCROLL_PAUSE)
#         if len(participants) <= last_count:
#             stagnant_steps += 1
#         else:
#             stagnant_steps = 0
#         last_count = len(participants)
#         if stagnant_steps >= 8:
#             break
#     return participants


# # ===================== Legacy (group) fallback =====================

# def maybe_expand_members_section(wait: WebDriverWait):
#     d = wait._driver
#     candidates = [
#         "//*[self::div or self::span or self::button][contains(translate(., 'PMBERSATIC', 'pmbersatic'), 'members')]",
#         "//*[self::div or self::span or self::button][contains(translate(., 'PMBERSATIC', 'pmbersatic'), 'participants')]",
#     ]
#     for xp in candidates:
#         try:
#             el = d.find_element(By.XPATH, xp)
#             anc = el
#             for _ in range(3):
#                 role = anc.get_attribute("role") or ""
#                 if role in ("button", "tab") or anc.tag_name in ("button", "summary"):
#                     try:
#                         d.execute_script("arguments[0].click();", anc)
#                     except Exception:
#                         try:
#                             ActionChains(d).move_to_element(anc).click(anc).perform()
#                         except Exception:
#                             pass
#                     time.sleep(0.25)
#                     break
#                 try:
#                     anc = anc.find_element(By.XPATH, "./parent::*")
#                 except Exception:
#                     break
#         except Exception:
#             continue


# def scrape_participants(wait: WebDriverWait) -> List[Participant]:
#     d = wait._driver

#     # Try Community-tab flow first
#     used_community_flow = False
#     try:
#         if switch_to_community_tab(wait):
#             click_community_members_search(wait)
#             participants = scroll_and_collect(wait)
#             if participants:
#                 used_community_flow = True
#                 log(f"Community flow parsed {len(participants)} members.")
#                 return participants
#     except Exception as e:
#         warn(f"Community flow error (will fallback): {e}")

#     # Fallback: classic Participants/Members in Group info
#     maybe_expand_members_section(wait)

#     # Find any list container with listitems
#     try:
#         WebDriverWait(d, MEMBERS_LIST_WAIT).until(EC.presence_of_element_located((
#             By.XPATH, "//*[@role='listitem']"
#         )))
#     except TimeoutException:
#         warn("No listitems found in info drawer.")
#         return []

#     # Try to scroll the drawer to load more items
#     participants: List[Participant] = []
#     last_count = 0
#     stagnant = 0

#     # Collect from entire drawer scrollable(s)
#     try:
#         scroll_hosts = d.find_elements(By.XPATH, "//*[@id='app']//div[contains(@style,'overflow') or contains(@class,'scroll')]")
#     except Exception:
#         scroll_hosts = []

#     if not scroll_hosts:
#         return parse_list_items(d)

#     for scroll_host in scroll_hosts[:2]:
#         for step in range(PARTICIPANT_SCROLL_LIMIT):
#             # collect
#             new = parse_list_items(d)
#             seen = {(p.display_name, p.phone_hint) for p in participants}
#             for p in new:
#                 if (p.display_name, p.phone_hint) not in seen:
#                     participants.append(p)
#                     seen.add((p.display_name, p.phone_hint))
#             # scroll
#             try:
#                 d.execute_script("arguments[0].scrollBy(0, 600);", scroll_host)
#             except Exception:
#                 break
#             time.sleep(SCROLL_PAUSE)
#             if len(participants) <= last_count:
#                 stagnant += 1
#             else:
#                 stagnant = 0
#             last_count = len(participants)
#             if stagnant >= 8:
#                 break

#     if not used_community_flow:
#         log(f"Fallback flow parsed {len(participants)} members.")
#     return participants


# def save_csv(rows: List[Participant], path: str):
#     os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
#     with open(path, "w", newline="", encoding="utf-8") as f:
#         w = csv.writer(f)
#         w.writerow(["display_name", "phone_hint"])
#         for r in rows:
#             w.writerow([r.display_name, r.phone_hint])


# def process_group(wait: WebDriverWait, group_name: str) -> List[Participant]:
#     log(f"Processing chat: {group_name!r}")

#     search = find_search_box(wait)
#     if not search:
#         raise RuntimeError("Search box not found.")

#     log("Searching for chat…")
#     clear_and_type(search, group_name)
#     time.sleep(0.5)

#     ok = click_row_container_for_label(wait, group_name, search)
#     if not ok:
#         raise RuntimeError(f"Could not open chat for {group_name!r}")

#     log("Chat opened. Opening info drawer from header avatar…")
#     if not open_info_panel_from_header(wait):
#         raise RuntimeError("Failed to open info drawer.")

#     log("Scraping participants/members…")
#     members = scrape_participants(wait)
#     log(f"Found {len(members)} entries.")
#     return members


# def main():
#     print(f"{ts()}Opening WhatsApp Web… Scan the QR if prompted.")
#     driver = build_driver()
#     wait = WebDriverWait(driver, 30)

#     try:
#         driver.get("https://web.whatsapp.com/")
#         if not wait_for_home(wait):
#             raise RuntimeError("Home screen did not load (pane-side missing).")

#         print(f"{ts()}Logged in, chat list visible.")
#         participants = process_group(wait, GROUP_NAME)

#         if participants:
#             save_csv(participants, CSV_PATH)
#             print(f"{ts()}Saved CSV → {os.path.abspath(CSV_PATH)}")
#         else:
#             warn("No participants parsed.")

#         print(f"{ts()}Done.")
#     except Exception as e:
#         err(f"{e}")
#     finally:
#         time.sleep(2)
#         driver.quit()


# if __name__ == "__main__":
#     main()


#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
WhatsApp Web – Group/Community participants extractor (Members modal-aware)

Run:
  python3 whatsapp_extract_group_contacts.py

Changes:
- Detects the 'Members' modal bubble and scrolls its real scroll host.
- Uses JS wheel+scrollTop to trigger lazy loading.
- Saves CSV and XLSX (openpyxl optional).
"""

import csv, os, re, time
from dataclasses import dataclass
from typing import List, Optional

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, JavascriptException, NoSuchElementException
from selenium.webdriver import ActionChains
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ===================== PRESETS =====================
GROUP_NAME    = "Ignite room"
CSV_PATH      = "Ignite_rooms.csv"
XLSX_PATH     = "Ignite_rooms.xlsx"
HEADLESS      = False
USER_DATA_DIR = None  # e.g. os.path.expanduser("~/.config/whatsapp-profile")
# ===================================================

HOME_WAIT = 60
SEARCH_RESULT_WAIT = 25
OPEN_CHAT_WAIT = 20
INFO_PANEL_WAIT = 20
TABLIST_WAIT = 15
MEMBERS_LIST_WAIT = 25

SCROLL_PAUSE = 0.40           # general
MODAL_SCROLL_PAUSE = 0.55     # modal lazy-load
PARTICIPANT_SCROLL_LIMIT = 1200
STAGNANT_STEPS_LIMIT = 10

VIEW_ALL_WAIT = 8

def ts(): return time.strftime("%Y-%m-%d %H:%M:%S  ")
def log(msg): print(f"{ts()}· {msg}", flush=True)
def warn(msg): print(f"{ts()}WARNING: {msg}", flush=True)
def err(msg): print(f"{ts()}ERROR: {msg}", flush=True)

def build_driver() -> webdriver.Chrome:
    opts = Options()
    if HEADLESS: opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu"); opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage"); opts.add_argument("--window-size=1280,1000")
    if USER_DATA_DIR: opts.add_argument(f"--user-data-dir={USER_DATA_DIR}")
    d = webdriver.Chrome(options=opts); d.set_page_load_timeout(120); return d

def wait_for_home(wait: WebDriverWait) -> bool:
    d = wait._driver
    try:
        WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "side")))
        WebDriverWait(d, HOME_WAIT).until(EC.presence_of_element_located((By.ID, "pane-side")))
        return True
    except TimeoutException:
        return False

def find_search_box(wait: WebDriverWait):
    d = wait._driver
    selectors = [
        "//div[@role='textbox' and @contenteditable='true' and contains(@aria-label,'Search input')]",
        "//div[@role='textbox' and @contenteditable='true' and @data-lexical-editor='true']",
        "//div[@role='textbox' and @contenteditable='true' and contains(@aria-label,'Search')]",
        "//div[@id='side']//div[@role='textbox' and @contenteditable='true']",
    ]
    for xp in selectors:
        try:
            el = WebDriverWait(d, 12).until(EC.presence_of_element_located((By.XPATH, xp)))
            WebDriverWait(d, 6).until(EC.visibility_of(el)); return el
        except TimeoutException: continue
    return None

def clear_and_type(el, text: str):
    try:
        el.click(); time.sleep(0.05)
        el.send_keys(Keys.CONTROL + "a"); el.send_keys(Keys.BACK_SPACE); el.send_keys(text)
    except Exception as e:
        warn(f"Typing failed (will try JS): {e}")
        try: el._parent.execute_script("arguments[0].innerText = arguments[1];", el, text)
        except Exception as e2:
            err(f"JS set text failed: {e2}"); raise

def click_row_container_for_label(wait: WebDriverWait, group_name: str, search_el) -> bool:
    d = wait._driver
    try:
        WebDriverWait(d, SEARCH_RESULT_WAIT).until(EC.presence_of_element_located(
            (By.XPATH, "//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]")))
    except TimeoutException:
        err("Search results grid did not appear."); return False

    try:
        label = WebDriverWait(d, 12).until(EC.presence_of_element_located(
            (By.XPATH, f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]//span[@title={repr(group_name)}]")))
    except TimeoutException:
        err(f"No search result label found for {group_name!r}."); return False

    row = None
    for xp in [
        "./ancestor::*[@tabindex and (@tabindex='0' or @tabindex='-1')][1]",
        "./ancestor::*[@aria-selected][1]",
        "./ancestor::*[@role='listitem'][1]",
        "./ancestor::div[contains(@class,'_ak72') or contains(@class,'_ak7d')][1]",
    ]:
        try: row = label.find_element(By.XPATH, xp); break
        except Exception: row = None
    if row is None:
        try:
            row = d.find_element(By.XPATH,
                f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]//*[self::*[@role='listitem'] or self::*[@tabindex] or self::*[@aria-selected]][.//span[@title={repr(group_name)}]][1]")
        except NoSuchElementException:
            err(f"Could not resolve a clickable row for {group_name!r}."); return False

    try: d.execute_script("arguments[0].scrollIntoView({block:'center'});", row)
    except JavascriptException: pass
    time.sleep(0.15)

    for clicker in (
        lambda: d.execute_script("arguments[0].click();", row),
        lambda: ActionChains(d).move_to_element(row).pause(0.05).click(row).perform(),
        lambda: row.click(),
    ):
        try:
            clicker()
            if wait_for_chat_open(wait, group_name): return True
        except Exception: pass

    # Fallback via keyboard
    try:
        d.execute_script("arguments[0].focus();", row); time.sleep(0.05)
        row.send_keys(Keys.ENTER)
        if wait_for_chat_open(wait, group_name): return True
    except Exception: pass
    try:
        search_el.send_keys(Keys.DOWN); time.sleep(0.05); search_el.send_keys(Keys.ENTER)
        if wait_for_chat_open(wait, group_name): return True
    except Exception: pass
    return False

def wait_for_chat_open(wait: WebDriverWait, group_name: str) -> bool:
    d = wait._driver
    try: WebDriverWait(d, OPEN_CHAT_WAIT).until(EC.presence_of_element_located((By.ID, "main")))
    except TimeoutException: return False
    title_xpaths = [
        f"//div[@id='main']//header//*[@title={repr(group_name)}]",
        f"//div[@id='main']//header//*[normalize-space(text())={repr(group_name)}]",
    ]
    deadline = time.time() + OPEN_CHAT_WAIT
    while time.time() < deadline:
        for xp in title_xpaths:
            try:
                el = d.find_element(By.XPATH, xp)
                if el.is_displayed(): return True
            except Exception: pass
        time.sleep(0.2)
    return False

def open_info_panel_from_header(wait: WebDriverWait) -> bool:
    d = wait._driver
    try:
        header = WebDriverWait(d, 10).until(EC.presence_of_element_located((By.XPATH, "//div[@id='main']//header")))
    except TimeoutException:
        err("Chat header not found."); return False

    targets = [
        ".//*[@title='Profile details' and @role='button']",
        ".//img[contains(@class,'_ao3e') or @alt='']",
        ".",
    ]
    for sub in targets:
        try:
            el = header if sub=="." else header.find_element(By.XPATH, sub)
            try: d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
            except Exception: pass
            try: d.execute_script("arguments[0].click();", el); break
            except Exception:
                ActionChains(d).move_to_element(el).click(el).perform(); break
        except Exception: continue
    else:
        err("Could not click header avatar."); return False

    try:
        WebDriverWait(d, INFO_PANEL_WAIT).until(EC.presence_of_element_located((
            By.XPATH, "//*[self::h1 or self::div or self::span][contains(normalize-space(.),'Group info') or contains(normalize-space(.),'Community info')]"
        )))
        return True
    except TimeoutException:
        err("Info drawer did not appear after clicking header avatar."); return False

# ---------- Community helpers ----------
def switch_to_community_tab(wait: WebDriverWait) -> bool:
    d = wait._driver
    try:
        tablist = WebDriverWait(d, TABLIST_WAIT).until(EC.presence_of_element_located((By.XPATH, "//div[@role='tablist']")))
    except TimeoutException: return False
    for xp in [
        ".//button[@role='tab' and (@title='Community' or .//div[normalize-space(text())='Community'])]",
        "//button[@role='tab' and .//*[normalize-space(text())='Community']]",
    ]:
        try: btn = tablist.find_element(By.XPATH, xp); break
        except Exception: btn = None
    if not btn: return False
    for clicker in (
        lambda: d.execute_script("arguments[0].click();", btn),
        lambda: ActionChains(d).move_to_element(btn).click(btn).perform(),
    ):
        try: clicker(); break
        except Exception: pass
    try:
        WebDriverWait(d, MEMBERS_LIST_WAIT).until(EC.presence_of_element_located((
            By.XPATH, "//span[normalize-space(text())='Community members'] | //div[starts-with(@aria-label,'Members list:')]"
        )))
        log("Switched to Community tab."); return True
    except TimeoutException:
        warn("Community tab did not reveal members header."); return False

def click_community_members_search(wait: WebDriverWait):
    d = wait._driver
    try:
        header_btn = d.find_element(By.XPATH,
            "//div[.//span[normalize-space(text())='Community members'] and @role='button']")
        try: d.execute_script("arguments[0].click();", header_btn)
        except Exception: ActionChains(d).move_to_element(header_btn).click(header_btn).perform()
        time.sleep(0.2); log("Clicked Community members search bubble.")
    except Exception: pass

def click_view_all_if_present(wait: WebDriverWait):
    d = wait._driver
    try:
        view_all = WebDriverWait(d, VIEW_ALL_WAIT).until(EC.presence_of_element_located((
            By.XPATH, "//div[@role='button' and .//div[contains(normalize-space(.),'View all')]]"
        )))
        try: d.execute_script("arguments[0].click();", view_all)
        except Exception: ActionChains(d).move_to_element(view_all).click(view_all).perform()
        time.sleep(0.3); log("Clicked 'View all' to expand members list.")
    except TimeoutException: pass

# ---------- NEW: Members modal detection & scrolling ----------
def find_members_modal(wait: WebDriverWait):
    d = wait._driver
    try:
        modal = WebDriverWait(d, 8).until(EC.presence_of_element_located((
            By.XPATH, "//div[@data-animate-modal-popup='true' and contains(@aria-label,'Members')]"
        )))
        log("Members modal detected."); return modal
    except TimeoutException:
        return None

def find_scroll_host_within(root, driver):
    # Find the nearest descendant with overflowY scroll/auto and scrollable height
    js = """
    const root=arguments[0];
    function isScrollable(e){
      const s = getComputedStyle(e);
      return (s.overflowY==='auto' || s.overflowY==='scroll') && e.scrollHeight > e.clientHeight + 4;
    }
    // First pass: explicit scrollables inside root
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let cand=null;
    while (walker.nextNode()){
      const el = walker.currentNode;
      try { if (isScrollable(el)) { cand = el; break; } } catch(e){}
    }
    if (cand) return cand;
    // Fallback: choose the largest height container inside root
    let best = null, bestScore = 0;
    const all = root.querySelectorAll("*");
    all.forEach(e=>{
      try{
        const score = e.scrollHeight - e.clientHeight;
        if (score > bestScore && e.clientHeight>0) { best=e; bestScore=score; }
      }catch(_){}
    });
    return best || root;
    """
    try: host = driver.execute_script(js, root); return host
    except Exception: return root

@dataclass
class Participant:
    display_name: str
    phone_hint: str

name_phone_re = re.compile(r"(\+\d[\d\s\-()]{5,}|\b\d{6,}\b)")

def parse_list_items_scoped(root) -> List[Participant]:
    participants: List[Participant] = []
    seen = set()
    try:
        items = root.find_elements(By.XPATH, ".//*[@role='listitem']")
    except Exception:
        items = []
    for item in items:
        try:
            spans = item.find_elements(By.XPATH, ".//span[@dir='auto' and normalize-space(string())!='']")
            text_candidates = [s.text.strip() for s in spans if s.is_displayed()]
            if not text_candidates:
                txt = item.text.strip(); text_candidates = [txt] if txt else []
            if not text_candidates: continue
            disp = text_candidates[0]
            phone = ""
            for t in text_candidates:
                m = name_phone_re.search(t)
                if m: phone = m.group(0); break
            key = (disp, phone)
            if key in seen: continue
            seen.add(key); participants.append(Participant(disp, phone))
        except Exception: continue
    return participants

def scroll_host(driver, host, dy: int):
    # Use wheel event + direct scrollTop to trigger lazy load
    try:
        return driver.execute_script("""
            const el=arguments[0], dy=arguments[1];
            el.dispatchEvent(new WheelEvent('wheel',{deltaY:dy,bubbles:true,cancelable:true}));
            const prev = el.scrollTop;
            el.scrollTop = prev + dy;
            return el.scrollTop;
        """, host, dy)
    except Exception:
        try:
            driver.execute_script("arguments[0].scrollTop = arguments[0].scrollTop + arguments[1];", host, dy)
        except Exception: pass
        return None

def scroll_and_collect_from_modal(wait: WebDriverWait, modal) -> List[Participant]:
    d = wait._driver
    host = find_scroll_host_within(modal, d)
    if not host: warn("Modal scroll host not found; collecting visible only."); return parse_list_items_scoped(modal)

    participants: List[Participant] = []
    last_count, stagnant = 0, 0
    log("Scrolling Members modal…")
    for step in range(PARTICIPANT_SCROLL_LIMIT):
        new = parse_list_items_scoped(modal)
        seen = {(p.display_name, p.phone_hint) for p in participants}
        added = 0
        for p in new:
            if (p.display_name, p.phone_hint) not in seen:
                participants.append(p); seen.add((p.display_name, p.phone_hint)); added += 1
        # Scroll down chunk
        scroll_host(d, host, 900)
        time.sleep(MODAL_SCROLL_PAUSE)
        if len(participants) <= last_count: stagnant += 1
        else: stagnant = 0
        last_count = len(participants)
        if stagnant >= STAGNANT_STEPS_LIMIT: break
    return participants

# ---------- Legacy drawer fallback ----------
def maybe_expand_members_section(wait: WebDriverWait):
    d = wait._driver
    candidates = [
        "//*[self::div or self::span or self::button][contains(translate(., 'PMBERSATIC', 'pmbersatic'), 'members')]",
        "//*[self::div or self::span or self::button][contains(translate(., 'PMBERSATIC', 'pmbersatic'), 'participants')]",
    ]
    for xp in candidates:
        try:
            el = d.find_element(By.XPATH, xp); anc = el
            for _ in range(3):
                role = anc.get_attribute("role") or ""
                if role in ("button", "tab") or anc.tag_name in ("button", "summary"):
                    try: d.execute_script("arguments[0].click();", anc)
                    except Exception:
                        try: ActionChains(d).move_to_element(anc).click(anc).perform()
                        except Exception: pass
                    time.sleep(0.25); break
                anc = anc.find_element(By.XPATH, "./parent::*")
        except Exception: continue

def scroll_and_collect_drawer(wait: WebDriverWait) -> List[Participant]:
    d = wait._driver
    # try to find any scrollable in drawer
    try: scroll_hosts = d.find_elements(By.XPATH, "//*[@id='app']//div[contains(@style,'overflow') or contains(@class,'scroll')]")
    except Exception: scroll_hosts = []
    if not scroll_hosts: return parse_list_items_scoped(d.find_element(By.XPATH, "//*[@id='app']"))
    participants: List[Participant] = []
    last_count = stagnant = 0
    for host in scroll_hosts[:2]:
        for _ in range(PARTICIPANT_SCROLL_LIMIT):
            new = parse_list_items_scoped(host)
            seen = {(p.display_name, p.phone_hint) for p in participants}
            for p in new:
                if (p.display_name, p.phone_hint) not in seen:
                    participants.append(p); seen.add((p.display_name, p.phone_hint))
            try: d.execute_script("arguments[0].scrollBy(0, 700);", host)
            except Exception: break
            time.sleep(SCROLL_PAUSE)
            if len(participants) <= last_count: stagnant += 1
            else: stagnant = 0
            last_count = len(participants)
            if stagnant >= STAGNANT_STEPS_LIMIT: break
    return participants

# ---------- Orchestrator ----------
def scrape_participants(wait: WebDriverWait) -> List[Participant]:
    d = wait._driver
    # Preferred: Community tab → View all → Members modal
    try:
        if switch_to_community_tab(wait):
            click_community_members_search(wait)
            click_view_all_if_present(wait)
            modal = find_members_modal(wait)
            if modal:
                members = scroll_and_collect_from_modal(wait, modal)
                if members:
                    log(f"Modal flow parsed {len(members)} members."); return members
            # fallback to in-panel list if modal missing
            members = scroll_and_collect_drawer(wait)
            if members:
                log(f"Community drawer flow parsed {len(members)} members."); return members
    except Exception as e:
        warn(f"Community flow error (fallback): {e}")

    # Legacy group info fallback
    maybe_expand_members_section(wait)
    try:
        WebDriverWait(d, MEMBERS_LIST_WAIT).until(EC.presence_of_element_located((By.XPATH, "//*[@role='listitem']")))
    except TimeoutException:
        warn("No listitems found in info drawer."); return []
    members = scroll_and_collect_drawer(wait)
    log(f"Fallback drawer parsed {len(members)} members.")
    return members

# ---------- Save helpers ----------
def save_csv(rows: List[Participant], path: str):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["display_name", "phone_hint"])
        for r in rows: w.writerow([r.display_name, r.phone_hint])

def save_xlsx(rows: List[Participant], path: str):
    try:
        from openpyxl import Workbook
    except ImportError:
        warn("openpyxl not installed; saving CSV instead of XLSX.")
        save_csv(rows, os.path.splitext(path)[0] + ".csv"); return
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    wb = Workbook(); ws = wb.active; ws.title = "contacts"
    ws.append(["display_name", "phone_hint"])
    for r in rows: ws.append([r.display_name, r.phone_hint])
    wb.save(path)

def process_group(wait: WebDriverWait, group_name: str) -> List[Participant]:
    log(f"Processing chat: {group_name!r}")
    search = find_search_box(wait)
    if not search: raise RuntimeError("Search box not found.")
    log("Searching for chat…"); clear_and_type(search, group_name); time.sleep(0.5)
    if not click_row_container_for_label(wait, group_name, search):
        raise RuntimeError(f"Could not open chat for {group_name!r}")
    log("Chat opened. Opening info drawer from header avatar…")
    if not open_info_panel_from_header(wait): raise RuntimeError("Failed to open info drawer.")
    log("Scraping participants/members…")
    members = scrape_participants(wait)
    log(f"Found {len(members)} entries."); return members

def main():
    print(f"{ts()}Opening WhatsApp Web… Scan the QR if prompted.")
    driver = build_driver(); wait = WebDriverWait(driver, 30)
    try:
        driver.get("https://web.whatsapp.com/")
        if not wait_for_home(wait): raise RuntimeError("Home screen did not load (pane-side missing).")
        print(f"{ts()}Logged in, chat list visible.")
        participants = process_group(wait, GROUP_NAME)
        if participants:
            save_csv(participants, CSV_PATH); save_xlsx(participants, XLSX_PATH)
            print(f"{ts()}Saved CSV → {os.path.abspath(CSV_PATH)}")
            print(f"{ts()}Saved XLSX → {os.path.abspath(XLSX_PATH)}")
        else:
            warn("No participants parsed.")
        print(f"{ts()}Done.")
    except Exception as e:
        err(f"{e}")
    finally:
        time.sleep(2); driver.quit()

if __name__ == "__main__":
    main()

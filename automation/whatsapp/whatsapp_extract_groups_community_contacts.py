

# """
# WhatsApp Web – Group/Community participants extractor (Groups + Communities)

# Run:
#   python3 whatsapp_extract_group_contacts.py

# Update:
# - Uses a short SEARCH_QUERY to populate results, then clicks ONLY the row whose
#   title exactly equals FULL_GROUP_NAME before proceeding.
# - Keeps Group Info (no tab bar) and Community (tab bar) flows.
# - Saves CSV and XLSX (openpyxl optional).
# """

# import csv, os, re, time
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

# # ===================== PRESETS =====================
# FULL_GROUP_NAME = "Innovation Hub UP Startups Community"  # exact title to open
# SEARCH_QUERY    = "Innovation Hub"                         # short search text
# CSV_PATH        = "contacts.csv"
# XLSX_PATH       = "contacts.xlsx"
# HEADLESS        = False
# USER_DATA_DIR   = None  # e.g. os.path.expanduser("~/.config/whatsapp-profile")
# # ===================================================

# HOME_WAIT = 60
# SEARCH_RESULT_WAIT = 25
# OPEN_CHAT_WAIT = 20
# INFO_PANEL_WAIT = 20
# TABLIST_WAIT = 12
# MEMBERS_LIST_WAIT = 25

# SCROLL_PAUSE = 0.40
# MODAL_SCROLL_PAUSE = 0.55
# PARTICIPANT_SCROLL_LIMIT = 1200
# STAGNANT_STEPS_LIMIT = 10
# VIEW_ALL_WAIT = 8

# def ts(): return time.strftime("%Y-%m-%d %H:%M:%S  ")
# def log(msg): print(f"{ts()}· {msg}", flush=True)
# def warn(msg): print(f"{ts()}WARNING: {msg}", flush=True)
# def err(msg): print(f"{ts()}ERROR: {msg}", flush=True)

# # --------- Driver ----------
# def build_driver() -> webdriver.Chrome:
#     opts = Options()
#     if HEADLESS: opts.add_argument("--headless=new")
#     opts.add_argument("--disable-gpu"); opts.add_argument("--no-sandbox")
#     opts.add_argument("--disable-dev-shm-usage"); opts.add_argument("--window-size=1280,1000")
#     if USER_DATA_DIR: opts.add_argument(f"--user-data-dir={USER_DATA_DIR}")
#     d = webdriver.Chrome(options=opts); d.set_page_load_timeout(120); return d

# # --------- Home / Search ----------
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
#             WebDriverWait(d, 6).until(EC.visibility_of(el)); return el
#         except TimeoutException:
#             continue
#     return None

# def clear_and_type(el, text: str):
#     try:
#         el.click(); time.sleep(0.05)
#         el.send_keys(Keys.CONTROL + "a"); el.send_keys(Keys.BACK_SPACE); el.send_keys(text)
#     except Exception as e:
#         warn(f"Typing failed (will try JS): {e}")
#         try: el._parent.execute_script("arguments[0].innerText = arguments[1];", el, text)
#         except Exception as e2:
#             err(f"JS set text failed: {e2}"); raise

# def click_row_container_for_label(wait: WebDriverWait, exact_name: str, search_el) -> bool:
#     """After typing the short SEARCH_QUERY, click the row whose title equals exact_name."""
#     d = wait._driver
#     try:
#         WebDriverWait(d, SEARCH_RESULT_WAIT).until(EC.presence_of_element_located(
#             (By.XPATH, "//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]")))
#     except TimeoutException:
#         err("Search results grid did not appear."); return False

#     # Find exact title match in results
#     label = None
#     try:
#         label = WebDriverWait(d, 12).until(EC.presence_of_element_located(
#             (By.XPATH, f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]//span[@title={repr(exact_name)}]")))
#     except TimeoutException:
#         err(f"No exact search result label found for {exact_name!r}."); return False

#     # Resolve the clickable row container
#     row = None
#     for xp in [
#         "./ancestor::*[@tabindex and (@tabindex='0' or @tabindex='-1')][1]",
#         "./ancestor::*[@aria-selected][1]",
#         "./ancestor::*[@role='listitem'][1]",
#         "./ancestor::div[contains(@class,'_ak72') or contains(@class,'_ak7d')][1]",
#     ]:
#         try: row = label.find_element(By.XPATH, xp); break
#         except Exception: row = None
#     if row is None:
#         try:
#             row = d.find_element(By.XPATH,
#                 f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]//*[self::*[@role='listitem'] or self::*[@tabindex] or self::*[@aria-selected]][.//span[@title={repr(exact_name)}]][1]")
#         except NoSuchElementException:
#             err(f"Could not resolve a clickable row for {exact_name!r}."); return False

#     try: d.execute_script("arguments[0].scrollIntoView({block:'center'});", row)
#     except JavascriptException: pass
#     time.sleep(0.15)

#     for clicker in (
#         lambda: d.execute_script("arguments[0].click();", row),
#         lambda: ActionChains(d).move_to_element(row).pause(0.05).click(row).perform(),
#         lambda: row.click(),
#     ):
#         try:
#             clicker()
#             if wait_for_chat_open(wait, exact_name): return True
#         except Exception: pass

#     # Fallback via keyboard
#     try:
#         d.execute_script("arguments[0].focus();", row); time.sleep(0.05)
#         row.send_keys(Keys.ENTER)
#         if wait_for_chat_open(wait, exact_name): return True
#     except Exception: pass
#     try:
#         search_el.send_keys(Keys.DOWN); time.sleep(0.05); search_el.send_keys(Keys.ENTER)
#         if wait_for_chat_open(wait, exact_name): return True
#     except Exception: pass
#     return False

# def wait_for_chat_open(wait: WebDriverWait, exact_name: str) -> bool:
#     d = wait._driver
#     try: WebDriverWait(d, OPEN_CHAT_WAIT).until(EC.presence_of_element_located((By.ID, "main")))
#     except TimeoutException: return False
#     title_xpaths = [
#         f"//div[@id='main']//header//*[@title={repr(exact_name)}]",
#         f"//div[@id='main']//header//*[normalize-space(text())={repr(exact_name)}]",
#     ]
#     deadline = time.time() + OPEN_CHAT_WAIT
#     while time.time() < deadline:
#         for xp in title_xpaths:
#             try:
#                 el = d.find_element(By.XPATH, xp)
#                 if el.is_displayed(): return True
#             except Exception: pass
#         time.sleep(0.2)
#     return False

# # --------- Open Info Drawer ----------
# def open_info_panel_from_header(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         header = WebDriverWait(d, 10).until(EC.presence_of_element_located((By.XPATH, "//div[@id='main']//header")))
#     except TimeoutException:
#         err("Chat header not found."); return False

#     targets = [
#         ".//*[@title='Profile details' and @role='button']",
#         ".//img[contains(@class,'_ao3e') or @alt='']",
#         ".",
#     ]
#     for sub in targets:
#         try:
#             el = header if sub=="." else header.find_element(By.XPATH, sub)
#             try: d.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
#             except Exception: pass
#             try: d.execute_script("arguments[0].click();", el); break
#             except Exception:
#                 ActionChains(d).move_to_element(el).click(el).perform(); break
#         except Exception: continue
#     else:
#         err("Could not click header avatar."); return False

#     try:
#         WebDriverWait(d, INFO_PANEL_WAIT).until(EC.presence_of_element_located((
#             By.XPATH, "//*[self::h1 or self::div or self::span][contains(normalize-space(.),'Group info') or contains(normalize-space(.),'Community info')]"
#         )))
#         return True
#     except TimeoutException:
#         err("Info drawer did not appear after clicking header avatar."); return False

# # ================== Shared Parsing/Scroll Helpers ==================
# @dataclass
# class Participant:
#     display_name: str
#     phone_hint: str

# name_phone_re = re.compile(r"(\+\d[\d\s\-()]{5,}|\b\d{6,}\b)")

# def parse_list_items_scoped(root) -> List[Participant]:
#     participants: List[Participant] = []
#     seen = set()
#     try:
#         items = root.find_elements(By.XPATH, ".//*[@role='listitem']")
#     except Exception:
#         items = []
#     for item in items:
#         try:
#             spans = item.find_elements(By.XPATH, ".//span[@dir='auto' and normalize-space(string())!='']")
#             text_candidates = [s.text.strip() for s in spans if s.is_displayed()]
#             if not text_candidates:
#                 txt = item.text.strip(); text_candidates = [txt] if txt else []
#             if not text_candidates: continue
#             disp = text_candidates[0]
#             phone = ""
#             for t in text_candidates:
#                 m = name_phone_re.search(t.replace("\u202f"," ").replace("\xa0"," "))
#                 if m: phone = m.group(0); break
#             key = (disp, phone)
#             if key in seen: continue
#             seen.add(key); participants.append(Participant(disp, phone))
#         except Exception:
#             continue
#     return participants

# def find_scroll_host_within(root, driver):
#     js = """
#     const root=arguments[0];
#     function isScrollable(e){
#       const s = getComputedStyle(e);
#       return (s.overflowY==='auto' || s.overflowY==='scroll') && e.scrollHeight > e.clientHeight + 4;
#     }
#     const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
#     let cand=null;
#     while (walker.nextNode()){
#       const el = walker.currentNode;
#       try { if (isScrollable(el)) { cand = el; break; } } catch(e){}
#     }
#     if (cand) return cand;
#     let best = null, bestScore = 0;
#     const all = root.querySelectorAll("*");
#     all.forEach(e=>{
#       try{
#         const score = e.scrollHeight - e.clientHeight;
#         if (score > bestScore && e.clientHeight>0) { best=e; bestScore=score; }
#       }catch(_){}
#     });
#     return best || root;
#     """
#     try: return driver.execute_script(js, root)
#     except Exception: return root

# def scroll_host(driver, host, dy: int):
#     try:
#         return driver.execute_script("""
#             const el=arguments[0], dy=arguments[1];
#             el.dispatchEvent(new WheelEvent('wheel',{deltaY:dy,bubbles:true,cancelable:true}));
#             const prev = el.scrollTop;
#             el.scrollTop = prev + dy;
#             return el.scrollTop;
#         """, host, dy)
#     except Exception:
#         try:
#             driver.execute_script("arguments[0].scrollTop = arguments[0].scrollTop + arguments[1];", host, dy)
#         except Exception: pass
#         return None

# def scroll_and_collect_from_container(wait: WebDriverWait, container) -> List[Participant]:
#     d = wait._driver
#     host = find_scroll_host_within(container, d)
#     participants: List[Participant] = []
#     last_count = stagnant = 0
#     for _ in range(PARTICIPANT_SCROLL_LIMIT):
#         new = parse_list_items_scoped(container)
#         seen = {(p.display_name, p.phone_hint) for p in participants}
#         for p in new:
#             if (p.display_name, p.phone_hint) not in seen:
#                 participants.append(p); seen.add((p.display_name, p.phone_hint))
#         scroll_host(d, host, 900)
#         time.sleep(MODAL_SCROLL_PAUSE)
#         if len(participants) <= last_count: stagnant += 1
#         else: stagnant = 0
#         last_count = len(participants)
#         if stagnant >= STAGNANT_STEPS_LIMIT: break
#     return participants

# # ================== GROUP INFO FLOW (no tab bar) ==================
# def click_group_members_search(wait: WebDriverWait):
#     d = wait._driver
#     candidates = [
#         "(.//*[self::div or self::span][contains(translate(normalize-space(.),'PARTICIPMEMBERS','particpmembers'),'participants') or contains(translate(normalize-space(.),'PARTICPMEMBERS','particpmembers'),'members')])[1]/ancestor::*[self::div or self::section][1]//button[@role='button' and (contains(@aria-label,'Search') or .//*[@data-icon='search'])]",
#         "//*[@role='dialog' or @data-animate-modal-popup='true' or @aria-modal='true' or @id='app']//button[@role='button' and (contains(@aria-label,'Search') or .//*[@data-icon='search'])]",
#     ]
#     for xp in candidates:
#         try:
#             btn = d.find_element(By.XPATH, xp)
#             try: d.execute_script("arguments[0].click();", btn)
#             except Exception: ActionChains(d).move_to_element(btn).click(btn).perform()
#             time.sleep(0.25); log("Clicked Participants search icon (Group Info)."); return True
#         except Exception:
#             continue
#     header_candidates = [
#         "//*[self::div or self::span or self::button][(@role='button') and (contains(translate(normalize-space(.),'PARTICIPMEMBERS','particpmembers'),'participants') or contains(translate(normalize-space(.),'PARTICPMEMBERS','particpmembers'),'members'))]",
#         "//*[self::div or self::span][contains(translate(normalize-space(.),'PARTICIPMEMBERS','particpmembers'),'participants') or contains(translate(normalize-space(.),'PARTICPMEMBERS','particpmembers'),'members')]",
#     ]
#     for xp in header_candidates:
#         try:
#             hdr = d.find_element(By.XPATH, xp)
#             try: d.execute_script("arguments[0].click();", hdr)
#             except Exception: ActionChains(d).move_to_element(hdr).click(hdr).perform()
#             time.sleep(0.25); log("Clicked Participants header bubble (Group Info)."); return True
#         except Exception:
#             continue
#     return False

# def find_members_modal(wait: WebDriverWait):
#     d = wait._driver
#     try:
#         modal = WebDriverWait(d, 8).until(EC.presence_of_element_located((
#             By.XPATH, "//div[@data-animate-modal-popup='true' and (contains(@aria-label,'Members') or contains(@aria-label,'Participants'))]"
#         )))
#         log("Members/Participants modal detected."); return modal
#     except TimeoutException:
#         return None

# def group_info_flow(wait: WebDriverWait) -> List[Participant]:
#     if not click_group_members_search(wait):
#         warn("Group Info: participants search not found/clickable.")
#     else:
#         time.sleep(0.3)
#     try:
#         d = wait._driver
#         view_all = WebDriverWait(d, VIEW_ALL_WAIT).until(EC.presence_of_element_located((
#             By.XPATH, "//div[@role='button' and .//div[contains(normalize-space(.),'View all')]]"
#         )))
#         try: d.execute_script("arguments[0].click();", view_all)
#         except Exception: ActionChains(d).move_to_element(view_all).click(view_all).perform()
#         time.sleep(0.3); log("Clicked 'View all' (Group Info).")
#     except TimeoutException:
#         pass
#     modal = find_members_modal(wait)
#     if modal:
#         log("Scrolling Members modal (Group Info)…")
#         return scroll_and_collect_from_container(wait, modal)
#     d = wait._driver
#     try:
#         container = d.find_element(By.XPATH,
#             "(//*[self::div or self::section][.//*[self::div or self::span][contains(translate(normalize-space(.),'PARTICIPMEMBERS','particpmembers'),'participants') or contains(translate(normalize-space(.),'PARTICPMEMBERS','particpmembers'),'members')]])[1]"
#         )
#         log("Scrolling participants section in drawer (Group Info)…")
#         return scroll_and_collect_from_container(wait, container)
#     except Exception:
#         try:
#             drawer = d.find_element(By.XPATH, "//*[@id='app']")
#             warn("Participants section not isolated; scrolling entire drawer (Group Info)…")
#             return scroll_and_collect_from_container(wait, drawer)
#         except Exception:
#             warn("Group Info drawer not found for scrolling.")
#             return []

# # ================== COMMUNITY FLOW (with tab bar) ==================
# def has_tablist(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         WebDriverWait(d, TABLIST_WAIT).until(EC.presence_of_element_located((By.XPATH, "//div[@role='tablist']")))
#         return True
#     except TimeoutException:
#         return False

# def switch_to_community_tab(wait: WebDriverWait) -> bool:
#     d = wait._driver
#     try:
#         tablist = WebDriverWait(d, TABLIST_WAIT).until(EC.presence_of_element_located((By.XPATH, "//div[@role='tablist']")))
#     except TimeoutException: return False
#     for xp in [
#         ".//button[@role='tab' and (@title='Community' or .//div[normalize-space(text())='Community'])]",
#         "//button[@role='tab' and .//*[normalize-space(text())='Community']]",
#     ]:
#         try: btn = tablist.find_element(By.XPATH, xp); break
#         except Exception: btn = None
#     if not btn: return False
#     for clicker in (
#         lambda: d.execute_script("arguments[0].click();", btn),
#         lambda: ActionChains(d).move_to_element(btn).click(btn).perform(),
#     ):
#         try: clicker(); break
#         except Exception: pass
#     try:
#         WebDriverWait(d, MEMBERS_LIST_WAIT).until(EC.presence_of_element_located((
#             By.XPATH, "//span[normalize-space(text())='Community members'] | //div[starts-with(@aria-label,'Members list:')]"
#         )))
#         log("Switched to Community tab."); return True
#     except TimeoutException:
#         warn("Community tab did not reveal members header."); return False

# def click_community_members_search(wait: WebDriverWait):
#     d = wait._driver
#     try:
#         header_btn = d.find_element(By.XPATH,
#             "//div[.//span[normalize-space(text())='Community members'] and @role='button']")
#         try: d.execute_script("arguments[0].click();", header_btn)
#         except Exception: ActionChains(d).move_to_element(header_btn).click(header_btn).perform()
#         time.sleep(0.2); log("Clicked Community members search bubble.")
#         return True
#     except Exception:
#         return False

# def click_view_all_if_present(wait: WebDriverWait):
#     d = wait._driver
#     try:
#         view_all = WebDriverWait(d, VIEW_ALL_WAIT).until(EC.presence_of_element_located((
#             By.XPATH, "//div[@role='button' and .//div[contains(normalize-space(.),'View all')]]"
#         )))
#         try: d.execute_script("arguments[0].click();", view_all)
#         except Exception: ActionChains(d).move_to_element(view_all).click(view_all).perform()
#         time.sleep(0.3); log("Clicked 'View all' to expand members list.")
#     except TimeoutException:
#         pass

# def community_flow(wait: WebDriverWait) -> List[Participant]:
#     if not has_tablist(wait):
#         return []
#     if not switch_to_community_tab(wait):
#         return []
#     click_community_members_search(wait)
#     click_view_all_if_present(wait)
#     modal = find_members_modal(wait)
#     if modal:
#         log("Scrolling Members modal (Community)…")
#         return scroll_and_collect_from_container(wait, modal)
#     d = wait._driver
#     try:
#         drawer = d.find_element(By.XPATH, "//*[@id='app']")
#         log("Community drawer fallback scrolling…")
#         return scroll_and_collect_from_container(wait, drawer)
#     except Exception:
#         return []

# # ================== Legacy drawer fallback ==================
# def maybe_expand_members_section(wait: WebDriverWait):
#     d = wait._driver
#     candidates = [
#         "//*[self::div or self::span or self::button][contains(translate(., 'PMBERSATIC', 'pmbersatic'), 'members')]",
#         "//*[self::div or self::span or self::button][contains(translate(., 'PMBERSATIC', 'pmbersatic'), 'participants')]",
#     ]
#     for xp in candidates:
#         try:
#             el = d.find_element(By.XPATH, xp); anc = el
#             for _ in range(3):
#                 role = anc.get_attribute("role") or ""
#                 if role in ("button", "tab") or anc.tag_name in ("button", "summary"):
#                     try: d.execute_script("arguments[0].click();", anc)
#                     except Exception:
#                         try: ActionChains(d).move_to_element(anc).click(anc).perform()
#                         except Exception: pass
#                     time.sleep(0.25); break
#                 anc = anc.find_element(By.XPATH, "./parent::*")
#         except Exception:
#             continue

# def legacy_drawer_flow(wait: WebDriverWait) -> List[Participant]:
#     d = wait._driver
#     maybe_expand_members_section(wait)
#     try:
#         WebDriverWait(d, MEMBERS_LIST_WAIT).until(EC.presence_of_element_located((By.XPATH, "//*[@role='listitem']")))
#     except TimeoutException:
#         warn("No listitems found in info drawer (legacy)."); return []
#     try:
#         drawer = d.find_element(By.XPATH, "//*[@id='app']")
#         log("Legacy drawer scrolling…")
#         return scroll_and_collect_from_container(wait, drawer)
#     except Exception:
#         return []

# # ================== Orchestrator ==================
# def scrape_participants(wait: WebDriverWait) -> List[Participant]:
#     members = group_info_flow(wait)
#     if members:
#         log(f"Group Info flow parsed {len(members)} members."); return members
#     members = community_flow(wait)
#     if members:
#         log(f"Community flow parsed {len(members)} members."); return members
#     members = legacy_drawer_flow(wait)
#     if members:
#         log(f"Legacy drawer parsed {len(members)} members."); return members
#     return []

# # ================== Save helpers ==================
# def save_csv(rows: List[Participant], path: str):
#     os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
#     with open(path, "w", newline="", encoding="utf-8") as f:
#         w = csv.writer(f); w.writerow(["display_name", "phone_hint"])
#         for r in rows: w.writerow([r.display_name, r.phone_hint])

# def save_xlsx(rows: List[Participant], path: str):
#     try:
#         from openpyxl import Workbook
#     except ImportError:
#         warn("openpyxl not installed; saving CSV instead of XLSX.")
#         save_csv(rows, os.path.splitext(path)[0] + ".csv"); return
#     os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
#     wb = Workbook(); ws = wb.active; ws.title = "contacts"
#     ws.append(["display_name", "phone_hint"])
#     for r in rows: ws.append([r.display_name, r.phone_hint])
#     wb.save(path)

# # ================== Main ==================
# def process_group(wait: WebDriverWait, full_group_name: str, search_query: str) -> List[Participant]:
#     log(f"Processing chat (exact): {full_group_name!r} via search {search_query!r}")
#     search = find_search_box(wait)
#     if not search: raise RuntimeError("Search box not found.")
#     log("Searching (short query)…"); clear_and_type(search, search_query); time.sleep(0.6)

#     if not click_row_container_for_label(wait, full_group_name, search):
#         warn("Exact match not found after short query; retrying with full name…")
#         clear_and_type(search, full_group_name); time.sleep(0.6)
#         if not click_row_container_for_label(wait, full_group_name, search):
#             raise RuntimeError(f"Could not open chat for {full_group_name!r}")

#     log("Chat opened. Opening info drawer from header avatar…")
#     if not open_info_panel_from_header(wait): raise RuntimeError("Failed to open info drawer.")
#     log("Scraping participants/members…")
#     members = scrape_participants(wait)
#     log(f"Found {len(members)} entries."); return members

# def main():
#     print(f"{ts()}Opening WhatsApp Web… Scan the QR if prompted.")
#     driver = build_driver(); wait = WebDriverWait(driver, 30)
#     try:
#         driver.get("https://web.whatsapp.com/")
#         if not wait_for_home(wait): raise RuntimeError("Home screen did not load (pane-side missing).")
#         print(f"{ts()}Logged in, chat list visible.")
#         participants = process_group(wait, FULL_GROUP_NAME, SEARCH_QUERY)
#         if participants:
#             save_csv(participants, CSV_PATH); save_xlsx(participants, XLSX_PATH)
#             print(f"{ts()}Saved CSV → {os.path.abspath(CSV_PATH)}")
#             print(f"{ts()}Saved XLSX → {os.path.abspath(XLSX_PATH)}")
#         else:
#             warn("No participants parsed.")
#         print(f"{ts()}Done.")
#     except Exception as e:
#         err(f"{e}")
#     finally:
#         time.sleep(2); driver.quit()

# if __name__ == "__main__":
#     main()



#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
WhatsApp Web – Group/Community participants extractor (Groups + Communities)

Run:
  python3 whatsapp_extract_group_contacts.py

Updates (multi-run):
- Accepts a list of groups: each with {full_name, search_query}.
- Processes them in order, one-by-one.
- Saves per-group files named after the group (both .xlsx and .csv).
- Refreshes WhatsApp Web between groups to reset the UI.
- Core scraping logic left untouched.

Example GROUPS:
GROUPS = [
  {"full_name": "Innovation Hub UP Startups Community", "search_query": "Innovation Hub"},
  {"full_name": "VØID:v1 Community", "search_query": "VØID"},
]
"""

import csv, os, re, time
from dataclasses import dataclass
from typing import List, Optional, Union, Dict

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, JavascriptException, NoSuchElementException
from selenium.webdriver import ActionChains
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ===================== PRESETS =====================
# Fallback single-run values (used only if GROUPS is empty)
FULL_GROUP_NAME = "ED-Tech Individual Founders"  # exact title to open
SEARCH_QUERY    = "ED-Tech"                         # short search text

# Multi-run list: fill this with your groups
GROUPS: List[Dict[str, str]] = [
#   {"full_name": "GDSC Discussion Group 3", "search_query": "GDSC Discussion"},
   {"full_name": "General", "search_query": "General"},
      {"full_name": "Giveaways", "search_query": "Giveaways"},
   
  {"full_name": "HackArena", "search_query": "HackArena"},
    {"full_name": "Ignite n Initiate","search_query": "Initiate"},
     {"full_name": "Learning Resources","search_query": "Learning Resources"},
      {"full_name": "Workshop Series", "search_query": "Workshop"},
    #    {"full_name": "Buss. Promotion in UAE-3", "search_query": "Buss"},
    #     {"full_name": "Ai N8N Demo Session - 21st September", "search_query": "Ai N8N"},
    #      {"full_name": "N8N BuilderHub", "search_query": "BuilderHub"},
    #       {"full_name": "N8N Debug", "search_query": "N8N"},
    #        {"full_name": "AY Startup Community 7a", "search_query": "Community 7a"},
    #         {"full_name": "AY Startup Community 7b", "search_query": "Community 7b"},
    #          {"full_name": "Networking Vibe", "search_query": "Vibe"},
    #             {"full_name": "Zero's Arena: Announcements", "search_query": "Arena"},
    #                {"full_name": "Execute 3.0 Query Group", "search_query": "Query Group"},

    #            {"full_name": "BYTECAMP'25", "search_query": "BYTECAMP"},
    #              {"full_name": "Realms hackathon Queries", "search_query": "Realms"},
    #                {"full_name": "START-A-THON ( Hackathon)", "search_query": "START-A-THON"},
    #                  {"full_name": "Queries", "search_query": "Queries"},
    #                  {"full_name": "HACKJMI 25' Queries", "search_query": "HACKJMI 25'"},
    #                  {"full_name": "Vihaan 8.0 Queries", "search_query": "Vihaan 8.0"},
    #                  {"full_name": "BrinHack - Teams & Queries", "search_query": "BrinHack"},
    #                  {"full_name": "MLSC@DSU Official", "search_query": "MLSC@DSU"},
    #                    {"full_name": "MLSC-DSU Community Discussions", "search_query": "MLSC-DSU"},
    #                     {"full_name": "HackBuild Hackathon 🌟", "search_query": "HackBuild"},
                     
    #                     {"full_name": "HACK-IT-UP MSC Discussions 👀", "search_query": "HACK-IT-UP"},
                     
    #                     {"full_name": "brainwave Participants", "search_query": "brainwave"},
                     
    #                     {"full_name": "hackEDCode 2.0 ( 26th - 27th April )", "search_query": "hackEDCode"},
                     
    #                     {"full_name": "Zenith 4.0 Participants", "search_query": "Zenith"},
                     
]

HEADLESS        = False
USER_DATA_DIR   = None  # e.g. os.path.expanduser("~/.config/whatsapp-profile")
# ===================================================

HOME_WAIT = 60
SEARCH_RESULT_WAIT = 25
OPEN_CHAT_WAIT = 20
INFO_PANEL_WAIT = 20
TABLIST_WAIT = 12
MEMBERS_LIST_WAIT = 25

SCROLL_PAUSE = 0.40
MODAL_SCROLL_PAUSE = 0.55
PARTICIPANT_SCROLL_LIMIT = 1200
STAGNANT_STEPS_LIMIT = 10
VIEW_ALL_WAIT = 8

def ts(): return time.strftime("%Y-%m-%d %H:%M:%S  ")
def log(msg): print(f"{ts()}· {msg}", flush=True)
def warn(msg): print(f"{ts()}WARNING: {msg}", flush=True)
def err(msg): print(f"{ts()}ERROR: {msg}", flush=True)

def safe_filename(name: str) -> str:
    # Remove illegal filename chars and trim
    name = re.sub(r'[<>:"/\\|?*\x00-\x1F]+', '_', name).strip().strip('.')
    # Collapse whitespace
    name = re.sub(r'\s+', ' ', name)
    return name or "output"

# --------- Driver ----------
def build_driver() -> webdriver.Chrome:
    opts = Options()
    if HEADLESS: opts.add_argument("--headless=new")
    opts.add_argument("--disable-gpu"); opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage"); opts.add_argument("--window-size=1280,1000")
    if USER_DATA_DIR: opts.add_argument(f"--user-data-dir={USER_DATA_DIR}")
    d = webdriver.Chrome(options=opts); d.set_page_load_timeout(120); return d

# --------- Home / Search ----------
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
        except TimeoutException:
            continue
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

def click_row_container_for_label(wait: WebDriverWait, exact_name: str, search_el) -> bool:
    d = wait._driver
    try:
        WebDriverWait(d, SEARCH_RESULT_WAIT).until(EC.presence_of_element_located(
            (By.XPATH, "//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]")))
    except TimeoutException:
        err("Search results grid did not appear."); return False
    label = None
    try:
        label = WebDriverWait(d, 12).until(EC.presence_of_element_located(
            (By.XPATH, f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]//span[@title={repr(exact_name)}]")))
    except TimeoutException:
        err(f"No exact search result label found for {exact_name!r}."); return False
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
                f"//div[@id='pane-side']//*[(@aria-label='Search results.' or @role='grid')]//*[self::*[@role='listitem'] or self::*[@tabindex] or self::*[@aria-selected]][.//span[@title={repr(exact_name)}]][1]")
        except NoSuchElementException:
            err(f"Could not resolve a clickable row for {exact_name!r}."); return False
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
            if wait_for_chat_open(wait, exact_name): return True
        except Exception: pass
    try:
        d.execute_script("arguments[0].focus();", row); time.sleep(0.05)
        row.send_keys(Keys.ENTER)
        if wait_for_chat_open(wait, exact_name): return True
    except Exception: pass
    try:
        search_el.send_keys(Keys.DOWN); time.sleep(0.05); search_el.send_keys(Keys.ENTER)
        if wait_for_chat_open(wait, exact_name): return True
    except Exception: pass
    return False

def wait_for_chat_open(wait: WebDriverWait, exact_name: str) -> bool:
    d = wait._driver
    try: WebDriverWait(d, OPEN_CHAT_WAIT).until(EC.presence_of_element_located((By.ID, "main")))
    except TimeoutException: return False
    title_xpaths = [
        f"//div[@id='main']//header//*[@title={repr(exact_name)}]",
        f"//div[@id='main']//header//*[normalize-space(text())={repr(exact_name)}]",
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

# --------- Open Info Drawer ----------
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

# ================== Shared Parsing/Scroll Helpers ==================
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
                m = name_phone_re.search(t.replace("\u202f"," ").replace("\xa0"," "))
                if m: phone = m.group(0); break
            key = (disp, phone)
            if key in seen: continue
            seen.add(key); participants.append(Participant(disp, phone))
        except Exception:
            continue
    return participants

def find_scroll_host_within(root, driver):
    js = """
    const root=arguments[0];
    function isScrollable(e){
      const s = getComputedStyle(e);
      return (s.overflowY==='auto' || s.overflowY==='scroll') && e.scrollHeight > e.clientHeight + 4;
    }
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let cand=null;
    while (walker.nextNode()){
      const el = walker.currentNode;
      try { if (isScrollable(el)) { cand = el; break; } } catch(e){}
    }
    if (cand) return cand;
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
    try: return driver.execute_script(js, root)
    except Exception: return root

def scroll_host(driver, host, dy: int):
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

def scroll_and_collect_from_container(wait: WebDriverWait, container) -> List[Participant]:
    d = wait._driver
    host = find_scroll_host_within(container, d)
    participants: List[Participant] = []
    last_count = stagnant = 0
    for _ in range(PARTICIPANT_SCROLL_LIMIT):
        new = parse_list_items_scoped(container)
        seen = {(p.display_name, p.phone_hint) for p in participants}
        for p in new:
            if (p.display_name, p.phone_hint) not in seen:
                participants.append(p); seen.add((p.display_name, p.phone_hint))
        scroll_host(d, host, 900)
        time.sleep(MODAL_SCROLL_PAUSE)
        if len(participants) <= last_count: stagnant += 1
        else: stagnant = 0
        last_count = len(participants)
        if stagnant >= STAGNANT_STEPS_LIMIT: break
    return participants

# ================== GROUP INFO FLOW (no tab bar) ==================
def click_group_members_search(wait: WebDriverWait):
    d = wait._driver
    candidates = [
        "(.//*[self::div or self::span][contains(translate(normalize-space(.),'PARTICIPMEMBERS','particpmembers'),'participants') or contains(translate(normalize-space(.),'PARTICPMEMBERS','particpmembers'),'members')])[1]/ancestor::*[self::div or self::section][1]//button[@role='button' and (contains(@aria-label,'Search') or .//*[@data-icon='search'])]",
        "//*[@role='dialog' or @data-animate-modal-popup='true' or @aria-modal='true' or @id='app']//button[@role='button' and (contains(@aria-label,'Search') or .//*[@data-icon='search'])]",
    ]
    for xp in candidates:
        try:
            btn = d.find_element(By.XPATH, xp)
            try: d.execute_script("arguments[0].click();", btn)
            except Exception: ActionChains(d).move_to_element(btn).click(btn).perform()
            time.sleep(0.25); log("Clicked Participants search icon (Group Info)."); return True
        except Exception:
            continue
    header_candidates = [
        "//*[self::div or self::span or self::button][(@role='button') and (contains(translate(normalize-space(.),'PARTICIPMEMBERS','particpmembers'),'participants') or contains(translate(normalize-space(.),'PARTICPMEMBERS','particpmembers'),'members'))]",
        "//*[self::div or self::span][contains(translate(normalize-space(.),'PARTICIPMEMBERS','particpmembers'),'participants') or contains(translate(normalize-space(.),'PARTICPMEMBERS','particpmembers'),'members')]",
    ]
    for xp in header_candidates:
        try:
            hdr = d.find_element(By.XPATH, xp)
            try: d.execute_script("arguments[0].click();", hdr)
            except Exception: ActionChains(d).move_to_element(hdr).click(hdr).perform()
            time.sleep(0.25); log("Clicked Participants header bubble (Group Info)."); return True
        except Exception:
            continue
    return False

def find_members_modal(wait: WebDriverWait):
    d = wait._driver
    try:
        modal = WebDriverWait(d, 8).until(EC.presence_of_element_located((
            By.XPATH, "//div[@data-animate-modal-popup='true' and (contains(@aria-label,'Members') or contains(@aria-label,'Participants'))]"
        )))
        log("Members/Participants modal detected."); return modal
    except TimeoutException:
        return None

def group_info_flow(wait: WebDriverWait) -> List[Participant]:
    if not click_group_members_search(wait):
        warn("Group Info: participants search not found/clickable.")
    else:
        time.sleep(0.3)
    try:
        d = wait._driver
        view_all = WebDriverWait(d, VIEW_ALL_WAIT).until(EC.presence_of_element_located((
            By.XPATH, "//div[@role='button' and .//div[contains(normalize-space(.),'View all')]]"
        )))
        try: d.execute_script("arguments[0].click();", view_all)
        except Exception: ActionChains(d).move_to_element(view_all).click(view_all).perform()
        time.sleep(0.3); log("Clicked 'View all' (Group Info).")
    except TimeoutException:
        pass
    modal = find_members_modal(wait)
    if modal:
        log("Scrolling Members modal (Group Info)…")
        return scroll_and_collect_from_container(wait, modal)
    d = wait._driver
    try:
        container = d.find_element(By.XPATH,
            "(//*[self::div or self::section][.//*[self::div or self::span][contains(translate(normalize-space(.),'PARTICIPMEMBERS','particpmembers'),'participants') or contains(translate(normalize-space(.),'PARTICPMEMBERS','particpmembers'),'members')]])[1]"
        )
        log("Scrolling participants section in drawer (Group Info)…")
        return scroll_and_collect_from_container(wait, container)
    except Exception:
        try:
            drawer = d.find_element(By.XPATH, "//*[@id='app']")
            warn("Participants section not isolated; scrolling entire drawer (Group Info)…")
            return scroll_and_collect_from_container(wait, drawer)
        except Exception:
            warn("Group Info drawer not found for scrolling.")
            return []

# ================== COMMUNITY FLOW (with tab bar) ==================
def has_tablist(wait: WebDriverWait) -> bool:
    d = wait._driver
    try:
        WebDriverWait(d, TABLIST_WAIT).until(EC.presence_of_element_located((By.XPATH, "//div[@role='tablist']")))
        return True
    except TimeoutException:
        return False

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
        return True
    except Exception:
        return False

def click_view_all_if_present(wait: WebDriverWait):
    d = wait._driver
    try:
        view_all = WebDriverWait(d, VIEW_ALL_WAIT).until(EC.presence_of_element_located((
            By.XPATH, "//div[@role='button' and .//div[contains(normalize-space(.),'View all')]]"
        )))
        try: d.execute_script("arguments[0].click();", view_all)
        except Exception: ActionChains(d).move_to_element(view_all).click(view_all).perform()
        time.sleep(0.3); log("Clicked 'View all' to expand members list.")
    except TimeoutException:
        pass

def community_flow(wait: WebDriverWait) -> List[Participant]:
    if not has_tablist(wait): return []
    if not switch_to_community_tab(wait): return []
    click_community_members_search(wait)
    click_view_all_if_present(wait)
    modal = find_members_modal(wait)
    if modal:
        log("Scrolling Members modal (Community)…")
        return scroll_and_collect_from_container(wait, modal)
    d = wait._driver
    try:
        drawer = d.find_element(By.XPATH, "//*[@id='app']")
        log("Community drawer fallback scrolling…")
        return scroll_and_collect_from_container(wait, drawer)
    except Exception:
        return []

# ================== Legacy drawer fallback ==================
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
        except Exception:
            continue

def legacy_drawer_flow(wait: WebDriverWait) -> List[Participant]:
    d = wait._driver
    maybe_expand_members_section(wait)
    try:
        WebDriverWait(d, MEMBERS_LIST_WAIT).until(EC.presence_of_element_located((By.XPATH, "//*[@role='listitem']")))
    except TimeoutException:
        warn("No listitems found in info drawer (legacy)."); return []
    try:
        drawer = d.find_element(By.XPATH, "//*[@id='app']")
        log("Legacy drawer scrolling…")
        return scroll_and_collect_from_container(wait, drawer)
    except Exception:
        return []

# ================== Orchestrator ==================
def scrape_participants(wait: WebDriverWait) -> List[Participant]:
    members = group_info_flow(wait)
    if members:
        log(f"Group Info flow parsed {len(members)} members."); return members
    members = community_flow(wait)
    if members:
        log(f"Community flow parsed {len(members)} members."); return members
    members = legacy_drawer_flow(wait)
    if members:
        log(f"Legacy drawer parsed {len(members)} members."); return members
    return []

# ================== Save helpers ==================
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

# ================== Main (multi-run) ==================
def process_group(wait: WebDriverWait, full_group_name: str, search_query: str) -> List[Participant]:
    log(f"Processing chat (exact): {full_group_name!r} via search {search_query!r}")
    search = find_search_box(wait)
    if not search: raise RuntimeError("Search box not found.")
    log("Searching (short query)…"); clear_and_type(search, search_query); time.sleep(0.6)
    if not click_row_container_for_label(wait, full_group_name, search):
        warn("Exact match not found after short query; retrying with full name…")
        clear_and_type(search, full_group_name); time.sleep(0.6)
        if not click_row_container_for_label(wait, full_group_name, search):
            raise RuntimeError(f"Could not open chat for {full_group_name!r}")
    log("Chat opened. Opening info drawer from header avatar…")
    if not open_info_panel_from_header(wait): raise RuntimeError("Failed to open info drawer.")
    log("Scraping participants/members…")
    members = scrape_participants(wait)
    log(f"Found {len(members)} entries."); return members

def refresh_and_wait_home(driver: webdriver.Chrome, wait: WebDriverWait):
    log("Refreshing WhatsApp Web before next group…")
    driver.refresh()
    if not wait_for_home(wait):
        warn("Home not visible after refresh; reopening URL…")
        driver.get("https://web.whatsapp.com/")
        if not wait_for_home(wait):
            raise RuntimeError("Home screen did not load after refresh/open.")

def main():
    print(f"{ts()}Opening WhatsApp Web… Scan the QR if prompted.")
    driver = build_driver(); wait = WebDriverWait(driver, 30)
    try:
        driver.get("https://web.whatsapp.com/")
        if not wait_for_home(wait): raise RuntimeError("Home screen did not load (pane-side missing).")
        print(f"{ts()}Logged in, chat list visible.")

        groups_to_run: List[Dict[str, str]] = GROUPS if GROUPS else [{"full_name": FULL_GROUP_NAME, "search_query": SEARCH_QUERY}]
        total = len(groups_to_run)
        for idx, g in enumerate(groups_to_run, start=1):
            full = g.get("full_name", "").strip()
            query = g.get("search_query", full).strip() or full
            if not full:
                warn(f"[{idx}/{total}] Skipping: empty full_name."); continue

            log(f"[{idx}/{total}] Start → {full!r}")
            try:
                participants = process_group(wait, full, query)
                safe = safe_filename(full)
                csv_path  = f"{safe}.csv"
                xlsx_path = f"{safe}.xlsx"
                if participants:
                    save_csv(participants, csv_path)
                    save_xlsx(participants, xlsx_path)
                    log(f"Saved CSV → {os.path.abspath(csv_path)}")
                    log(f"Saved XLSX → {os.path.abspath(xlsx_path)}")
                else:
                    warn("No participants parsed for this group.")
            except Exception as e:
                err(f"Group failed ({full}): {e}")
            finally:
                # Refresh for the next group, unless this was the last one
                if idx < total:
                    try:
                        refresh_and_wait_home(driver, wait)
                        print(f"{ts()}Ready for next group.")
                    except Exception as e:
                        err(f"Refresh/reopen failed: {e}")
                        # Try a hard reopen once more
                        try:
                            driver.get("https://web.whatsapp.com/")
                            if not wait_for_home(wait):
                                raise RuntimeError("Home did not load after hard reopen.")
                            print(f"{ts()}Ready for next group.")
                        except Exception as e2:
                            err(f"Hard reopen failed: {e2}")
                            break

        print(f"{ts()}Done.")
    except Exception as e:
        err(f"{e}")
    finally:
        time.sleep(2); driver.quit()

if __name__ == "__main__":
    main()

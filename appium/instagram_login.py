

# # /home/ghtyghty/Documents/appium/instagram_login.py
# import os, time, traceback
# from appium import webdriver
# from appium.webdriver.common.appiumby import AppiumBy
# from appium.options.android import UiAutomator2Options
# from selenium.webdriver.support.ui import WebDriverWait
# from selenium.webdriver.support import expected_conditions as EC
# from selenium.common.exceptions import TimeoutException, StaleElementReferenceException

# UDID = os.environ.get("ANDROID_UDID","emulator-5556")
# USER = os.environ["IG_USER"]          # e.g., printila.official
# PASS = os.environ["IG_PASS"]          # e.g., 800604133App@
# SEARCH_QUERY = os.environ.get("IG_SEARCH_QUERY", "iit club")
# MAX_USERS = int(os.environ.get("IG_MAX_USERS", "25"))

# # ---- Capabilities ----
# opts = UiAutomator2Options()
# opts.set_capability("udid", UDID)
# opts.set_capability("appPackage", "com.instagram.android")
# opts.set_capability("appActivity", "com.instagram.android.activity.MainTabActivity")
# opts.set_capability("appWaitActivity", "com.instagram.*")
# opts.set_capability("noReset", False)                 # start clean to hit login flow
# opts.set_capability("autoGrantPermissions", True)
# opts.set_capability("newCommandTimeout", 300)

# # ---- Locators (from your Inspector dumps) ----
# USE_ANOTHER_PROFILE = [
#     (AppiumBy.ACCESSIBILITY_ID, "Use another profile"),
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionContains("Use another profile")'),
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Use another profile")'),
# ]

# USERNAME_EDIT = [
#     (AppiumBy.ANDROID_UIAUTOMATOR,
#      'new UiSelector().className("android.widget.EditText").descriptionContains("Username")'),
#     (AppiumBy.ACCESSIBILITY_ID, "Username, email or mobile number,"),
# ]

# PASSWORD_EDIT = [
#     (AppiumBy.ANDROID_UIAUTOMATOR,
#      'new UiSelector().className("android.widget.EditText").descriptionStartsWith("Password")'),
#     (AppiumBy.ACCESSIBILITY_ID, "Password,"),
# ]

# LOGIN_BUTTON = [
#     (AppiumBy.ACCESSIBILITY_ID, "Log in"),
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionContains("Log in")'),
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Log in")'),
# ]

# NOT_NOW = [
#     (AppiumBy.ACCESSIBILITY_ID, "Not now"),
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Not now")'),
# ]

# # ---- New locators for the post-login flow ----
# SEARCH_TAB = [
#     (AppiumBy.ID, "com.instagram.android:id/search_tab"),
#     (AppiumBy.ACCESSIBILITY_ID, "Search and explore"),
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionContains("Search")'),
# ]

# SEARCH_EDITTEXT = [
#     (AppiumBy.ID, "com.instagram.android:id/action_bar_search_edit_text"),
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().className("android.widget.EditText").textContains("Search")'),
# ]

# SEARCH_HINT_TEXT = [
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().className("android.widget.TextView").text("Search")'),
# ]

# RECYCLER_VIEW = (AppiumBy.ID, "com.instagram.android:id/recycler_view")

# FIRST_KEYWORD_TILE = [
#     (AppiumBy.ID, "com.instagram.android:id/search_keyword_title"),
# ]

# FIRST_USER_TILE = [
#     (AppiumBy.ID, "com.instagram.android:id/row_search_user_container"),
# ]

# TAB_ACCOUNTS = [
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Accounts")'),
# ]

# PROFILE_MESSAGE_BUTTON = [
#     (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().text("Message")'),
#     (AppiumBy.ACCESSIBILITY_ID, "Message"),
#     (AppiumBy.ID, "com.instagram.android:id/button_container"),
# ]

# PROFILE_ACTIONS_ROW = (AppiumBy.ID, "com.instagram.android:id/profile_header_actions_top_row")

# # ---- Helpers with stale-safe retries ----
# def first_present(wait, locators, timeout=30, cond="visible"):
#     """Return first element that matches any locator using the chosen condition."""
#     end = time.time() + timeout
#     last_err = None
#     while time.time() < end:
#         for how, val in locators:
#             try:
#                 if cond == "clickable":
#                     return wait.until(EC.element_to_be_clickable((how, val)))
#                 elif cond == "visible":
#                     return wait.until(EC.visibility_of_element_located((how, val)))
#                 else:
#                     return wait.until(EC.presence_of_element_located((how, val)))
#             except TimeoutException as e:
#                 last_err = e
#             except StaleElementReferenceException:
#                 last_err = None
#                 continue
#         time.sleep(0.2)
#     if last_err:
#         raise last_err
#     raise TimeoutException("first_present: nothing matched")

# def click_any(wait, locators, timeout=30):
#     end = time.time() + timeout
#     while time.time() < end:
#         for how, val in locators:
#             try:
#                 el = first_present(wait, [(how, val)], timeout=2, cond="clickable")
#                 el.click()
#                 time.sleep(0.6)
#                 return True
#             except (TimeoutException, StaleElementReferenceException):
#                 continue
#             except Exception:
#                 continue
#         time.sleep(0.2)
#     return False

# def type_into(wait, locators, text, timeout=30, attempts=4):
#     last_err = None
#     for _ in range(attempts):
#         try:
#             el = first_present(wait, locators, timeout=timeout, cond="visible")
#             try: el.click()
#             except Exception: pass
#             time.sleep(0.15)
#             try: el.clear()
#             except Exception: pass
#             el.send_keys(text)
#             return True
#         except StaleElementReferenceException as e:
#             last_err = e
#             time.sleep(0.4)
#             continue
#         except TimeoutException as e:
#             last_err = e
#             break
#         except Exception as e:
#             last_err = e
#             time.sleep(0.3)
#             continue
#     if last_err: raise last_err
#     raise TimeoutException("type_into: failed to type")

# def dump_ui(prefix="debug"):
#     try:
#         d.get_screenshot_as_file(f"{prefix}.png")
#         with open(f"{prefix}.pkg.txt","w") as f:
#             f.write(d.current_package or "")
#     except Exception:
#         pass

# def scroll_down_once():
#     """Generic downward swipe using W3C actions; works without element refs."""
#     try:
#         size = d.get_window_size()
#         x = int(size["width"] * 0.5)
#         start_y = int(size["height"] * 0.8)
#         end_y = int(size["height"] * 0.25)
#         d.swipe(x, start_y, x, end_y, 350)  # Appium will shim this if supported
#     except Exception:
#         # Fallback to mobile:swipeGesture
#         try:
#             size = d.get_window_size()
#             d.execute_script(
#                 "mobile: swipeGesture",
#                 {
#                     "left": 10,
#                     "top": 200,
#                     "width": size["width"] - 20,
#                     "height": size["height"] - 300,
#                     "direction": "up",
#                     "percent": 0.85,
#                 },
#             )
#         except Exception:
#             pass
#     time.sleep(0.6)

# def wait_for_recycler(wait, timeout=15):
#     return wait.until(EC.presence_of_element_located(RECYCLER_VIEW))

# def click_first_in_list(wait, item_locators, timeout=12):
#     """Click the first matching item in the recycler."""
#     end = time.time() + timeout
#     last_err = None
#     while time.time() < end:
#         try:
#             rv = wait_for_recycler(wait, timeout=4)
#             # try each locator set
#             for how, val in item_locators:
#                 items = d.find_elements(how, val)
#                 if items:
#                     try:
#                         items[0].click()
#                         time.sleep(0.7)
#                         return True
#                     except Exception as e:
#                         last_err = e
#                         continue
#         except Exception as e:
#             last_err = e
#         time.sleep(0.3)
#     if last_err:
#         raise last_err
#     return False

# def go_back(times=1, pause=0.6):
#     for _ in range(times):
#         try:
#             d.back()
#         except Exception:
#             pass
#         time.sleep(pause)

# # ---- Run flow ----
# d = webdriver.Remote("http://127.0.0.1:4723", options=opts)
# w = WebDriverWait(d, 40)

# try:
#     # Instagram foreground
#     w.until(lambda _ : d.current_package == "com.instagram.android")

#     # First screen card -> "Use another profile"
#     click_any(w, USE_ANOTHER_PROFILE, timeout=12)

#     # Username + Password
#     type_into(w, USERNAME_EDIT, USER, timeout=20)
#     type_into(w, PASSWORD_EDIT, PASS, timeout=20)

#     # Log in
#     if not click_any(w, LOGIN_BUTTON, timeout=15):
#         raise TimeoutException("Log in button not found/clickable")

#     # Post-login: "Not now"
#     click_any(w, NOT_NOW, timeout=12)
#     time.sleep(2)  # <-- keep this pause so you can see the homepage

#     # ======================
#     # Post-login flow (added)
#     # ======================

#     # 1) Tap Search tab on bottom bar
#     if not click_any(w, SEARCH_TAB, timeout=12):
#         raise TimeoutException("Search tab not found")

#     # 2) Focus the search edit box on Explore
#     # Some builds need tapping the hint first, then the edittext
#     click_any(w, SEARCH_HINT_TEXT, timeout=4)  # best-effort
#     type_into(w, SEARCH_EDITTEXT, SEARCH_QUERY, timeout=12)

#     # 3) Click first search keyword suggestion/tile
#     # Prefer the 'search_keyword_title' tile; fallback to first user tile if needed
#     clicked = False
#     try:
#         clicked = click_first_in_list(w, FIRST_KEYWORD_TILE, timeout=10)
#     except Exception:
#         clicked = False
#     if not clicked:
#         click_first_in_list(w, FIRST_USER_TILE, timeout=10)

#     # 4) Switch to "Accounts" tab (tab bar shows For you / Accounts / etc.)
#     if not click_any(w, TAB_ACCOUNTS, timeout=10):
#         # Sometimes need a tiny swipe to reveal the tab strip, then retry
#         scroll_down_once()
#         if not click_any(w, TAB_ACCOUNTS, timeout=8):
#             raise TimeoutException("Accounts tab not found")

#     time.sleep(1.2)

#     # 5) Iterate account tiles: open profile → tap "Message" → back to list
#     processed = 0
#     consecutive_empty = 0
#     while processed < MAX_USERS and consecutive_empty < 3:
#         try:
#             wait_for_recycler(w, timeout=8)
#         except Exception:
#             # If recycler isn't visible, try one back (e.g., from profile), else break
#             go_back(1)
#             try:
#                 wait_for_recycler(w, timeout=5)
#             except Exception:
#                 break

#         tiles = d.find_elements(*FIRST_USER_TILE[0])  # by ID: row_search_user_container
#         if not tiles:
#             # try alt locator or scroll a bit
#             tiles = []
#             for how, val in FIRST_USER_TILE:
#                 try:
#                     tiles = d.find_elements(how, val)
#                     if tiles: break
#                 except Exception:
#                     pass

#         if not tiles:
#             consecutive_empty += 1
#             scroll_down_once()
#             continue

#         consecutive_empty = 0

#         for idx, el in enumerate(tiles):
#             if processed >= MAX_USERS:
#                 break
#             try:
#                 el.click()
#                 # Wait for profile header/actions row, then tap Message
#                 try:
#                     first_present(w, [PROFILE_ACTIONS_ROW], timeout=10, cond="presence")
#                 except Exception:
#                     pass

#                 # Tap the 'Message' button (try text, then id)
#                 if not click_any(w, PROFILE_MESSAGE_BUTTON, timeout=8):
#                     # In some private accounts, Message may not exist; skip gracefully
#                     go_back(1)  # go back to list/profile stack safely
#                     continue

#                 # Inside DM now; go back to profile then back to list
#                 time.sleep(1.0)
#                 go_back(2)  # DM -> Profile -> Accounts list
#                 processed += 1
#                 time.sleep(0.6)

#             except (StaleElementReferenceException, TimeoutException):
#                 # If tap failed due to rebind, just continue
#                 continue
#             except Exception:
#                 # Best effort: return to list and continue
#                 go_back(2)
#                 continue

#         # After consuming visible items, scroll to load more
#         if processed < MAX_USERS:
#             scroll_down_once()

#     # done
#     print(f"Processed {processed} accounts via Message.")

# except TimeoutException:
#     dump_ui("timeout")
#     print("Timed out. See timeout.png / timeout.pkg.txt")
#     raise
# except Exception:
#     dump_ui("error")
#     print("Unexpected error. See error.png / error.pkg.txt")
#     traceback.print_exc()
#     raise
# finally:
#     try: d.quit()
#     except Exception: pass







# /home/ghtyghty/Documents/appium/instagram_login.py
import os, time, traceback
from appium import webdriver
from appium.webdriver.common.appiumby import AppiumBy
from appium.options.android import UiAutomator2Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, StaleElementReferenceException

# -------- Config --------
UDID = os.environ.get("ANDROID_UDID", "emulator-5556")
USER = os.environ["IG_USER"]
PASS = os.environ["IG_PASS"]
SEARCH_QUERY = os.environ.get("IG_SEARCH_QUERY", "iit club")
MAX_USERS = int(os.environ.get("IG_MAX_USERS", "25"))

# -------- Capabilities --------
opts = UiAutomator2Options()
opts.set_capability("udid", UDID)
opts.set_capability("appPackage", "com.instagram.android")
opts.set_capability("appActivity", "com.instagram.android.activity.MainTabActivity")
opts.set_capability("appWaitActivity", "com.instagram.*")
opts.set_capability("noReset", False)               # first run: clean login flow
opts.set_capability("autoGrantPermissions", True)
opts.set_capability("newCommandTimeout", 300)

# -------- Locators --------
USE_ANOTHER_PROFILE = [
    (AppiumBy.ACCESSIBILITY_ID, "Use another profile"),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionContains("Use another profile")'),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Use another profile")'),
]

USERNAME_EDIT = [
    (AppiumBy.ANDROID_UIAUTOMATOR,
     'new UiSelector().className("android.widget.EditText").descriptionContains("Username")'),
    (AppiumBy.ACCESSIBILITY_ID, "Username, email or mobile number,"),
]

PASSWORD_EDIT = [
    (AppiumBy.ANDROID_UIAUTOMATOR,
     'new UiSelector().className("android.widget.EditText").descriptionStartsWith("Password")'),
    (AppiumBy.ACCESSIBILITY_ID, "Password,"),
]

LOGIN_BUTTON = [
    (AppiumBy.ACCESSIBILITY_ID, "Log in"),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionContains("Log in")'),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Log in")'),
]

NOT_NOW = [
    (AppiumBy.ACCESSIBILITY_ID, "Not now"),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Not now")'),
]

# ---- Post-login nav ----
SEARCH_TAB = [
    (AppiumBy.ID, "com.instagram.android:id/search_tab"),
    (AppiumBy.ACCESSIBILITY_ID, "Search and explore"),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().descriptionContains("Search")'),
]

SEARCH_EDITTEXT = [
    (AppiumBy.ID, "com.instagram.android:id/action_bar_search_edit_text"),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().className("android.widget.EditText").textContains("Search")'),
]
SEARCH_HINT_TEXT = [
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().className("android.widget.TextView").text("Search")'),
]

RECYCLER_VIEW = (AppiumBy.ID, "com.instagram.android:id/recycler_view")

FIRST_KEYWORD_TILE = [
    (AppiumBy.ID, "com.instagram.android:id/search_keyword_title"),
]

# ---- Robust user-row locators for Accounts tab ----
FIRST_USER_TILE = [
    (AppiumBy.ID, "com.instagram.android:id/row_search_user_container"),
    (AppiumBy.ID, "com.instagram.android:id/row_search_user_simple"),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().resourceIdMatches(".*row_search_user.*")'),
]

# ---- Tabs on the search results top bar ----
TAB_ACCOUNTS = [
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().className("android.widget.Button").text("Accounts")'),
    (AppiumBy.XPATH, '//android.widget.HorizontalScrollView//android.widget.Button[@text="Accounts"]'),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().textContains("Accounts")'),
]
TAB_ACCOUNTS_SELECTED = (AppiumBy.ANDROID_UIAUTOMATOR,
                         'new UiSelector().className("android.widget.Button").text("Accounts").selected(true)')

# Profile header presence = we’re actually on a profile
PROFILE_HEADER = [
    (AppiumBy.ID, "com.instagram.android:id/profile_header_actions_top_row"),
    (AppiumBy.ANDROID_UIAUTOMATOR, 'new UiSelector().resourceIdMatches(".*profile_header.*")'),
]

# -------- Helper utilities --------
def first_present(wait, locators, timeout=30, cond="visible"):
    end = time.time() + timeout
    last_err = None
    while time.time() < end:
        for how, val in locators:
            try:
                if cond == "clickable":
                    return wait.until(EC.element_to_be_clickable((how, val)))
                elif cond == "visible":
                    return wait.until(EC.visibility_of_element_located((how, val)))
                else:
                    return wait.until(EC.presence_of_element_located((how, val)))
            except TimeoutException as e:
                last_err = e
            except StaleElementReferenceException:
                last_err = None
                continue
        time.sleep(0.2)
    if last_err:
        raise last_err
    raise TimeoutException("first_present: nothing matched")

def click_any(wait, locators, timeout=30):
    end = time.time() + timeout
    while time.time() < end:
        for how, val in locators:
            try:
                el = first_present(wait, [(how, val)], timeout=2, cond="clickable")
                el.click()
                time.sleep(0.6)
                return True
            except (TimeoutException, StaleElementReferenceException):
                continue
            except Exception:
                continue
        time.sleep(0.2)
    return False

def type_into(wait, locators, text, timeout=30, attempts=4):
    last_err = None
    for _ in range(attempts):
        try:
            el = first_present(wait, locators, timeout=timeout, cond="visible")
            try: el.click()
            except Exception: pass
            time.sleep(0.15)
            try: el.clear()
            except Exception: pass
            el.send_keys(text)
            return True
        except StaleElementReferenceException as e:
            last_err = e
            time.sleep(0.4)
            continue
        except TimeoutException as e:
            last_err = e
            break
        except Exception as e:
            last_err = e
            time.sleep(0.3)
            continue
    if last_err: raise last_err
    raise TimeoutException("type_into: failed to type")

def dump_ui(prefix="debug"):
    try:
        d.get_screenshot_as_file(f"{prefix}.png")
        with open(f"{prefix}.pkg.txt","w") as f:
            f.write(d.current_package or "")
        with open(f"{prefix}.xml","w") as f:
            f.write(d.page_source)
    except Exception:
        pass

def scroll_down_once():
    try:
        size = d.get_window_size()
        x = int(size["width"] * 0.5)
        start_y = int(size["height"] * 0.8)
        end_y = int(size["height"] * 0.25)
        d.swipe(x, start_y, x, end_y, 350)
    except Exception:
        try:
            size = d.get_window_size()
            d.execute_script(
                "mobile: swipeGesture",
                {
                    "left": 10,
                    "top": 200,
                    "width": size["width"] - 20,
                    "height": size["height"] - 300,
                    "direction": "up",
                    "percent": 0.85,
                },
            )
        except Exception:
            pass
    time.sleep(0.8)

def wait_for_recycler(wait, timeout=15):
    return wait.until(EC.presence_of_element_located(RECYCLER_VIEW))

def click_first_in_list(wait, item_locators, timeout=12):
    """Click the first matching item in the recycler."""
    end = time.time() + timeout
    last_err = None
    while time.time() < end:
        try:
            wait_for_recycler(wait, timeout=4)
            for how, val in item_locators:
                items = d.find_elements(how, val)
                if items:
                    try:
                        items[0].click()
                        time.sleep(0.7)
                        return True
                    except Exception as e:
                        last_err = e
                        continue
        except Exception as e:
            last_err = e
        time.sleep(0.3)
    if last_err:
        raise last_err
    return False

def find_user_tiles():
    for how, val in FIRST_USER_TILE:
        try:
            els = d.find_elements(how, val)
            if els:
                return els
        except Exception:
            pass
    return []

def go_back(times=1, pause=0.6):
    for _ in range(times):
        try:
            d.back()
        except Exception:
            pass
        time.sleep(pause)

def accounts_tab_selected():
    try:
        els = d.find_elements(*TAB_ACCOUNTS_SELECTED)
        return len(els) > 0
    except Exception:
        return False

def ensure_accounts_tab(wait, attempts=3):
    """Be on the 'Accounts' tab (top bar: For you | Accounts | Reels | ...)."""
    for _ in range(attempts):
        if accounts_tab_selected():
            return True
        if click_any(wait, TAB_ACCOUNTS, timeout=3):
            time.sleep(0.8)
            if accounts_tab_selected():
                return True
        # tiny nudge if tabbar gets stuck
        try:
            size = d.get_window_size()
            d.execute_script(
                "mobile: swipeGesture",
                {
                    "left": 10,
                    "top": 150,
                    "width": size["width"] - 20,
                    "height": 200,
                    "direction": "left",
                    "percent": 0.4,
                },
            )
        except Exception:
            pass
        time.sleep(0.4)
    return accounts_tab_selected()

# -------- Run flow --------
d = webdriver.Remote("http://127.0.0.1:4723", options=opts)
w = WebDriverWait(d, 40)

try:
    # Instagram in foreground
    w.until(lambda _ : d.current_package == "com.instagram.android")

    # Login flow (first run)
    click_any(w, USE_ANOTHER_PROFILE, timeout=12)
    type_into(w, USERNAME_EDIT, USER, timeout=20)
    type_into(w, PASSWORD_EDIT, PASS, timeout=20)
    if not click_any(w, LOGIN_BUTTON, timeout=15):
        raise TimeoutException("Log in button not found/clickable")
    click_any(w, NOT_NOW, timeout=12)
    time.sleep(2)

    # --- Explore / Search ---
    if not click_any(w, SEARCH_TAB, timeout=12):
        raise TimeoutException("Search tab not found")

    click_any(w, SEARCH_HINT_TEXT, timeout=4)  # best effort
    type_into(w, SEARCH_EDITTEXT, SEARCH_QUERY, timeout=12)

    # Pick the first suggestion/tile to open results
    clicked = False
    try:
        clicked = click_first_in_list(w, FIRST_KEYWORD_TILE, timeout=10)
    except Exception:
        clicked = False
    if not clicked:
        # Fallbacks: try a user tile or just "Enter" to submit search
        if not click_first_in_list(w, FIRST_USER_TILE, timeout=8):
            try:
                d.press_keycode(66)  # KEYCODE_ENTER
                time.sleep(1.0)
            except Exception:
                pass

    # >>> Ensure we are on the Accounts tab (NOT "For you")
    if not ensure_accounts_tab(w, attempts=4):
        dump_ui("no_accounts_tab")
        raise TimeoutException("Failed to switch to Accounts tab")

    time.sleep(1.0)

    # --- Iterate accounts: open profile -> back to list ---
    processed = 0
    consecutive_empty = 0
    while processed < MAX_USERS and consecutive_empty < 4:
        try:
            wait_for_recycler(w, timeout=8)
        except Exception:
            # If recycler isn't visible, go back once (e.g., from a profile)
            go_back(1)
            try:
                wait_for_recycler(w, timeout=5)
            except Exception:
                break

        # Safety: IG sometimes jumps back to "For you" after back nav
        ensure_accounts_tab(w, attempts=2)

        tiles = find_user_tiles()
        if not tiles:
            consecutive_empty += 1
            scroll_down_once()
            continue

        consecutive_empty = 0

        # Click each visible tile once
        for i in range(len(tiles)):
            if processed >= MAX_USERS:
                break
            try:
                # Re-fetch to avoid stale references after each back
                fresh = find_user_tiles()
                if i >= len(fresh):
                    break
                fresh[i].click()

                # Wait until a profile is visible
                try:
                    first_present(w, PROFILE_HEADER, timeout=10, cond="presence")
                except Exception:
                    pass

                time.sleep(0.8)  # brief look at the profile
                go_back(1)       # back to the Accounts list
                processed += 1
                time.sleep(0.5)
            except (StaleElementReferenceException, TimeoutException):
                continue
            except Exception:
                go_back(1)
                continue

        # Load more after current batch of visible items
        if processed < MAX_USERS:
            scroll_down_once()

    print(f"Processed {processed} accounts by opening their profiles.")

except TimeoutException:
    dump_ui("timeout")
    print("Timed out. See timeout.png / timeout.pkg.txt / timeout.xml")
    raise
except Exception:
    dump_ui("error")
    print("Unexpected error. See error.png / error.pkg.txt / error.xml")
    traceback.print_exc()
    raise
finally:
    try:
        d.quit()
    except Exception:
        pass

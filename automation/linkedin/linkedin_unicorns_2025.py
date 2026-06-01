
import os, sys, time, json, random, re, traceback, argparse
from urllib.parse import urlparse, quote_plus, urljoin
from datetime import datetime

import pandas as pd

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

# ───────────────────────── USER CONFIG ─────────────────────────
EMAIL = os.getenv("LI_EMAIL", "kpravin627@gmail.com")
PASS  = os.getenv("LI_PASS",  "800604133Prav@")

# COMPANY_NAMES = [
#     # "Acko", "Ai.tech", "Amagi", 
#     # "Ather Energy", "BharatPe", "BrowserStack", "CRED",
#     # "CarDekho", "Cars24", "Chargebee", "CoinDCX", "CoinSwitch", "Cult.fit", "Darwinbox",
#     # "Drools", "Eruditus", "Fractal", "Glance", "GlobalBees", "Groww", "Gupshup", "Hasura",
#     # "Icertis", "InCred Finance", "InMobi", "Infra.Market", "Innovaccer", 
#     # "Jumbotail",
#     # "Juspay", "Krutrim", "LeadSquared", "Lenskart", "Licious",
#     #  "Meesho", "Mindtickle",
#     # "Molbio Diagnostics", "Money View", "Navi", "Netradyne", "NoBroker", "OYO",
#     # "OfBusiness", "Ola", "Open Financial Technologies", 
    
#     # "Oxyzo", "Perfios",
#     # "PhysicsWallah", "Pine Labs", "Porter", "Postman", "Pristyn Care", "Purplle",
#     # "Rapido", "Razorpay", "ShareChat", 
    
#     # "Shiprocket", "Slice", "Spinny", "Udaan",
#     # "Unacademy", "Uniphore", "Upstox", "Urban Company", "VerSe Innovation",
#     # "Veritas Finance", "Vivriti Capital", "Xpressbees", "Yubi", "Zepto", "Zerodha",
#     # "Zeta", "Zetwerk", "boAt","Zomato", 
#     # "Nykaa", "Paytm", "Policybazaar", "Delhivery", "Freshworks", "Mamaearth", "FirstCry.com", "Digit Insurance", "Swiggy", "Ola Electric"
# ]
COMPANY_NAMES = [
    "1mg",
    "5irechain",
    "apnahq",
    "blackbuckresources",
    "letsblinkit",
    "byjus",
    "billdesk",
    "bigbasket-com",
    "droom-in",
    "dream11",
    "druva",
    "easemytrip-com",
    "games24x7-private-limited",
    "goodglammgroup",
    "hike",
    "housing-com",
    "lead-public-schools",
    "livspace",
    "mapmyindia",
    "mensa-brands",
    "mobikwik",
    "mobile-premier-league",
    "moglix",
    "onecard",
    "pharmeasy",
    "phonepe-internet",
    "quizizz",
    "rategain",
    "rebel-foods",
    "renew-power-apac",
    "rivigo",
    "snapdeal",
    "vedantu",
    "zoho",
    "apollopharmacy",
    "bank_bazaar",
    "bluetokaicoffeeroasters",
    "cuemath",
    "petpooja-prayosha-food-service-pvt-ltd-",
    "yatra-online-ltd",
    "spendflo",
    "cashfree",
    "instamojo",
    "bijnisapp",
    "emplo-ai",
    "gofloaters",
    "udbhata-technologies-private-limited",
    "bizplan-ai",
    "lawrbit",
    "panache-exhibitions",
    "w2s-solutions",
    "makersfuel",
    "worksera",
    "the-co-working-space",
    "cloudshopetech",
    "tuteehub-platform",
    "aazakart",
    "naihati-new-life-society",
    "startupnewsfyi",
    "pupaclic",
    "plan-thy-business",
    "imindyourbusiness",
    "vision-plus-capital",
    "interviewdesk",
    "d2b-cargo",
    "wooberly",
    "epitrans-electricals-pvt-ltd",
    "ecokadai",
    "productica-ai",
    "ask-pi",
    "inkprintindia",
    "onehash",
    "www-indiabizforsale-com",
    "lvxventures",
    "protocentral-electronics",
    "startupdope",
    "pryme-events",
    "starterscfo",
    "heizenofficial",
    "vahan-inc-",
    "snooplay",
    "genexis-biotech-pvt-ltd",
    "littlebox",
    "subit",
    "stanwithme",
    "sunmobility",
    "nrv-designx",
    "margerp",
    "punjab-thathera-art-legacy",
    "sharpsell.ai",
    "passprt-trips",
    "arivihan",
    "eonspacelabs",
    "jeh.aero",
    "mangopoint",
    "samsara",
    "codekarma-ai",
    "cautiotech"
]
KEYWORDS = [
    "HR", "Operations", "Business Development", "Sales", "Marketing", "Graphics",
    "Lead", "Team Lead", "Purchase", "COO", "CEO", "Chief Executive Officer",
    "Co-Founder", "Founder", "Business"
]

OUTPUT_XLSX = "active_unicorns_2025.xlsx"

# ────────────────────── Randomized pacing ──────────────────────
def human_sleep(min_s=0.8, max_s=1.8):
    time.sleep(random.uniform(min_s, max_s))

def human_pause_after_load(extra_min=1.2, extra_max=2.5):
    time.sleep(random.uniform(extra_min, extra_max))

def maybe_long_break(processed_companies_counter):
    n = maybe_long_break.__dict__.setdefault("next_at", random.randint(4, 8))
    if processed_companies_counter >= n:
        pause = random.uniform(20, 60)
        print(f"Taking a longer break for ~{pause:.1f}s to pace activity…")
        time.sleep(pause)
        maybe_long_break.__dict__["next_at"] = processed_companies_counter + random.randint(4, 8)

# ───────────────────────── HELPERS ─────────────────────────
def visible(el):
    try:
        return el.is_displayed() and el.is_enabled()
    except Exception:
        return False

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
            human_sleep(0.2, 0.5)
        except Exception:
            pass

def detect_restriction_or_captcha(driver):
    url = driver.current_url
    if "checkpoint/challenge" in url or "captcha" in url:
        return True
    try:
        for h in driver.find_elements(By.TAG_NAME, "h1"):
            t = (h.text or "").strip().lower()
            if any(s in t for s in ["verify", "challenge", "unusual activity"]):
                return True
    except Exception:
        pass
    return False

def wait_until_captcha_cleared(driver, wait, context_note=""):
    if not detect_restriction_or_captcha(driver):
        return
    print("\n⚠️  LinkedIn challenge detected. Solve it in the browser, then press ENTER here…", context_note)
    try:
        input()
    except Exception:
        pass
    time.sleep(3)

def clean_name(raw: str) -> str:
    t = (raw or "").strip()
    t = t.replace("·", " ").replace("•", " ")
    t = re.split(r"[|/•\n\r\t]+", t)[0].strip()
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"[^A-Za-z .'-]", "", t).strip()
    t = re.sub(r"(?i)\bis open to work\b.*$", "", t).strip()
    return t

def split_first_last(name: str):
    parts = [p for p in name.split() if p]
    if not parts:
        return None, None
    first = parts[0].lower()
    last  = parts[-1].lower() if len(parts) > 1 else None
    return first, last

def generate_three_patterns(names, company_domain):
    dom = f"@{company_domain.lower()}"
    out = {"first.last": set(), "first": set(), "firstlast": set()}
    for n in names:
        n = clean_name(n)
        if not n:
            continue
        fn, ln = split_first_last(n)
        if not fn:
            continue
        if ln:
            out["first.last"].add(f"{fn}.{ln}{dom}")
            out["firstlast"].add(f"{fn}{ln}{dom}")
        out["first"].add(f"{fn}{dom}")
    return out

def make_multiindex_columns():
    tuples = []
    tuples += [("Company Info", "Company"), ("Company Info", "Company URL"), ("Company Info", "Domain")]
    for kw in KEYWORDS:
        tuples += [(kw, "first.last@"), (kw, "first@"), (kw, "firstlast@")]
    tuples += [("All employees", "first.last@"), ("All employees", "first@"), ("All employees", "firstlast@")]
    return pd.MultiIndex.from_tuples(tuples, names=["Category", "Type"])

def row_to_multiindex(company_rec):
    data = {}
    data[("Company Info", "Company")]     = company_rec.get("company_name", "")
    data[("Company Info", "Company URL")] = company_rec.get("company_url", "")
    data[("Company Info", "Domain")]      = company_rec.get("domain", "")
    per_kw = company_rec.get("per_keyword", {})
    for kw in KEYWORDS:
        d = per_kw.get(kw, {"first.last": set(), "first": set(), "firstlast": set()})
        data[(kw, "first.last@")] = ", ".join(sorted(d.get("first.last", set())))
        data[(kw, "first@")]      = ", ".join(sorted(d.get("first", set())))
        data[(kw, "firstlast@")]  = ", ".join(sorted(d.get("firstlast", set())))
    all_d = company_rec.get("all_emails", {"first.last": set(), "first": set(), "firstlast": set()})
    data[("All employees", "first.last@")] = ", ".join(sorted(all_d.get("first.last", set())))
    data[("All employees", "first@")]      = ", ".join(sorted(all_d.get("first", set())))
    data[("All employees", "firstlast@")]  = ", ".join(sorted(all_d.get("firstlast", set())))
    return data

# ─────────────── robust writer for MultiIndex header ───────────────
def write_full_workbook(df, meta_dict, filename):
    from openpyxl.utils import get_column_letter
    from openpyxl.styles import Alignment, Font
    from openpyxl import Workbook

    tmpname = filename + ".tmp"
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"

    cols = df.columns
    if not isinstance(cols, pd.MultiIndex):
        raise ValueError("DataFrame must have MultiIndex columns")

    parents  = [c[0] for c in cols]
    children = [c[1] for c in cols]

    for i, p in enumerate(parents, start=1):
        ws.cell(row=1, column=i, value=p)
    span_start = 1
    for i in range(2, len(parents) + 1):
        if parents[i-1] != parents[i-2]:
            if i-1 > span_start:
                ws.merge_cells(start_row=1, start_column=span_start, end_row=1, end_column=i-1)
            span_start = i
    if len(parents) >= span_start:
        ws.merge_cells(start_row=1, start_column=span_start, end_row=1, end_column=len(parents))

    for i, ch in enumerate(children, start=1):
        ws.cell(row=2, column=i, value=ch)

    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    header_font  = Font(bold=True)
    for i in range(1, len(cols) + 1):
        ws.cell(row=1, column=i).alignment = header_align
        ws.cell(row=1, column=i).font = header_font
        ws.cell(row=2, column=i).alignment = header_align
        ws.cell(row=2, column=i).font = header_font
    ws.freeze_panes = "A3"

    for r_idx in range(len(df)):
        row_vals = df.iloc[r_idx].values
        for c_idx, val in enumerate(row_vals, start=1):
            ws.cell(row=r_idx + 3, column=c_idx, value=val)

    for i, (parent, child) in enumerate(cols, start=1):
        letter = get_column_letter(i)
        ws.column_dimensions[letter].width = 40 if parent != "Company Info" else 28

    ws_meta = wb.create_sheet("META")
    ws_meta.append(["key", "value"])
    for k, v in meta_dict.items():
        ws_meta.append([k, json.dumps(v) if not isinstance(v, (str, int, float)) else v])

    wb.save(tmpname)
    os.replace(tmpname, filename)

# ─────────────────────── checkpoint I/O ───────────────────────
def default_meta():
    return {
        "mode": "unicorn_names",
        "names_total": len(COMPANY_NAMES),
        "last_name_index": 0,
        "last_saved": datetime.utcnow().isoformat() + "Z",
    }

def load_existing_checkpoint(filename):
    cols = make_multiindex_columns()
    if not os.path.exists(filename):
        empty = pd.DataFrame(columns=cols)
        return empty, default_meta(), set()

    try:
        df = pd.read_excel(filename, sheet_name="Sheet1", header=[0,1], dtype=str).fillna("")
    except Exception:
        df = pd.DataFrame(columns=cols)

    try:
        df = df.reindex(columns=cols)
    except Exception:
        for tup in cols:
            if tup not in df.columns:
                df[tup] = ""
        df = df[cols]

    meta = default_meta()
    try:
        meta_df = pd.read_excel(filename, sheet_name="META")
        md = {}
        for _, r in meta_df.iterrows():
            key = str(r.get("key", "")).strip()
            val = r.get("value", "")
            if not key:
                continue
            try:
                md[key] = json.loads(val)
            except Exception:
                md[key] = val
        meta.update(md)
    except Exception:
        pass

    processed = set()
    if ("Company Info", "Company URL") in df.columns:
        processed = set([u for u in df[("Company Info", "Company URL")].tolist() if u])

    return df, meta, processed

def append_rows_checkpoint(rows_to_add, filename, meta):
    df_existing, _, _ = load_existing_checkpoint(filename)
    cols = make_multiindex_columns()
    df_rows = [row_to_multiindex(r) for r in rows_to_add]
    df_new  = pd.DataFrame(df_rows, columns=cols)
    all_df = pd.concat([df_existing, df_new], ignore_index=True)
    if ("Company Info", "Company URL") in all_df.columns:
        all_df = all_df.drop_duplicates(subset=[("Company Info", "Company URL")], keep="first")
    meta["last_saved"] = datetime.utcnow().isoformat() + "Z"
    write_full_workbook(all_df, meta, filename)

def save_meta_only(filename, meta):
    df_existing, _, _ = load_existing_checkpoint(filename)
    meta["last_saved"] = datetime.utcnow().isoformat() + "Z"
    write_full_workbook(df_existing, meta, filename)

# ───────────────────────── scraping ─────────────────────────
MAX_SCROLLS_RESULTS = 10
SCROLL_PAUSE = 1.2
PEOPLE_LOAD_ROUNDS = 8
PEOPLE_SCROLL_PAUSE = 1.0

def companies_search_url(name, page=None):
    base = f"https://www.linkedin.com/search/results/companies/?keywords={quote_plus(name)}&origin=SWITCH_SEARCH_VERTICAL"
    if page:
        base += f"&page={page}"
    return base

def collect_company_links_on_results(driver):
    """
    Return company links in on-page order (top to bottom). No alphabetical sorting.
    """
    ordered, seen = [], set()
    try:
        WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.CSS_SELECTOR, "main")))
    except Exception:
        pass
    last_count = -1
    for _ in range(MAX_SCROLLS_RESULTS):
        anchors = driver.find_elements(By.CSS_SELECTOR, "a[data-test-app-aware-link][href*='/company/']")
        if not anchors:
            cards = driver.find_elements(By.CSS_SELECTOR, "div[data-chameleon-result-urn^='urn:li:company:']")
            for card in cards:
                anchors.extend(card.find_elements(By.CSS_SELECTOR, "a[href*='/company/']"))
        for a in anchors:
            href = (a.get_attribute("href") or "").split("?")[0].rstrip("/")
            if "/company/" in href:
                href = href + "/"
                if href not in seen:
                    ordered.append(href)
                    seen.add(href)
        if len(ordered) == last_count:
            break
        last_count = len(ordered)
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(SCROLL_PAUSE + random.uniform(0.3, 0.9))
    return ordered

def extract_company_name(wait, driver, fallback_link):
    try:
        el = wait.until(EC.presence_of_element_located((
            By.XPATH, "//h1[contains(@class,'org-top-card') or contains(@class,'top-card-layout')]"
        )))
        t = (el.text or "").strip()
        if t:
            return t
    except Exception:
        pass
    title = driver.title.split(" | ")[0].strip()
    return title or fallback_link

def extract_company_domain(driver):
    try:
        a = driver.find_element(
            By.XPATH, "//dt[normalize-space()='Website']/following-sibling::dd//a[starts-with(@href,'http')]"
        )
        d = urlparse(a.get_attribute("href") or a.text).netloc.replace("www.", "")
        if d:
            return d
    except Exception:
        pass
    try:
        candidates = driver.find_elements(By.CSS_SELECTOR, "section a[href^='http']")
        for a in candidates:
            d = urlparse(a.get_attribute("href") or a.text).netloc.replace("www.", "")
            if d and "linkedin." not in d:
                return d
    except Exception:
        pass
    return None

def wait_people_results_loaded(wait):
    try:
        wait.until(EC.presence_of_element_located((
            By.XPATH, "//li[contains(@class,'org-people-profile-card__profile-card-spacing')]"
        )))
    except Exception:
        time.sleep(1.0)
    human_pause_after_load(1.0, 2.0)

def load_more_people(driver):
    clicked = False
    try:
        btns = driver.find_elements(By.CSS_SELECTOR, "button.scaffold-finite-scroll__load-button")
        for b in btns:
            if visible(b):
                try:
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", b)
                    human_sleep(0.2, 0.5)
                    b.click()
                    clicked = True
                    time.sleep(PEOPLE_SCROLL_PAUSE + random.uniform(0.2, 0.6))
                except Exception:
                    pass
    except Exception:
        pass
    driver.execute_script("window.scrollBy(0, %s);" % random.randint(800, 1600))
    time.sleep(PEOPLE_SCROLL_PAUSE + random.uniform(0.2, 0.6))
    return clicked

def parse_name_from_aria_label(text):
    if not text:
        return None
    m = re.search(r"View\s+(.+?)’s profile", text)
    if not m:
        m = re.search(r"View\s+(.+?)'s profile", text)
    return m.group(1).strip() if m else None

def collect_people_names(driver):
    names = set()
    anchors = driver.find_elements(By.CSS_SELECTOR, "a[data-test-app-aware-link][href*='/in/']")
    for a in anchors:
        txt = (a.text or "").strip()
        if txt and "LinkedIn Member" not in txt:
            names.add(txt)
        aria = a.get_attribute("aria-label") or ""
        nm = parse_name_from_aria_label(aria)
        if nm:
            names.add(nm)
    title_divs = driver.find_elements(
        By.CSS_SELECTOR,
        "div.artdeco-entity-lockup__title a .lt-line-clamp--single-line, "
        "div.artdeco-entity-lockup__title .lt-line-clamp--single-line"
    )
    for d in title_divs:
        txt = (d.text or "").strip()
        if txt and "LinkedIn Member" not in txt:
            names.add(txt)
    imgs = driver.find_elements(By.CSS_SELECTOR, ".org-people-profile-card__profile-info img[alt]")
    for img in imgs:
        alt = (img.get_attribute("alt") or "").strip()
        if alt and "LinkedIn Member" not in alt:
            names.add(alt)
    cleaned = set()
    for n in names:
        n2 = clean_name(n)
        if n2 and not re.search(r"LinkedIn\s+Member", n2, re.I):
            cleaned.add(n2)
    return cleaned

def search_people_for_keyword(driver, wait, company_url, keyword):
    people_url = urljoin(company_url, f"people/?keywords={quote_plus(keyword)}")
    driver.get(people_url)
    human_sleep(0.8, 1.6)
    accept_overlays(driver)
    wait_until_captcha_cleared(driver, wait, context_note=f"(people search for '{keyword}')")
    wait_people_results_loaded(wait)

    names = set()
    names |= collect_people_names(driver)
    for _ in range(PEOPLE_LOAD_ROUNDS):
        had_btn = load_more_people(driver)
        newly = collect_people_names(driver)
        prev = len(names)
        names |= newly
        if not had_btn and len(names) == prev:
            break
    return names

# ───────────────────────── MAIN ─────────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-name-index", type=int, default=1, help="1-based index in COMPANY_NAMES to start from.")
    parser.add_argument("--headless", action="store_true", help="Run headless.")
    parser.add_argument("--test", action="store_true", help="Test: process first name only.")
    args = parser.parse_args()

    start_name_index = max(1, int(args.start_name_index))
    TEST             = bool(args.test)

    opts = Options()
    if args.headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=opts)
    wait = WebDriverWait(driver, 20)

    df_existing, meta, processed_urls = load_existing_checkpoint(OUTPUT_XLSX)
    processed_companies_counter = 0

    try:
        # Login
        driver.get("https://www.linkedin.com/login")
        wait.until(EC.presence_of_element_located((By.ID, "username"))).send_keys(EMAIL)
        wait.until(EC.presence_of_element_located((By.ID, "password"))).send_keys(PASS)
        wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, "button[type='submit']"))).click()
        wait.until(EC.url_contains("/feed"))
        accept_overlays(driver)
        human_pause_after_load(1.4, 2.2)

        names = COMPANY_NAMES
        if TEST:
            names = COMPANY_NAMES[:1]

        for name_idx in range(start_name_index, len(names) + 1):
            company_name_query = names[name_idx - 1]
            print(f"\n=== Searching name {name_idx}/{len(names)}: {company_name_query} ===")

            # Always only FIRST PAGE and only TOP RESULT
            search_url = companies_search_url(company_name_query)
            driver.get(search_url)
            try:
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "main")))
            except Exception:
                pass
            accept_overlays(driver)
            wait_until_captcha_cleared(driver, wait, context_note=f"(results for '{company_name_query}')")
            human_pause_after_load(1.2, 2.0)

            links_on_page = collect_company_links_on_results(driver)
            if not links_on_page:
                print("  No company links found on the page for this name.")
                meta["last_name_index"] = name_idx
                save_meta_only(OUTPUT_XLSX, meta)
                continue

            top_link = links_on_page[0]
            if top_link in processed_urls:
                print("  Top result already processed earlier; skipping this name.")
                meta["last_name_index"] = name_idx
                save_meta_only(OUTPUT_XLSX, meta)
                continue

            company_rec = {
                "company_name": "",
                "company_url": top_link,
                "domain": "",
                "per_keyword": {},
                "all_emails": {"first.last": set(), "first": set(), "firstlast": set()},
            }

            try:
                # About page for name/domain
                driver.get(urljoin(top_link, "about/"))
                human_sleep(0.9, 1.8)
                accept_overlays(driver)
                wait_until_captcha_cleared(driver, wait, context_note="(company about)")

                cname  = extract_company_name(wait, driver, top_link)
                domain = extract_company_domain(driver)
                if not domain:
                    print(f"  skip (no website): {cname}")
                    processed_urls.add(top_link)
                    meta["last_name_index"] = name_idx
                    save_meta_only(OUTPUT_XLSX, meta)
                    continue

                company_rec["company_name"] = cname
                company_rec["domain"] = domain
                print(f"Company: {cname}  |  Domain: {domain}")

                for kw in KEYWORDS:
                    try:
                        names_found = search_people_for_keyword(driver, wait, top_link, kw)
                        patterns = generate_three_patterns(names_found, domain)
                        company_rec["per_keyword"][kw] = patterns
                        for k in ("first.last", "first", "firstlast"):
                            company_rec["all_emails"][k] |= patterns[k]
                        total_new = sum(len(patterns[k]) for k in ("first", "first.last", "firstlast"))
                        print(f"   {kw}: names={len(names_found)}, emails={total_new}")
                        human_sleep(0.4, 1.0)
                    except Exception as e_kw:
                        print(f"   keyword '{kw}' error: {e_kw}")
                        company_rec["per_keyword"][kw] = {"first.last": set(), "first": set(), "firstlast": set()}

                append_rows_checkpoint([company_rec], OUTPUT_XLSX, meta)
                processed_urls.add(top_link)
                processed_companies_counter += 1
                maybe_long_break(processed_companies_counter)

            except KeyboardInterrupt:
                print("\nKeyboardInterrupt: saving checkpoint and exiting…")
                save_meta_only(OUTPUT_XLSX, meta)
                raise
            except Exception as e_comp:
                print(f"  error processing company {top_link}: {e_comp}")
                traceback.print_exc()

            # mark this name as completed
            meta["last_name_index"] = name_idx
            save_meta_only(OUTPUT_XLSX, meta)

    except KeyboardInterrupt:
        print("\nRun interrupted by user. Final checkpoint written.")
        save_meta_only(OUTPUT_XLSX, meta)
    except Exception as e:
        print(f"Fatal error: {e}")
        traceback.print_exc()
        save_meta_only(OUTPUT_XLSX, meta)
    finally:
        try:
            driver.quit()
        except Exception:
            pass

if __name__ == "__main__":
    main()

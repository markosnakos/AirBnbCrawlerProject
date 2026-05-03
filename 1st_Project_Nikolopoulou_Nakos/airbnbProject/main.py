from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from datetime import datetime
import re
import json
import time
import csv

options = Options()
options.add_argument("--start-maximized")

driver = webdriver.Chrome(options=options)


# -----------------------------
# ΒΗΜΑ 1: Συνάρτηση για συλλογή URLs από μία σελίδα
# -----------------------------
def collect_urls_from_page():
    """Μαζεύει όλα τα listing URLs από την τρέχουσα σελίδα."""
    urls = []

    # Scroll αργά για να φορτώσουν ολα τα lazy-loaded listings
    # Σταματάει λίγο πριν το τέλος για να μην χάνεται το pagination
    for step in range(8):
        driver.execute_script("window.scrollBy(0, 500);")
        time.sleep(1.2)
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1.5)

    try:
        all_links = driver.find_elements(By.XPATH, "//a[contains(@href, '/rooms/')]")
        for link in all_links:
            href = link.get_attribute("href")
            if href and "/rooms/" in href:
                base = href.split("?")[0]
                if re.search(r'/rooms/\d+', base):
                    if "airbnb.com" in base:
                        base = base.replace("airbnb.com", "airbnb.gr")
                    if base not in urls:
                        urls.append(base)
    except Exception as e:
        print(f"Σφάλμα συλλογής URLs: {e}")

    # Fallback από page source
    if len(urls) < 5:
        html_source = driver.page_source
        found_ids = set(re.findall(r'/rooms/(\d{8,})', html_source))
        for room_id in found_ids:
            url = f"https://www.airbnb.gr/rooms/{room_id}"
            if url not in urls:
                urls.append(url)

    return list(dict.fromkeys(urls))


# -----------------------------
# ΒΗΜΑ 2: Συνάρτηση για μετάβαση στην επόμενη σελίδα
# -----------------------------
def get_next_page_url():
    """
    Διαβάζει το nextPageCursor από το JSON του page source
    και επιστρέφει το URL της επόμενης σελίδας.
    Επιστρέφει None αν δεν υπάρχει επόμενη σελίδα.
    """
    import json as _json
    import base64

    html = driver.page_source

    # Βρες το nextPageCursor από το embedded JSON
    m = re.search(r'"nextPageCursor"\s*:\s*"([^"]+)"', html)
    if not m:
        print("Δεν βρέθηκε nextPageCursor — τέλος σελίδων.")
        return None

    next_cursor = m.group(1)

    # Decode για επαλήθευση (debug)
    try:
        decoded = _json.loads(base64.b64decode(next_cursor + "==").decode())
        print(f"nextPageCursor: items_offset={decoded.get('items_offset')}")
    except Exception:
        pass

    # Χτίσε το URL της επόμενης σελίδας
    # Αντικατέστησε το υπάρχον cursor ή πρόσθεσε νέο
    current_url = driver.current_url
    # Αφαίρεσε παλιά cursor/pagination params
    base_url = re.sub(r'&?cursor=[^&]+', '', current_url)
    base_url = re.sub(r'&?pagination_search=[^&]+', '', base_url)
    base_url = re.sub(r'\?&', '?', base_url)

    # Πρόσθεσε το νέο cursor
    separator = "&" if "?" in base_url else "?"
    next_url = f"{base_url}{separator}cursor={next_cursor}&pagination_search=true"

    return next_url


def go_to_next_page():
    """
    Μεταβαίνει στην επόμενη σελίδα χρησιμοποιώντας το nextPageCursor.
    Δεν χρειάζεται scroll ή κλικ — απευθείας navigation στο URL.
    Επιστρέφει True αν πέτυχε, False αν δεν υπάρχει επόμενη.
    """
    next_url = get_next_page_url()
    if next_url is None:
        return False

    print(f"Μετάβαση μέσω cursor URL...")
    driver.get(next_url)
    return True


def wait_for_new_page(old_first_url, timeout=20):
    """
    Περιμένει να αλλάξει το πρώτο listing URL της σελίδας,
    ώστε να ξέρουμε ότι φόρτωσε η νέα σελίδα.
    """
    start = time.time()
    while time.time() - start < timeout:
        try:
            links = driver.find_elements(By.XPATH, "//a[contains(@href, '/rooms/')]")
            if links:
                first_href = links[0].get_attribute("href") or ""
                first_base = first_href.split("?")[0]
                if first_base != old_first_url:
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False


# -----------------------------
# ΒΗΜΑ 3: Συλλογή URLs από 10 σελίδες για κάθε περιοχή
# -----------------------------
LOCATIONS = [
    {
        "name": "Καλαμαριά",
        "url": (
            "https://www.airbnb.gr/s/%CE%9A%CE%B1%CE%BB%CE%B1%CE%BC%CE%B1%CF%81%CE%B9%CE%AC/homes"
            "?refinement_paths%5B%5D=%2Fhomes"
            "&place_id=ChIJT1kFOiE_qBQRA-Sie6Jk8iM"
            "&location_bb=QiJfL0G3zY5CIj1hQbd7AA%3D%3D"
            "&acp_id=dc89a340-d5f3-4ae9-a2a5-4c7111c7351d"
            "&date_picker_type=calendar"
            "&checkin=2026-05-17"
            "&checkout=2026-05-20"
            "&search_type=autocomplete_click"
        ),
    },
    {
        "name": "Πανόραμα",
        "url": (
            "https://www.airbnb.gr/s/%CE%A0%CE%B1%CE%BD%CF%8C%CF%81%CE%B1%CE%BC%CE%B1--%CE%98%CE%B5%CF%83%CF%83%CE%B1%CE%BB%CE%BF%CE%BD%CE%AF%CE%BA%CE%B7/homes"
            "?refinement_paths%5B%5D=%2Fhomes"
            "&checkin=2026-05-17"
            "&checkout=2026-05-20"
            "&date_picker_type=calendar"
            "&search_type=autocomplete_click"
            "&place_id=ChIJD94HcElHqBQRv7k3I9nyBGs"
            "&location_bb=QiJhqUG4WRVCIkmVQbgIkg%3D%3D"
            "&acp_id=33bf4479-2feb-4559-ba4a-c71580eaf351"
        ),
    },
    {
        "name": "Νεάπολη-Συκιές",
        "url": (
            "https://www.airbnb.gr/s/%CE%9D%CE%B5%CE%AC%CF%80%CE%BF%CE%BB%CE%B7~%CE%A3%CF%85%CE%BA%CE%B9%CE%AD%CF%82/homes"
            "?refinement_paths%5B%5D=%2Fhomes"
            "&checkin=2026-05-17"
            "&checkout=2026-05-20"
            "&date_picker_type=calendar"
            "&search_type=autocomplete_click"
            "&place_id=ChIJp60ffD44qBQR_oVH8J5YdfU"
            "&location_bb=QiKwr0G4FLJCIoUJQbd5jQ%3D%3D"
            "&acp_id=33b36b7e-0be4-4840-8b36-a9a4cd49c758"
        ),
    },
]

MAX_PAGES = 10
# Dict: location_name -> list of URLs
urls_per_location = {}

for location in LOCATIONS:
    loc_name = location["name"]
    search_url = location["url"]

    print(f"\n\n{'#' * 50}")
    print(f"📍 ΠΕΡΙΟΧΗ: {loc_name}")
    print(f"{'#' * 50}")

    driver.get(search_url)
    time.sleep(5)

    # Κλείσε cookie banner (μόνο στην πρώτη φορά συνήθως)
    try:
        cookie_btn = WebDriverWait(driver, 5).until(
            EC.element_to_be_clickable((By.XPATH,
                                        "//button[contains(text(),'Αποδοχή') or contains(text(),'Accept') "
                                        "or contains(text(),'Αποδέχομαι') or contains(text(),'OK')]"
                                        ))
        )
        cookie_btn.click()
        print("✓ Cookie banner κλείστηκε!")
        time.sleep(2)
    except Exception:
        pass

    # Περίμενε να φορτώσουν τα πρώτα listings
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located((By.XPATH, "//a[contains(@href, '/rooms/')]"))
        )
    except Exception as e:
        print(f"⚠️ Timeout αρχικής φόρτωσης: {e}")

    location_urls = []

    for page_num in range(1, MAX_PAGES + 1):
        print(f"\n{'=' * 50}")
        print(f"📄 [{loc_name}] Σελίδα {page_num}/{MAX_PAGES}")
        print(f"{'=' * 50}")

        try:
            first_link = driver.find_elements(By.XPATH, "//a[contains(@href, '/rooms/')]")
            old_first = first_link[0].get_attribute("href").split("?")[0] if first_link else ""
        except Exception:
            old_first = ""

        page_urls = collect_urls_from_page()
        new_urls = [u for u in page_urls if u not in location_urls]
        location_urls.extend(new_urls)

        print(f"  → Βρέθηκαν {len(page_urls)} URLs ({len(new_urls)} νέα)")
        print(f"  → Σύνολο [{loc_name}]: {len(location_urls)} URLs")

        if page_num == MAX_PAGES:
            print(f"\n✓ Ολοκληρώθηκε η συλλογή από {MAX_PAGES} σελίδες για {loc_name}!")
            break

        print(f"  → Μετάβαση στη σελίδα {page_num + 1}...")
        success = go_to_next_page()

        if not success:
            print(f"  ✗ Τέλος pagination για {loc_name}.")
            break

        print("  ⏳ Αναμονή φόρτωσης νέας σελίδας...")
        loaded = wait_for_new_page(old_first, timeout=25)
        print("  ✓ Νέα σελίδα φόρτωσε!" if loaded else "  ⚠️ Timeout - συνέχεια...")
        time.sleep(4)

    # Φιλτράρισμα και αποθήκευση ανά περιοχή
    location_urls = [u for u in location_urls if re.search(r'/rooms/\d+', u)]
    urls_per_location[loc_name] = location_urls
    print(f"\n✅ [{loc_name}] Συνολικά μοναδικά URLs: {len(location_urls)}")

# Συγκεντρωτική εκτύπωση
all_listing_urls = []
for loc_name, urls in urls_per_location.items():
    print(f"\n📍 {loc_name}: {len(urls)} listings")
    for url in urls:
        if url not in all_listing_urls:
            all_listing_urls.append(url)

print(f"\n\n{'=' * 50}")
print(f"✅ ΓΕΝΙΚΟ ΣΥΝΟΛΟ ΜΟΝΑΔΙΚΩΝ URLs: {len(all_listing_urls)}")
print(f"{'=' * 50}")


# -----------------------------
# HELPER FUNCTIONS
# -----------------------------
def get_first_match(patterns, text):
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1)
    return None


def extract_info_from_text(body_text):
    guests = bedrooms = beds = baths = None

    debug_lines = [
        line.strip() for line in body_text.split('\n')
        if '·' in line and any(c.isdigit() for c in line)
    ]

    full_patterns = [
        (r"(\d+)\s+guests?\s+·\s+(\d+)\s+bedroom[s]?\s+·\s+(\d+)\s+beds?\s+·\s+(\d+(?:\.\d+)?)\s+bath", 4),
        (r"(\d+)\s+guests?\s+·\s+[Ss]tudio\s+·\s+(\d+)\s+beds?\s+·\s+(\d+(?:\.\d+)?)\s+bath", 3),
        (
        r"(\d+)\s+επισκέπτ\w*\s+·\s+(\d+)\s+υπνοδωμάτι\w*\s+·\s+(\d+)\s+κρεβάτι\w*\s+·\s+(\d+(?:[,\.]\d+)?)\s+μπάνι\w*",
        4),
        (r"(\d+)\s+επισκέπτ\w*\s+·\s+Στούντιο\s+·\s+(\d+)\s+κρεβάτι\w*\s+·\s+(\d+(?:[,\.]\d+)?)\s+μπάνι\w*", 3),
        (r"(\d+)\s+επισκέπτ\w*\s+·\s+στούντιο\s+·\s+(\d+)\s+κρεβάτι\w*\s+·\s+(\d+(?:[,\.]\d+)?)\s+μπάνι\w*", 3),
    ]

    for pattern, groups in full_patterns:
        m = re.search(pattern, body_text, re.IGNORECASE)
        if m:
            if groups == 4:
                guests, bedrooms, beds = m.group(1), m.group(2), m.group(3)
                baths = m.group(4).replace(",", ".")
            else:
                guests, bedrooms, beds = m.group(1), "0", m.group(2)
                baths = m.group(3).replace(",", ".")
            return guests, bedrooms, beds, baths, debug_lines

    search_space = "\n".join(debug_lines) if debug_lines else body_text

    guests = get_first_match([r"(\d+)\s+guests?\b", r"(\d+)\s+επισκέπτ\w*"], search_space)
    bedrooms = get_first_match([r"(\d+)\s+bedrooms?\b", r"(\d+)\s+υπνοδωμάτι\w*"], search_space)

    if bedrooms is None:
        if re.search(r"\bstudio\b", search_space, re.IGNORECASE) or re.search(r"στούντιο", search_space, re.IGNORECASE):
            bedrooms = "0"

    beds = get_first_match([
        r"(\d+)\s+beds?\b", r"(\d+)\s+κρεβάτι\w*",
        r"(\d+)\s+μονό\s+κρεβάτι", r"(\d+)\s+διπλό\s+κρεβάτι",
    ], search_space)

    baths = get_first_match([r"(\d+(?:[.,]\d+)?)\s+baths?\b", r"(\d+(?:[.,]\d+)?)\s+μπάνι\w*"], search_space)

    if baths is None:
        if re.search(r"shared bath", search_space, re.IGNORECASE) or re.search(r"κοινόχρηστο\s+μπάνι", search_space,
                                                                               re.IGNORECASE):
            baths = "shared"

    if baths is not None:
        baths = baths.replace(",", ".")

    return guests, bedrooms, beds, baths, debug_lines


def extract_info_from_html(html):
    def get_json_value(keys):
        for key in keys:
            m = re.search(rf'"{key}"\s*:\s*([0-9]+(?:\.[0-9]+)?)', html)
            if m:
                return m.group(1)
        return None

    guests = get_json_value(["accommodates", "numberOfGuests", "guestCapacity"])
    bedrooms = get_json_value(["bedrooms", "bedroomCount"])
    beds = get_json_value(["beds", "bedCount"])
    baths = get_json_value(["bathrooms", "bathroomCount"])

    if baths is None:
        if re.search(r"shared bath", html, re.IGNORECASE) or re.search(r"κοινόχρηστο\s+μπάνι", html, re.IGNORECASE):
            baths = "shared"

    return guests, bedrooms, beds, baths


# -----------------------------
# ΒΗΜΑ 4: Scrape κάθε listing
# -----------------------------
def scrape_listing(url, check_in="2026-05-17", check_out="2026-05-20"):
    listing_url = f"{url}?check_in={check_in}&check_out={check_out}"
    driver.get(listing_url)

    try:
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.XPATH,
                                            "//*[contains(text(),'επισκέπτ') or contains(text(),'guest') "
                                            "or contains(text(),'νύχτα') or contains(text(),'night')]"
                                            ))
        )
    except Exception:
        pass

    time.sleep(4)

    try:
        cookie_btn = WebDriverWait(driver, 3).until(
            EC.element_to_be_clickable((By.XPATH,
                                        "//button[contains(text(),'Αποδοχή') or contains(text(),'Accept') "
                                        "or contains(text(),'Αποδέχομαι') or contains(text(),'OK')]"
                                        ))
        )
        cookie_btn.click()
        time.sleep(1)
    except Exception:
        pass

    html = driver.page_source
    body_text = driver.find_element(By.TAG_NAME, "body").text
    current_url = driver.current_url
    title = driver.title

    # --- LATITUDE / LONGITUDE ---
    latitude = longitude = None
    for pattern in [
        r'"latitude"\s*:\s*([-]?\d+\.\d+).*?"longitude"\s*:\s*([-]?\d+\.\d+)',
        r'"lat"\s*:\s*([-]?\d+\.\d+).*?"lng"\s*:\s*([-]?\d+\.\d+)',
    ]:
        m = re.search(pattern, html, re.DOTALL)
        if m:
            latitude, longitude = m.group(1), m.group(2)
            break

    # Φιλτράρισμα - μόνο Θεσσαλονίκη
    if latitude:
        try:
            lat_float = float(latitude)
            if not (40.0 < lat_float < 41.0):
                print(f"  ✗ Εκτός Θεσσαλονίκης (lat={latitude}), παραλείπεται")
                return None
        except Exception:
            pass

    # --- GUESTS / BEDROOMS / BEDS / BATHS ---
    guests, bedrooms, beds, baths, debug_lines = extract_info_from_text(body_text)
    html_guests, html_bedrooms, html_beds, html_baths = extract_info_from_html(html)

    if guests is None: guests = html_guests
    if bedrooms is None: bedrooms = html_bedrooms
    if beds is None: beds = html_beds
    if baths is None: baths = html_baths

    if any(x is None for x in [guests, bedrooms, beds, baths]):
        print(f"  ⚠️  DEBUG - Ελλιπή info για: {url}")
        print(f"  DEBUG lines με · : {debug_lines[:5]}")

    # --- RATING ---
    rating = None
    for pat in [r"Rated\s+([\d.]+)\s+out of 5", r"Βαθμολογία\s+([\d,]+)\s+στα 5",
                r'"ratingValue"\s*:\s*([\d.]+)', r'"value"\s*:\s*([\d.]+)']:
        source = html if '"' in pat else body_text
        m = re.search(pat, source)
        if m:
            rating = m.group(1).replace(",", ".")
            break

    # --- REVIEWS ---
    reviews = None
    for pat in [r"(\d+)\s+reviews", r"(\d+)\s+κριτικ", r'"reviewCount"\s*:\s*(\d+)']:
        source = html if '"reviewCount"' in pat else body_text
        m = re.search(pat, source)
        if m:
            reviews = m.group(1)
            break

    # --- HOST NAME ---
    host_name = None
    for pattern in [
        r'"title"\s*:\s*"(?:Οικοδεσπότης|Οικοδεσπότισσα|Hosted by)[:\s]+([^"]+)"',
        r'HOST_OVERVIEW[^}]*"title"\s*:\s*"(?:Οικοδεσπότης|Οικοδεσπότισσα|Hosted by)[:\s]+([^"]+)"',
        r'"cardData"\s*:\s*\{[^}]*"name"\s*:\s*"([^"]+)"',
    ]:
        m = re.search(pattern, html, re.DOTALL)
        if m:
            host_name = m.group(1).strip()
            break

    # --- SUPERHOST ---
    superhost = "Yes" if any(x in body_text for x in ["Superhost", "Υπεραμοιβαίος", "είναι Superhost"]) else "No"

    # --- GUEST FAVOURITE ---
    guest_favourite = "Yes" if any(x in body_text for x in [
        "Guest favorite", "Guest favourite", "Αγαπημένο των επισκεπτών",
        "αγαπημένα καταλύματα στην Airbnb", "One of the most loved homes",
    ]) else "No"

    # --- PRICE ---
    price = None
    for pat in [r"(\d+)\s*€\s*τη\s*νύχτα", r"€\s*(\d+)\s*τη\s*νύχτα",
                r"(\d+)\s*€\s*per night", r"€\s*(\d+)\s*per night"]:
        m = re.search(pat, body_text)
        if m:
            price = m.group(1)
            break

    if not price:
        for pat in [r'"qualifiedDisplayPrice"\s*:\s*"€\s*(\d+)"',
                    r'"discountedPrice"\s*:\s*"?(\d+)"?',
                    r'"originalPrice"\s*:\s*"?(\d+)"?']:
            m = re.search(pat, html)
            if m:
                price = m.group(1)
                break

    if not price:
        for pat in [r"€\s*(\d+)\s*συνολικά", r"(\d+)\s*€\s*συνολικά"]:
            m = re.search(pat, body_text)
            if m:
                total = int(m.group(1))
                d1 = datetime.strptime(check_in, "%Y-%m-%d")
                d2 = datetime.strptime(check_out, "%Y-%m-%d")
                nights = (d2 - d1).days
                if nights > 0:
                    price = str(round(total / nights))
                break

    # --- CHARACTERISTICS ---
    characteristics = []
    try:
        match = re.search(r'"seeAllAmenitiesGroups"\s*:\s*(\[.*?\])\s*,\s*"shouldRemove', html, re.DOTALL)
        if match:
            amenities_json = json.loads(match.group(1))
            for group in amenities_json:
                for amenity in group.get("amenities", []):
                    if amenity.get("available", False):
                        t = amenity.get("title", "").strip()
                        if t and t not in characteristics:
                            characteristics.append(t)
    except Exception:
        pass

    if not characteristics:
        try:
            match = re.search(r'"previewAmenitiesGroups"\s*:\s*(\[.*?\])\s*,\s*"seeAll', html, re.DOTALL)
            if match:
                preview_json = json.loads(match.group(1))
                for group in preview_json:
                    for amenity in group.get("amenities", []):
                        if amenity.get("available", False):
                            t = amenity.get("title", "").strip()
                            if t and t not in characteristics:
                                characteristics.append(t)
        except Exception:
            pass

    return {
        "url": current_url,
        "title": title,
        "price_per_night": price,
        "guests": guests,
        "bedrooms": bedrooms,
        "beds": beds,
        "baths": baths,
        "rating": rating,
        "reviews": reviews,
        "host_name": host_name,
        "superhost": superhost,
        "guest_favourite": guest_favourite,
        "characteristics": characteristics,
        "latitude": latitude,
        "longitude": longitude,
    }


# -----------------------------
# ΒΗΜΑ 5: Scrape όλα τα listings
# -----------------------------
all_data = []

print(f"\n\n{'=' * 50}")
print(f"🏠 Έναρξη scraping {len(all_listing_urls)} listings...")
print(f"{'=' * 50}\n")

# Δημιούργησε αντίστροφο map: url -> location_name
url_to_location = {}
for loc_name, urls in urls_per_location.items():
    for url in urls:
        url_to_location[url] = loc_name

for i, url in enumerate(all_listing_urls):
    location_name = url_to_location.get(url, "Unknown")
    print(f"\n[{i + 1}/{len(all_listing_urls)}] [{location_name}] Scraping: {url}")
    try:
        data = scrape_listing(url)
        if data is None:
            continue
        data["location"] = location_name  # Προσθήκη location field
        all_data.append(data)
        print(f"  ✓ {data['title'][:60]}")
        print(
            f"  Price: {data['price_per_night']}€ | "
            f"Guests: {data['guests']} | Bedrooms: {data['bedrooms']} | "
            f"Beds: {data['beds']} | Baths: {data['baths']} | "
            f"Rating: {data['rating']} | Reviews: {data['reviews']}"
        )
    except Exception as e:
        print(f"  ✗ Σφάλμα: {e}")

    time.sleep(2)

# -----------------------------
# ΕΚΤΥΠΩΣΗ ΑΠΟΤΕΛΕΣΜΑΤΩΝ
# -----------------------------
print(f"\n\n{'=' * 50}")
print(f"✅ ΣΥΝΟΛΟ: {len(all_data)} listings scraped")
print(f"{'=' * 50}")
for i, d in enumerate(all_data):
    print(f"\n--- Listing {i + 1} [{d.get('location', '?')}] ---")
    for key, value in d.items():
        if key != "characteristics":
            print(f"  {key}: {value}")
    print(f"  characteristics ({len(d['characteristics'])}): {d['characteristics']}")

if all_data:
    csv_filename = "airbnb_listings.csv"
    fieldnames = [
        "url", "title", "price_per_night", "guests", "bedrooms", "beds", "baths",
        "rating", "reviews", "host_name", "superhost", "guest_favourite",
        "characteristics", "latitude", "longitude", "location"
    ]
    with open(csv_filename, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for d in all_data:
            row = dict(d)
            # Μετέτρεψε τη λίστα characteristics σε string
            row["characteristics"] = " | ".join(d.get("characteristics", []))
            writer.writerow(row)
    print(f"\n Αποθηκεύτηκαν {len(all_data)} listings στο '{csv_filename}'")
else:
    print("\n Δεν υπάρχουν δεδομένα για αποθήκευση.")

input("\nΠάτα Enter για κλείσιμο...")
driver.quit()

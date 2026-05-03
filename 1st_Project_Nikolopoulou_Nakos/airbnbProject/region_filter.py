import csv

# -----------------------------
# ΟΡΙΣΜΟΣ ΠΕΡΙΟΧΩΝ ΜΕ MARGINS
# -----------------------------
LOCATIONS = {
    "Καλαμαριά": {
        "lat_center": 40.5825,
        "lon_center": 22.9505,
        "lat_margin": 0.03,
        "lon_margin": 0.04,
    },
    "Πανόραμα": {
        "lat_center": 40.5878,
        "lon_center": 23.0310,
        "lat_margin": 0.03,
        "lon_margin": 0.04,
    },
    "Νεάπολη-Συκιές": {
        "lat_center": 40.6550,
        "lon_center": 22.9500,
        "lat_margin": 0.04,
        "lon_margin": 0.04,
    },
}

def is_in_location(lat, lon, location_info):
    """Ελέγχει αν ένα listing βρίσκεται εντός των ορίων μιας περιοχής."""
    lat_min = location_info["lat_center"] - location_info["lat_margin"]
    lat_max = location_info["lat_center"] + location_info["lat_margin"]
    lon_min = location_info["lon_center"] - location_info["lon_margin"]
    lon_max = location_info["lon_center"] + location_info["lon_margin"]
    return lat_min <= lat <= lat_max and lon_min <= lon <= lon_max

def get_location(lat, lon):
    """Επιστρέφει την περιοχή στην οποία ανήκει το listing."""
    for loc_name, loc_info in LOCATIONS.items():
        if is_in_location(lat, lon, loc_info):
            return loc_name
    return None

# -----------------------------
# ΔΙΑΒΑΣΕ ΤΟ ΑΡΧΙΚΟ CSV
# -----------------------------
input_file = "airbnb_listings.csv"
output_file = "airbnb_listings_filtered.csv"

all_rows = []
with open(input_file, "r", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    fieldnames = reader.fieldnames
    for row in reader:
        all_rows.append(row)

print(f"📂 Διαβάστηκαν {len(all_rows)} listings από το '{input_file}'")

# -----------------------------
# ΦΙΛΤΡΑΡΙΣΜΑ ΜΕ ΒΑΣΗ LAT/LON
# -----------------------------
filtered_rows = []
skipped = 0
stats = {loc: 0 for loc in LOCATIONS.keys()}

for row in all_rows:
    try:
        lat = float(row["latitude"])
        lon = float(row["longitude"])
    except (ValueError, TypeError):
        print(f"  ⚠️ Δεν βρέθηκαν έγκυρα συντεταγμένα για: {row.get('url', '?')}")
        skipped += 1
        continue

    location = get_location(lat, lon)

    if location:
        row["location"] = location  # Ενημέρωσε το location field
        filtered_rows.append(row)
        stats[location] += 1
    else:
        print(f"  ✗ Εκτός περιοχών (lat={lat}, lon={lon}): {row.get('title', '?')[:50]}")
        skipped += 1

# -----------------------------
# ΑΠΟΘΗΚΕΥΣΗ ΣΤΟ ΝΕΟ CSV
# -----------------------------
with open(output_file, "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(filtered_rows)

# -----------------------------
# ΕΚΤΥΠΩΣΗ ΣΤΑΤΙΣΤΙΚΩΝ
# -----------------------------
print(f"\n Αποθηκεύτηκαν {len(filtered_rows)} listings στο '{output_file}'")
print(f" Αφαιρέθηκαν {skipped} listings εκτός περιοχών")
print(f"\n Listings ανά περιοχή:")
for loc, count in stats.items():
    loc_info = LOCATIONS[loc]
    lat_min = loc_info["lat_center"] - loc_info["lat_margin"]
    lat_max = loc_info["lat_center"] + loc_info["lat_margin"]
    lon_min = loc_info["lon_center"] - loc_info["lon_margin"]
    lon_max = loc_info["lon_center"] + loc_info["lon_margin"]
    print(f"  📍 {loc}: {count} listings")
    print(f"     Lat: [{lat_min:.4f}, {lat_max:.4f}] | Lon: [{lon_min:.4f}, {lon_max:.4f}]")
"""The starting catalog. It fills an empty database the first time the store runs.

After that the database is what counts. To replace its products, categories and
offers with this file, run update-catalog.bat (python -m backend.update_catalog).

Drawings ("art") are defined in frontend/art.js.
"""

# Offers are applied in this order. Times are Indian Standard Time.
# (id, name, starts, ends)
OFFERS = [
    ("christmas", "Christmas offer", "2026-12-01T00:00:00+05:30", "2027-01-06T00:00:00+05:30"),
    ("newyear", "New Year offer", "2026-12-01T00:00:00+05:30", "2027-01-06T00:00:00+05:30"),
]

# Main heading: (id, name, group, tint, art, [(sub-category id, name), ...])
CATEGORIES = [
    ("industrial-tools", "Industrial tools & equipment", "industrial", "#fbe6bd", "drill", [
        ("drilling-machines", "Drilling machines"),
        ("grinding-machines", "Grinding machines"),
        ("welding-machines", "Welding machines"),
        ("cnc-machines", "CNC machines"),
    ]),
    ("measuring-instruments", "Measuring instruments", "industrial", "#dfe8f7", "caliper", [
        ("vernier-calipers", "Vernier calipers"),
        ("micrometers", "Micrometers"),
        ("temperature-sensors", "Temperature sensors"),
    ]),
    ("motors-power-transmission", "Motors & power transmission", "industrial", "#d9ece4", "motor", [
        ("electric-motors", "Electric motors"),
        ("gearboxes", "Gearboxes"),
        ("chain-drives", "Chain drives"),
        ("v-belts", "V-belts"),
    ]),
    ("hydraulic-pneumatic", "Hydraulic & pneumatic systems", "industrial", "#f8dfd9", "compressor", [
        ("hydraulic-pumps", "Hydraulic pumps"),
        ("hydraulic-cylinders", "Hydraulic cylinders"),
        ("air-compressors", "Air compressors"),
        ("pneumatic-valves", "Pneumatic valves"),
    ]),
    ("electronics", "Electronics", "everyday", "#dfe8f7", "headphones", []),
    ("fashion", "Fashion", "everyday", "#f9e1dc", "sweater", []),
    ("home", "Home and kitchen", "everyday", "#fbecc9", "lamp", []),
    ("beauty", "Beauty", "everyday", "#f6dfec", "perfume", []),
    ("toys", "Toys and games", "everyday", "#e5e1f8", "blocks", []),
    ("books", "Books", "everyday", "#dcefe6", "books", []),
    ("grocery", "Grocery", "everyday", "#f3e6d8", "cookies", []),
    ("sports", "Sports", "everyday", "#d9eff2", "dumbbell", []),
]

# (id, name, details, category id, regular price in rupees,
#  Christmas % off, New Year % off, art, trending)
PRODUCTS = [
    (1, "Wireless over-ear headphones", "", "electronics", 4999, 40, 10, "headphones", True),
    (2, "Smart watch with heart-rate tracking", "", "electronics", 6999, 35, 15, "watch", True),
    (3, "Knitted winter sweater", "", "fashion", 2499, 40, 15, "sweater", True),
    (4, "Everyday running sneakers", "", "fashion", 3499, 30, 10, "sneaker", False),
    (5, "Bedside table lamp", "", "home", 1799, 25, 10, "lamp", False),
    (6, "Electric kettle, 1.5 litre", "", "home", 1999, 35, 10, "kettle", False),
    (7, "Floral eau de parfum, 50 ml", "", "beauty", 2999, 30, 15, "perfume", False),
    (8, "Matte lipstick", "", "beauty", 799, 20, 10, "lipstick", False),
    (9, "Wooden building blocks", "", "toys", 1299, 30, 10, "blocks", False),
    (10, "Soft teddy bear", "", "toys", 1499, 40, 10, "teddy", True),
    (11, "Holiday fiction box set", "", "books", 1599, 35, 10, "books", False),
    (12, "New Year planner and journal", "", "books", 699, 20, 15, "journal", False),
    (13, "Butter cookies gift tin", "", "grocery", 899, 25, 10, "cookies", False),
    (14, "Roasted coffee beans, 500 g", "", "grocery", 749, 20, 10, "coffee", False),
    (15, "Dumbbell pair, 5 kg each", "", "sports", 2299, 30, 15, "dumbbell", False),
    (16, "Match football, size 5", "", "sports", 1199, 25, 10, "football", False),

    # Industrial tools & equipment
    (101, "Impact drill", "13 mm chuck, 750 W", "drilling-machines", 3299, 30, 10, "drill", True),
    (102, "Pillar drilling machine", "16 mm capacity, 5 speeds", "drilling-machines", 14999, 20, 10, "pillardrill", False),
    (103, "Angle grinder", "100 mm disc, 850 W", "grinding-machines", 2799, 30, 10, "anglegrinder", False),
    (104, "Bench grinder", "150 mm wheels, 375 W", "grinding-machines", 4499, 25, 10, "benchgrinder", False),
    (105, "Inverter arc welder", "200 A, single phase", "welding-machines", 7999, 35, 10, "welder", False),
    (106, "MIG welding machine", "250 A, three phase", "welding-machines", 28999, 20, 10, "mig", False),
    (107, "Desktop CNC router", "300 × 400 mm bed", "cnc-machines", 45999, 20, 10, "cncrouter", False),
    (108, "CNC milling machine", "3 axis, enclosed", "cnc-machines", 549000, 10, 5, "cncmill", False),

    # Measuring instruments
    (201, "Vernier caliper", "150 mm, stainless steel", "vernier-calipers", 899, 25, 10, "caliper", False),
    (202, "Digital vernier caliper", "150 mm, 0.01 mm display", "vernier-calipers", 1499, 35, 15, "digitalcaliper", True),
    (203, "Outside micrometer", "0–25 mm, 0.01 mm", "micrometers", 1299, 25, 10, "micrometer", False),
    (204, "Digital micrometer", "0–25 mm, 0.001 mm display", "micrometers", 3499, 30, 10, "digitalmicrometer", False),
    (205, "K-type thermocouple", "2 m cable, screw fitting", "temperature-sensors", 499, 20, 10, "thermocouple", False),
    (206, "PT100 temperature sensor", "100 mm probe, terminal head", "temperature-sensors", 1249, 25, 10, "pt100", False),

    # Motors & power transmission
    (301, "Single-phase electric motor", "1 HP, 1440 rpm", "electric-motors", 6499, 25, 10, "motor", True),
    (302, "Three-phase electric motor", "3 HP, 1440 rpm", "electric-motors", 12999, 20, 10, "motor3", False),
    (303, "Worm gearbox", "30:1 ratio", "gearboxes", 5999, 25, 10, "gearbox", False),
    (304, "Helical gearbox", "10:1 ratio", "gearboxes", 18499, 20, 10, "helicalgearbox", False),
    (305, "Roller chain", "08B size, 5 m", "chain-drives", 1899, 25, 10, "chain", False),
    (306, "Chain and sprocket set", "08B size, 18 teeth", "chain-drives", 2999, 30, 10, "sprocket", False),
    (307, "B-section V-belt", "1,000 mm", "v-belts", 399, 20, 10, "vbelt", False),
    (308, "A-section V-belts, set of 4", "900 mm each", "v-belts", 999, 25, 15, "vbelts", False),

    # Hydraulic & pneumatic systems
    (401, "Hydraulic gear pump", "16 cc per turn", "hydraulic-pumps", 5499, 25, 10, "pump", False),
    (402, "Hydraulic vane pump", "28 cc per turn", "hydraulic-pumps", 14999, 20, 10, "vanepump", False),
    (403, "Double-acting hydraulic cylinder", "63 mm bore, 300 mm stroke", "hydraulic-cylinders", 8999, 25, 10, "cylinder", False),
    (404, "Lifting cylinder", "10 tonne, 100 mm stroke", "hydraulic-cylinders", 6499, 20, 10, "liftcylinder", False),
    (405, "Portable air compressor", "25 litre, 1.5 HP", "air-compressors", 9999, 35, 10, "compressor", True),
    (406, "Workshop air compressor", "100 litre, 3 HP", "air-compressors", 27999, 20, 10, "compressor2", False),
    (407, "Solenoid valve, 5/2 way", "24 V DC, 1/4 inch ports", "pneumatic-valves", 999, 25, 10, "solenoid", False),
    (408, "Hand lever valve, 3/2 way", "1/4 inch ports", "pneumatic-valves", 849, 20, 10, "levervalve", False),
]

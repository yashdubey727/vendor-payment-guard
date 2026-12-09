"""Fictional supplier world for Vendor Payment Guard.

Everything here is made up: companies, people, domains and bank accounts.
Bank routing numbers start with "99", which is not a valid US routing prefix,
so nothing can be mistaken for a real account.
"""
import random

BUYERS = [
    {"id": "B001", "name": "Northfield Builders", "industry": "construction", "employees": 60,
     "ap_contact": "Maria Lopez", "domain": "northfieldbuilders.example"},
    {"id": "B002", "name": "Harbor Point Dental Group", "industry": "dental", "employees": 45,
     "ap_contact": "Kevin Park", "domain": "harborpointdental.example"},
    {"id": "B003", "name": "Greenline Property Management", "industry": "property management", "employees": 120,
     "ap_contact": "Aisha Bello", "domain": "greenlinepm.example"},
    {"id": "B004", "name": "Summit Valley Manufacturing", "industry": "manufacturing", "employees": 210,
     "ap_contact": "Tom Becker", "domain": "summitvalleymfg.example"},
    {"id": "B005", "name": "Bright Futures Nonprofit", "industry": "nonprofit", "employees": 35,
     "ap_contact": "Grace Kim", "domain": "brightfutures.example"},
]

# Supplier name parts by category, so names fit what each buyer would purchase.
CATEGORIES = {
    "lumber and building materials": (["Cedar", "Ridge", "Oakmont", "Pinecrest", "Timberline", "Granite", "Keystone", "Ironwood"],
                                      ["Lumber", "Building Supply", "Materials", "Supply Co"]),
    "concrete and aggregates": (["Bedrock", "Stonebridge", "Riverbend", "Bluestone", "Quarry Hill"],
                                ["Concrete", "Aggregates", "Ready Mix"]),
    "electrical": (["Brightwire", "Voltline", "Circuit", "Northstar", "Amp"],
                   ["Electrical", "Electric Supply", "Power Systems"]),
    "plumbing and HVAC": (["Flowright", "Clearwater", "AirPro", "Thermo", "Copperline"],
                          ["Plumbing", "HVAC", "Mechanical", "Heating & Air"]),
    "equipment rental": (["Heavy Duty", "Liftmaster", "Big Iron", "TrackStar"],
                         ["Equipment Rental", "Rentals", "Machinery"]),
    "dental supplies": (["Pearl", "Smileline", "Enamel", "BrightBite", "Molar"],
                        ["Dental Supply", "Dental Labs", "Medical Supply"]),
    "cleaning and janitorial": (["Sparkle", "FreshStart", "ProClean", "Spotless"],
                                ["Janitorial", "Cleaning Services", "Facility Services"]),
    "landscaping": (["Evergreen", "Meadow", "GreenThumb", "Willow"],
                    ["Landscaping", "Grounds Care", "Lawn & Garden"]),
    "IT services": (["ByteBridge", "Cloudnine", "Netwise", "Pixel", "Logic"],
                    ["IT Solutions", "Managed Services", "Tech Partners"]),
    "office supplies": (["Paperclip", "Deskmate", "Officeline", "Inkwell"],
                        ["Office Supply", "Business Products"]),
    "industrial parts": (["Precision", "Gearworks", "Steelcraft", "Torque"],
                         ["Industrial Supply", "Parts & Components", "Fasteners"]),
    "printing and marketing": (["Brightprint", "Canvas", "Inkspot", "Signal"],
                               ["Printing", "Print & Promo", "Media"]),
    "catering and events": (["Golden Spoon", "Harvest Table", "Fresh Fork"],
                            ["Catering", "Events"]),
    "security services": (["Guardian", "Sentinel", "Shieldpoint"],
                          ["Security", "Protective Services"]),
    "waste management": (["Clean Earth", "Greenway", "Recyclo"],
                         ["Waste Services", "Disposal", "Recycling"]),
}

BUYER_CATEGORIES = {
    "construction": ["lumber and building materials", "concrete and aggregates", "electrical", "plumbing and HVAC",
                     "equipment rental", "waste management", "security services"],
    "dental": ["dental supplies", "cleaning and janitorial", "IT services", "office supplies"],
    "property management": ["cleaning and janitorial", "landscaping", "plumbing and HVAC", "electrical",
                            "security services", "waste management"],
    "manufacturing": ["industrial parts", "equipment rental", "electrical", "IT services", "waste management"],
    "nonprofit": ["printing and marketing", "catering and events", "office supplies", "IT services"],
}

SUFFIXES = ["Inc.", "LLC", "Co.", "Corp.", "Group LLC"]
REGIONS = ["Tri-State", "Hudson", "Metro", "Northeast", "Liberty", "Empire", "Garden State", "Atlantic",
           "Coastal", "Midtown", "Valley", "Lakeside", "Capital", "Union", "Riverside", "Harbor"]
FIRST = ["James", "Linda", "Robert", "Patricia", "Michael", "Jennifer", "David", "Susan", "Carlos", "Priya",
         "Wei", "Fatima", "Daniel", "Emily", "Andre", "Sofia", "Hiro", "Olivia", "Marcus", "Nadia", "Ethan",
         "Chloe", "Raj", "Ana", "Brian", "Lauren", "Omar", "Rachel", "Victor", "Hannah"]
LAST = ["Smith", "Johnson", "Garcia", "Miller", "Davis", "Martinez", "Nguyen", "Patel", "Kim", "Brown",
        "Wilson", "Anderson", "Thomas", "Moore", "Jackson", "Lee", "Harris", "Clark", "Lewis", "Walker",
        "Hall", "Young", "Allen", "King", "Wright", "Scott", "Green", "Baker", "Adams", "Nelson"]
TITLES = ["Accounts Receivable Manager", "Billing Coordinator", "Controller", "Office Manager",
          "AR Specialist", "Finance Manager", "Owner", "Credit Manager"]
BANKS = ["First Meridian Bank", "Lakeshore Federal Credit Union", "Pinnacle Community Bank",
         "Union Harbor Bank", "Redwood National Bank", "Crescent Savings Bank", "Atlas Trust Bank",
         "Prairie State Bank", "Bayview Commercial Bank", "Copper Valley Bank"]
MULE_FIRST_LAST = [(f, l) for f in FIRST for l in LAST]


def slug(text):
    return "".join(ch for ch in text.lower() if ch.isalnum())


def fake_routing(rng):
    return "99" + "".join(str(rng.randint(0, 9)) for _ in range(7))


def fake_account(rng):
    return "".join(str(rng.randint(0, 9)) for _ in range(rng.choice([9, 10, 11, 12])))


def make_contact(rng, domain, role="ar"):
    first, last = rng.choice(FIRST), rng.choice(LAST)
    style = rng.choice(["first.last", "flast", "first", "billing"])
    local = {"first.last": f"{first}.{last}", "flast": f"{first[0]}{last}", "first": first,
             "billing": rng.choice(["billing", "ar", "accounts", "invoices"])}[style].lower()
    phone = f"(555) {rng.randint(200, 989):03d}-{rng.randint(1000, 9999)}"  # 555 numbers are fictional
    return {"name": f"{first} {last}", "title": rng.choice(TITLES), "email": f"{local}@{domain}", "phone": phone}


def make_bank(rng, holder):
    return {"bank": rng.choice(BANKS), "routing": fake_routing(rng), "account": fake_account(rng),
            "holder": holder}


def build_world(seed=7, suppliers_per_buyer=40):
    rng = random.Random(seed)
    suppliers, used = [], set()
    for buyer in BUYERS:
        cats = BUYER_CATEGORIES[buyer["industry"]]
        n = 0
        while n < suppliers_per_buyer:
            cat = rng.choice(cats)
            a, b = CATEGORIES[cat]
            short = f"{rng.choice(a)} {rng.choice(b)}"
            if short in used:  # add a regional qualifier so names stay unique
                short = f"{rng.choice(REGIONS)} {short}"
                if short in used:
                    continue
            used.add(short)
            legal = f"{short} {rng.choice(SUFFIXES)}"
            tld = rng.choice(["com", "com", "com", "net", "co", "us"])
            domain = f"{slug(short)}.{tld}.example"
            contacts = [make_contact(rng, domain) for _ in range(rng.choice([1, 2, 2, 3]))]
            suppliers.append({
                "id": f"S{len(suppliers) + 1:04d}",
                "buyer_id": buyer["id"],
                "name": short,
                "legal_name": legal,
                "category": cat,
                "domain": domain,
                "contacts": contacts,
                "bank": make_bank(rng, legal),
                "typical_invoice": round(rng.lognormvariate(8.6, 0.9), -1),  # median about $5.4k
                "pays_monthly": rng.random() < 0.6,
            })
            n += 1
    return {"buyers": BUYERS, "suppliers": suppliers}


if __name__ == "__main__":
    import json
    w = build_world()
    print(len(w["suppliers"]), "suppliers")
    print(json.dumps(w["suppliers"][0], indent=2))

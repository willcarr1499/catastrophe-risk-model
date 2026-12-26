"""Area of each bond, from the headings Pioneer prints (sources in data/SOURCES.csv) and expected_loss/data/region_labels.csv."""
import re
GULF, NORTHEAST = "TX LA MS AL FL", "ME NH VT MA RI CT NY NJ PA DE MD"
# issuers whose labelled wind bonds all name one state, so every wind bond of the issuer gets it
STATE = {"Alamo Re": "TX", "Bluebonnet Re": "TX", "Armor Re": "FL", "Integrity Re": "FL", "Palm Re": "FL", "Winston Re": "FL", "Lightning Re": "FL",
         "Hestia Re": "FL", "Everglades Re": "FL", "Bayou Re": "LA", "Cape Lookout Re": "NC", "Blue Ridge Re": "NC", "Longleaf Pine Re": "NC"}
NAMES = {"FL": "Florida", "TX": "Texas", "LA": "Louisiana", "NC": "North Carolina"}
# bonds with a label of their own
OWN = {"First Coast Re III 2021-1 A": "FL", "First Coast Re IV 2023-1 A": "FL", "First Coast Re IV 2025-1 B": "FL", "Merna Re II 2024-2 A": "FL", "Merna Re II 2025-2 A": "TX",
       "Purple Re 2024-1 A": "FL", "Purple Re 2025-1 A": "FL", "Purple Re 2025-1 B": "FL", "Sanders Re III 2023-2 A": "FL", "Nature Coast Re 2023-1 A": "FL LA",
       "Mayflower Re 2024-1 A": "MA", "MetroCat Re 2023-1 A": "NY", "3264 Re 2024-1 A": NORTHEAST, "3264 Re 2024-1 B": GULF}
NATIONAL = """Aquila Re I 2024-1 A-1;Aquila Re I 2024-1 B-1;Baldwin Re 2023-1 A;Blue Halo Re 2022-1 A;Blue Halo Re 2022-1 B;Bonanza Re 2020-1 A;Bridge Street Re 2025-1 A;Caelus Re 2020-1 A-1
Easton Re 2020-1 A;Easton Re 2024-1 A;Finca Re 2025-1 A;Foundation Re 2023-1 A;Four Lakes Re 2022-1 A;Four Lakes Re 2023-1 A;Galileo Re 2023-1 A;Galileo Re 2023-1 B
Herbie Re 2024-2 B;Herbie Re 2024-2 C;High Point Re 2023-1 A;Hypatia Ltd. 2023-1 A;Merna Re II 2022-2 A;Merna Re II 2023-1 A;Merna Re II 2024-1 A;Merna Re II 2024-3 A;Merna Re II 2025-3 A
Mona Lisa Re 2021-1 A;Mona Lisa Re 2024-1 A;Mystic Re IV 2021-1 A;Mystic Re IV 2021-2 A;Mystic Re IV 2021-2 B;Residential Re 2019-II 2;Residential Re 2020-II 3;Residential Re 2020-II 4;Residential Re 2021-II 3
Sanders Re II 2020-1 A;Sanders Re II 2021-2 A;Sanders Re II 2024-3 A;Sanders Re II 2024-3 B;Sanders Re III 2022-1 A;Sanders Re III 2023-1 A;Sanders Re III 2024-1 A
Solomon Re 2023-1 A;Stabilitas Re 2023-1 A;Topanga Re 2021-1 A;Vista Re 2022-1 A""".replace("\n", ";").split(";")
NOT_US = ["Ursa Re 2025-1 F"]  # printed as Canada


def issuer(bond):
    return re.sub(r" (I|II|III|IV|V|VI)$", "", bond.split(" 20")[0])


def area(bond, hazard):
    """(area name, states, perils) or None when no public label names it."""
    if bond in NOT_US:
        return None
    if hazard == "E":
        return "Earthquake", "CA", "quake"
    if bond in NATIONAL:
        return "National", "US", "hurricane severe winter wildfire quake"
    s = OWN.get(bond) or (STATE.get(issuer(bond)) if hazard == "W" or bond == "Bluebonnet Re 2025-2 A" else None)
    return s and (NAMES.get(s, "Northeast" if s in (NORTHEAST, "MA", "NY") else "Gulf coast"), s, "hurricane")

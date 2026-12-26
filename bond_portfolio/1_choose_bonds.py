"""Pick the bonds whose area a public source confirms, with observed pay and the estimated expected loss."""
from pathlib import Path
import pandas as pd

HERE = Path(__file__).resolve().parent
SEC = HERE.parent / "expected_loss"
OCT_2025 = "SEC N-CSR, Pioneer ILS Interval Fund, October 31, 2025"
OCT_2024 = "SEC N-CSR, Pioneer CAT Bond Fund, October 31, 2024"
GULF, NORTHEAST = "TX LA MS AL FL", "ME NH VT MA RI CT NY NJ PA DE MD"
AREAS = {"Windstorm – Florida": ("Florida", "FL", "hurricane"), "Windstorm – Texas": ("Texas", "TX", "hurricane"),
         "Windstorm – Louisiana": ("Louisiana", "LA", "hurricane"), "Windstorm – North Carolina": ("North Carolina", "NC", "hurricane"),
         "Windstorm – Massachusetts": ("Northeast", "MA", "hurricane"), "Windstorm – U.S. Northeast": ("Northeast", NORTHEAST, "hurricane"),
         "Windstorm – U.S. Gulf": ("Gulf coast", GULF, "hurricane"),
         "Multiperil – U.S.": ("National", "US", "hurricane severe winter wildfire quake"), "Multiperil – U.S. & Canada": ("National", "US", "hurricane severe winter wildfire quake"),
         "Earthquakes – California": ("Earthquake", "CA", "quake"), "Earthquakes – U.S.": ("Earthquake", "CA", "quake")}
# same bond in the October 2024 filing: issuer and maturity match, rate in percent as printed there
OLDER = {"Torrey Pines Re 2024-1 A": ("Earthquakes – California", 6.00), "Acorn Re 2024-1 A": ("Earthquakes – U.S.", 3.10), "Logistics Re 2024-1 A": ("Earthquakes – U.S.", 6.00),
         "Aquila Re I 2024-1 A-1": ("Multiperil – U.S.", 5.50), "Aquila Re I 2024-1 B-1": ("Multiperil – U.S.", 9.00), "Baldwin Re 2023-1 A": ("Multiperil – U.S.", 4.50),
         "Mona Lisa Re 2024-1 A": ("Multiperil – U.S. & Canada", 9.75), "Purple Re 2024-1 A": ("Windstorm – Florida", 9.00), "Mayflower Re 2024-1 A": ("Windstorm – Massachusetts", 4.50),
         "Longleaf Pine Re 2024-1 A": ("Windstorm – North Carolina", 17.50), "3264 Re 2024-1 A": ("Windstorm – U.S. Northeast", 7.00), "Alamo Re 2024-1 A": ("Windstorm – Texas", 6.00)}

e = pd.read_csv(SEC / "results/expected_loss_from_pay.csv")
rate = pd.read_csv(SEC / "data/us_bonds_april_2026.csv").set_index("bond").rate_above_base_pct
r = pd.read_csv(SEC / "data/region_labels.csv").set_index("bond")
rows = []
for b in e.itertuples():
    why, label, weak = "", None, False
    if b.bond in OLDER:
        label, old = OLDER[b.bond]
        assert abs(old - rate[b.bond]) <= 1.2, b.bond
        source = OCT_2024
    elif b.bond in r.index:
        label, basis = r.region_label[b.bond], r.basis[b.bond]
        source = OCT_2025 if basis.startswith("same") else basis
        # the filing prints this one with its extended maturity (2032), same day, same rate
        weak = basis.startswith("weaker") and b.bond != "Cape Lookout Re 2025-1 A" or b.bond == "Bayou Re 2026-1 A"
        if b.bond == "Cape Lookout Re 2025-1 A":
            source = OCT_2025 + " (printed with its extended maturity)"
    if pd.to_datetime(b.maturity) < pd.Timestamp("2027-04-30"):
        why = "matures within a year"
    elif label is None:
        why = "no confirmed area"
    elif label not in AREAS:
        why = "area not named or not modelled: " + label
    elif b.bond.startswith("Everglades Re II 2024-1"):
        why = "being redeemed early"
    elif weak:
        why = "weaker label"
    a = AREAS.get(label, ("", "", ""))
    rows.append(dict(bond=b.bond, issuer=b.bond.split(" 20")[0].replace(" III", "").replace(" II", "").replace(" IV", "").replace(" I ", " "), area=a[0], states=a[1], perils=a[2],
                     maturity=b.maturity, pay=b.market_spread, expected_loss=b.expected_loss_pct, label=label, source=source if label else "", left_out=why))
t = pd.DataFrame(rows)
t["issuer"] = t.issuer.str.replace(r"^(Aquila Re) I$", r"\1", regex=True)
t.to_csv(HERE / "data/all_bonds.csv", index=False)
k = t[t.left_out == ""]
k.drop(columns="left_out").to_csv(HERE / "data/bonds.csv", index=False)
print(len(t), len(k)); print(t.left_out.value_counts()); print(k.groupby("area").agg(n=("bond", "size"), pay=("pay", "mean"), el=("expected_loss", "mean")))
print(k[["bond", "issuer", "area", "pay", "expected_loss"]].to_string())

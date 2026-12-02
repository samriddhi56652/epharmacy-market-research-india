"""Step 4: parse the Jan Aushadhi MRP list and the Kaggle A-Z branded medicines list into
comparable rows (price per tablet/capsule + a match key), and load them into BigQuery.

Match key = same salts AND same strengths AND same form (tablet / capsule / special tablet)
AND same release type (plain / modified-release). Built identically for both sides, so a
Jan Aushadhi generic is only ever compared with a brand that is the same medicine.

pharma_clean.prices_jan_aushadhi   one row per comparable Jan Aushadhi product
pharma_clean.prices_branded        one row per comparable, not-discontinued branded product

Writes data/clean/prices_jan_aushadhi.csv, data/clean/prices_branded.csv (git-ignored: large,
regenerable from the raw file) and data/clean/prices_exclusions.csv (why rows were left out).

Usage: python src/load_prices.py
"""
import os
import re
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "prices"
CLEAN = ROOT / "data" / "clean"

# Salt-form words dropped so "Metformin Hydrochloride" (Jan Aushadhi) = "Metformin" (Kaggle).
# Release type is matched separately, so e.g. metoprolol succinate ER never meets tartrate IR.
SALT_FORM_WORDS = {
    "hydrochloride", "hcl", "sodium", "potassium", "besilate", "besylate", "maleate", "succinate",
    "tartrate", "citrate", "phosphate", "sulphate", "sulfate", "mesylate", "mesilate", "fumarate",
    "bromide", "hydrobromide", "dihydrate", "monohydrate", "trihydrate", "hemihydrate", "oxalate",
    "calcium", "magnesium", "axetil", "stearate", "acetate", "malate", "valerate", "ip", "bp", "usp",
    "dihydrochloride", "hydrchloride", "tromethamine", "proxetil", "medoxomil", "ethanolate",
    # descriptive words, not part of the salt name
    "soft", "gelatin", "gastro", "resistance", "relase", "co", "trimoxazole",
}
# Word-level spellings (Jan Aushadhi typos and British/US variants -> the Kaggle spelling)
WORD_SYNONYMS = {
    "amoxicillin": "amoxycillin", "nimesulid": "nimesulide", "cefalexin": "cephalexin",
    "frusemide": "furosemide", "levothyroxine": "thyroxine", "clavulanate": "clavulanic acid",
    "acetaminophen": "paracetamol", "albuterol": "salbutamol", "torsemide": "torasemide",
    "aciclovir": "acyclovir", "glimipride": "glimepiride", "paroxetin": "paroxetine",
    "ofloxaxin": "ofloxacin", "vildaglipitin": "vildagliptin", "trihexiphenidyl": "trihexyphenidyl",
    "sulphamethoxazole": "sulfamethoxazole", "ethinylestradiol": "ethinyl estradiol",
    "dosulepine": "dosulepin", "dothiepin": "dosulepin",
}
# Whole-name spellings, applied after the word-level clean-up
SYNONYMS = {
    "glucosamine sulphate": "glucosamine", "di cloxacillin": "dicloxacillin",
    "acetylsalicylic acid aspirin": "aspirin", "acetylsalicylic acid": "aspirin",
}
PRAZOLES = ("pantoprazole", "rabeprazole", "omeprazole", "esomeprazole", "lansoprazole")
MODIFIED = (r"\b(sr|er|xr|xl|cr|pr|mr)\b|sustained|extended|prolonged|controlled|modified|"
            r"slow release")
DELAYED = r"gastro\W*resistant|enteric|\bec\b|\bdr\b|\bgr\b|delayed"
SPECIAL = (r"dispersible|\bdt\b|chewable|mouth dissolving|\bmd\b|effervescent|sublingual|"
           r"orally disintegrating|\bodt\b")
STRENGTH = re.compile(r"([a-z][a-z \-]*?)\s*(\d+(?:\.\d+)?)\s*(mg|mcg|g|iu)\b")


def norm_salt(name: str) -> str:
    name = name.lower().split(" or ")[0]          # "dosulepin (or dothiepin)" -> "dosulepin"
    words = [WORD_SYNONYMS.get(w, w) for w in re.sub(r"[^a-z]+", " ", name).split()]
    words = " ".join(words).split()               # a synonym can be two words
    words = list(dict.fromkeys(words))            # "dosulepin (dothiepin)" -> one "dosulepin"
    if "metoprolol" in words:
        # succinate (usually extended-release) and tartrate (plain) are different medicines;
        # Jan Aushadhi's plain "Metoprolol Tablets" is the tartrate
        return "metoprolol succinate" if "succinate" in words else "metoprolol tartrate"
    words = [w for w in words if w not in {"and", "with", "plus", "tablets", "tablet", "capsules",
                                           "capsule", "film", "coated", "uncoated"}]
    kept = [w for w in words if w not in SALT_FORM_WORDS] or words   # keep e.g. "calcium" alone
    salt = " ".join(kept)
    return SYNONYMS.get(salt, salt)


def strength_text(value: float, unit: str) -> str:
    if unit == "mcg":
        value, unit = value / 1000, "mg"
    elif unit == "g":
        value, unit = value * 1000, "mg"
    return f"{value:g}{unit}"


def make_key(pairs: list[tuple[str, str]]) -> str:
    return " + ".join(sorted(f"{s} {st}" for s, st in pairs))


def release_of(text: str, salts: list[str]) -> str:
    """plain / modified / delayed. Every PPI tablet is gastro-resistant, and brands rarely say
    so in the name, so for PPIs 'delayed' counts as their plain form."""
    if re.search(MODIFIED, text):
        return "modified"
    if re.search(DELAYED, text) and not any(s.startswith(PRAZOLES) for s in salts):
        return "delayed"
    return "plain"


def parse_jan_aushadhi() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(RAW / "jan_aushadhi_mrp_list.csv", dtype=str, encoding="utf-8-sig",
                     encoding_errors="replace", keep_default_na=False)
    rows, excluded = [], []
    for r in df.itertuples(index=False):
        name = r[2].replace("�", " ")
        text = name.lower()
        mrp = pd.to_numeric(r[4], errors="coerce")
        units = re.match(r"\s*(\d+)\s*'s", r[3])
        has_tab, has_cap = "tablet" in text, "capsule" in text
        reason = None
        if not (mrp > 0):
            reason = "MRP 0 or missing (price under process)"
        elif has_tab == has_cap:
            reason = "not a tablet or capsule"
        elif not units:
            reason = "pack size not a count of tablets"
        if reason is None:
            # drop an alternative name in brackets, e.g. "(Benzhexol Hydrochloride Tablets IP 2mg)"
            core = re.sub(r"\([^)]*tablets?[^)]*\)", " ", text)
            core = re.sub(MODIFIED + "|" + DELAYED + "|" + SPECIAL + r"|release", " ", core)
            core = re.sub(r"\b(i\.p|b\.p|u\.s\.p)\b\.?", " ", core)   # "I.P" = "IP" (pharmacopoeia)
            core = re.sub(r"[^a-z0-9. ]+", " ", core)
            core = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", core)          # stray dots; keep "0.5"
            pairs = [(norm_salt(n), strength_text(float(v), u)) for n, v, u in STRENGTH.findall(core)]
            leftover = STRENGTH.sub(" ", core)
            if not pairs or re.search(r"\d", leftover) or any(not s for s, _ in pairs):
                reason = "could not read salts and strengths"
            elif len(pairs) > 2:
                reason = "3+ salts (Kaggle lists at most 2)"
        if reason:
            excluded.append({"source": "jan_aushadhi", "reason": reason})
            continue
        salts = [s for s, _ in pairs]
        form = "capsule" if has_cap else ("special tablet" if re.search(SPECIAL, text) else "tablet")
        n = int(units.group(1))
        rows.append({
            "drug_code": r[1], "generic_name": name, "group_name": r[5], "unit_size": r[3],
            "units": n, "mrp": float(mrp), "price_per_unit": round(float(mrp) / n, 4),
            "form": form, "release": release_of(text, salts), "n_salts": len(pairs),
            "salt_key": make_key(pairs),
        })
    out = pd.DataFrame(rows)
    # the list spells some groups two ways ("Anti-Viral" / "Anti-viral"): use the commoner spelling
    spelling = out.groupby(out["group_name"].str.lower())["group_name"].agg(lambda s: s.mode().iloc[0])
    out["group_name"] = out["group_name"].str.lower().map(spelling)
    return out, pd.DataFrame(excluded)


def parse_comp(comp: str) -> tuple[str, str] | None:
    m = re.match(r"^\s*(.*?)\s*\(\s*(\d+(?:\.\d+)?)\s*(mg|mcg|g|iu)\s*\)\s*$", comp, flags=re.I)
    if not m:
        return None
    return norm_salt(m.group(1)), strength_text(float(m.group(2)), m.group(3).lower())


def parse_kaggle() -> tuple[pd.DataFrame, pd.DataFrame]:
    df = pd.read_csv(RAW / "kaggle_az_medicines.csv", dtype=str, keep_default_na=False)
    df.columns = ["id", "name", "price", "is_discontinued", "manufacturer", "type", "pack",
                  "comp1", "comp2"]
    rows, excluded = [], []
    for r in df.itertuples(index=False):
        price = pd.to_numeric(r.price, errors="coerce")
        pack = r.pack.lower()
        units = re.search(r"of (\d+) (tablet|capsule)", pack)
        reason = None
        if r.is_discontinued.upper() == "TRUE":
            reason = "discontinued"
        elif not (price > 0):
            reason = "price 0 or missing"
        elif not units:
            reason = "not a tablet or capsule"
        else:
            comps = [c for c in (r.comp1, r.comp2) if c.strip()]
            pairs = [parse_comp(c) for c in comps]
            # Kaggle keeps at most 2 salts: "Hifenac SP 100mg/325mg/15mg" lists only the first 2
            listed = re.search(r"\d[\d.]*\s*(?:mg|mcg|g|iu)?(?:\s*/\s*\d[\d.]*\s*(?:mg|mcg|g|iu)?)+", r.name.lower())
            n_in_name = len(re.findall(r"\d[\d.]*", listed.group(0))) if listed else 0
            if not pairs or any(p is None for p in pairs):
                reason = "could not read salts and strengths"
            elif n_in_name > len(pairs):
                reason = "name shows more salts than the composition (Kaggle keeps only 2)"
            elif (len(pairs) == 2 and re.search(r"\bsp\b", r.name.lower())
                  and not any("serratiopeptidase" in s for s, _ in pairs)):
                # "-SP" brands (Zerodol-SP, Molinac-SP) add serratiopeptidase as a 3rd salt
                reason = "SP brand: 3rd salt (serratiopeptidase) hidden by Kaggle's 2-salt limit"
            elif len(pairs) == 2 and re.search(r"\b(3d|trio|triple|tri)\b", r.name.lower()):
                # "Telvas 3D", "Glycomet Trio": triple combinations shown as 2 salts
                reason = "3D/Trio brand: 3rd salt hidden by Kaggle's 2-salt limit"
        if reason:
            excluded.append({"source": "kaggle", "reason": reason})
            continue
        text = f"{r.name} {pack}".lower()
        salts = [s for s, _ in pairs]
        form = ("capsule" if units.group(2) == "capsule"
                else "special tablet" if re.search(SPECIAL, text) else "tablet")
        n = int(units.group(1))
        rows.append({
            "id": int(r.id), "brand_name": r.name, "manufacturer": r.manufacturer, "pack": r.pack,
            "units": n, "price": float(price), "price_per_unit": round(float(price) / n, 4),
            "form": form, "release": release_of(text, salts), "n_salts": len(pairs),
            "salt_key": make_key(pairs),
        })
    return pd.DataFrame(rows), pd.DataFrame(excluded)


def main() -> None:
    ja, ja_x = parse_jan_aushadhi()
    br, br_x = parse_kaggle()
    CLEAN.mkdir(parents=True, exist_ok=True)
    ja.to_csv(CLEAN / "prices_jan_aushadhi.csv", index=False)
    br.to_csv(CLEAN / "prices_branded.csv", index=False)
    exclusions = (pd.concat([ja_x, br_x]).groupby(["source", "reason"]).size()
                  .rename("rows").reset_index())
    exclusions.to_csv(CLEAN / "prices_exclusions.csv", index=False)

    load_dotenv(ROOT / ".env")
    project, location = os.environ["GCP_PROJECT"], os.environ["BQ_LOCATION"]
    client = bigquery.Client(project=project, location=location)
    # CSV, not the default Parquet: Windows Application Control blocks pyarrow's Parquet DLL here (E6)
    config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE",
                                    source_format=bigquery.SourceFormat.CSV)
    for table, frame in [("prices_jan_aushadhi", ja), ("prices_branded", br)]:
        client.load_table_from_dataframe(frame, f"{project}.pharma_clean.{table}", job_config=config).result()
    counts = client.query(
        f"SELECT 'jan_aushadhi' AS source, COUNT(*) AS n FROM `{project}.pharma_clean.prices_jan_aushadhi` "
        f"UNION ALL SELECT 'kaggle', COUNT(*) FROM `{project}.pharma_clean.prices_branded`"
    ).to_dataframe(create_bqstorage_client=False).set_index("source")["n"]

    print(exclusions.to_string(index=False))
    ok = True
    for source, frame, x, raw_file in [("jan_aushadhi", ja, ja_x, "jan_aushadhi_mrp_list.csv"),
                                       ("kaggle", br, br_x, "kaggle_az_medicines.csv")]:
        raw_rows = len(pd.read_csv(RAW / raw_file, dtype=str, usecols=[0], encoding_errors="replace"))
        match = raw_rows == len(frame) + len(x) and counts[source] == len(frame)
        ok &= match
        print(f"{source}: raw {raw_rows} = kept {len(frame)} + excluded {len(x)} | BigQuery {counts[source]} "
              f"-> {'PASS' if match else 'FAIL'}")
    print("PASS: price rows reconcile" if ok else "FAIL: price rows do not reconcile")


if __name__ == "__main__":
    main()

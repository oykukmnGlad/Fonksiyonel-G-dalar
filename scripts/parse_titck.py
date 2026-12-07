import json
import re
import pandas as pd
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer, LTLine, LTRect, LTCurve

PDF_PATH = "ek.pdf"

def slugify(text: str) -> str:
    tr_map = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    text = text.translate(tr_map).lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text

def cluster_coords(coords, tol=3.5):
    s = sorted(coords)
    if not s:
        return []
    clusters = [[s[0]]]
    for c in s[1:]:
        if c - clusters[-1][-1] <= tol:
            clusters[-1].append(c)
        else:
            clusters.append([c])
    return [round(sum(cl) / len(cl), 1) for cl in clusters]

def parse_titck_pdf(pdf_path: str):
    raw_rows = []
    current_annex = "Ek-1"

    for p_idx, page_layout in enumerate(extract_pages(pdf_path)):
        page_num = p_idx + 1
        text_lines = []
        v_edges, h_edges = set(), set()

        def collect(container):
            for el in container:
                if hasattr(el, "__iter__") and not isinstance(el, LTTextContainer):
                    collect(el)
                elif isinstance(el, LTTextContainer):
                    for line in el:
                        txt = line.get_text().strip()
                        if txt:
                            text_lines.append((line.bbox, txt))
                elif isinstance(el, (LTLine, LTRect, LTCurve)):
                    x0, y0, x1, y1 = el.bbox
                    if abs(x1 - x0) < 3 and abs(y1 - y0) > 8:
                        v_edges.add(round((x0 + x1) / 2, 1))
                    if abs(y1 - y0) < 3 and abs(x1 - x0) > 15:
                        h_edges.add(round((y0 + y1) / 2, 1))

        collect(page_layout)
        full_txt = " ".join(t[1] for t in text_lines)

        if "Ek-2" in full_txt and "HASTALIK RİSKİNİN AZALTILMASINA" in full_txt:
            current_annex = "Ek-2"
        elif "Ek-3" in full_txt and "ÇOCUKLARIN GELİŞİMİ" in full_txt:
            current_annex = "Ek-3"
        elif "Ek-4" in full_txt and "BESLENME BEYANLARI" in full_txt:
            current_annex = "Ek-4"
        elif "Ek-5" in full_txt and "REFERANS ALIM MİKTARLARI" in full_txt:
            current_annex = "Ek-5"

        all_cols = cluster_coords(v_edges, tol=4.0)
        if current_annex == "Ek-1":
            main_cols = [c for c in all_cols if any(abs(c - r) < 12 for r in [49, 77, 170, 319, 595, 765])]
        elif current_annex in ("Ek-2", "Ek-3"):
            main_cols = [c for c in all_cols if any(abs(c - r) < 15 for r in [72, 100, 188, 398, 765])]
        else:
            continue

        rows = sorted(cluster_coords(h_edges, tol=3.0), reverse=True)
        if len(main_cols) >= 4 and len(rows) >= 2:
            for r_i in range(len(rows) - 1):
                y_top, y_bot = rows[r_i], rows[r_i + 1]
                if page_num == 23 and y_top < 430:
                    continue
                cells = []
                for c_i in range(len(main_cols) - 1):
                    xl, xr = main_cols[c_i], main_cols[c_i + 1]
                    cell_lines = [
                        (by1, bx0, txt)
                        for (bx0, by0, bx1, by1), txt in text_lines
                        if xl - 1 <= (bx0 + bx1) / 2 <= xr + 1 and y_bot - 0.5 <= (by0 + by1) / 2 <= y_top + 0.5
                    ]
                    cell_lines.sort(key=lambda it: (-round(it[0], 1), it[1]))
                    cells.append(" ".join(re.sub(r"\s+", " ", it[2]) for it in cell_lines).strip())
                if any(cells):
                    raw_rows.append({"annex": current_annex, "cells": cells})

    claims = []
    for r in raw_rows:
        cells = r["cells"]
        if any("Besin ögesi" in c or "Beyanı Koşulu" in c for c in cells):
            continue
        if cells[0].startswith("(") or (len(cells) > 1 and cells[1].startswith("(")):
            continue

        no_raw, ing_raw, claim_txt, cond_txt = cells[0], cells[1], cells[2], cells[3]
        rel_txt = cells[4] if len(cells) >= 5 else ""

        m = re.match(r"^(\d+\.)\s*(.+)$", ing_raw)
        if not no_raw and m:
            no_raw, ing_raw = m.group(1), m.group(2).strip()

        if not no_raw and claims:
            if ing_raw and ing_raw not in claims[-1]["ingredient"]:
                claims[-1]["ingredient"] = f"{claims[-1]['ingredient']} {ing_raw}".strip()
            if claim_txt:
                claims[-1]["claim_text"] = f"{claims[-1]['claim_text']} {claim_txt}".strip()
            if cond_txt:
                claims[-1]["condition"] = f"{claims[-1]['condition']} {cond_txt}".strip()
            if rel_txt:
                claims[-1]["health_relation"] = f"{claims[-1]['health_relation']} {rel_txt}".strip()
            continue

        claims.append({
            "annex": r["annex"],
            "item_no": int(no_raw.rstrip(".")),
            "ingredient": ing_raw,
            "claim_text": claim_txt,
            "condition": cond_txt,
            "health_relation": rel_txt
        })

    return claims

claims_data = parse_titck_pdf(PDF_PATH)

with open("titck_beyanlar.json", "w", encoding="utf-8") as f:
    json.dump(claims_data, f, ensure_ascii=False, indent=2)

df = pd.DataFrame(claims_data)
df.to_csv("titck_beyanlar.csv", index=False, encoding="utf-8-sig")

unique_ingredients = sorted(df["ingredient"].unique())
sql_lines = ["USE saglik_beyanlari;\n"]

for ing in unique_ingredients:
    esc_name = ing.replace("'", "''")
    slug = slugify(ing)[:240]
    sql_lines.append(
        f"INSERT IGNORE INTO ingredients (name, slug, regulatory_status) VALUES ('{esc_name}', '{slug}', 'APPROVED_CLAIM');"
    )

sql_lines.append("")
for row in claims_data:
    esc_ing = row["ingredient"].replace("'", "''")
    esc_claim = row["claim_text"].replace("'", "''")
    esc_cond = row["condition"].replace("'", "''")
    esc_rel = row["health_relation"].replace("'", "''")
    sql_lines.append(
        f"INSERT INTO official_claims (ingredient_id, annex, item_no, claim_text, condition_text, health_relation) "
        f"SELECT id, '{row['annex']}', {row['item_no']}, '{esc_claim}', '{esc_cond}', '{esc_rel}' "
        f"FROM ingredients WHERE name = '{esc_ing}';"
    )

with open("titck_seed.sql", "w", encoding="utf-8") as f:
    f.write("\n".join(sql_lines))

print(f"Tamamlandı! Toplam {len(claims_data)} beyan ve {len(unique_ingredients)} benzersiz bileşen dışa aktarıldı.")

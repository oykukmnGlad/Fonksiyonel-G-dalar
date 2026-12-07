import json
import time
import urllib.parse
import urllib.request

# TİTCK resmi beyanı olmayan, bilimsel literatürde sık araştırılan bileşenler
RESEARCH_INGREDIENTS = [
    {
        "name": "Ashwagandha (Withania somnifera)",
        "slug": "ashwagandha-withania-somnifera",
        "query_term": "Withania somnifera",
        "study_focus": "Stres yanıtı, kortizol düzeyi, uyku kalitesi ve fiziksel dayanıklılık",
        "evidence_level": "MODERATE",
        "summary": "Ayurvedik gelenekte adaptogen olarak sınıflandırılan, özellikle kortizol regülasyonu ve uyku kalitesi üzerine klinik çalışmaları bulunan bitkisel ekstre.",
        "mechanism": "HPA (hipotalamik-hipofiz-adrenal) eksenini modüle ederek stres yanıtını düzenlediği ve GABAerjik sinyalizasyonu desteklediği düşünülmektedir.",
        "safety_warnings": "TİTCK onaylı resmi sağlık beyanı bulunmamaktadır. Hamilelik, emzirme, otoimmün hastalıklar ve tiroit ilacı kullanımında hekime danışılmalıdır."
    },
    {
        "name": "Berberin",
        "slug": "berberin",
        "query_term": "Berberine",
        "study_focus": "Glukoz metabolizması, insülin duyarlılığı ve kan lipid profili",
        "evidence_level": "MODERATE",
        "summary": "Çeşitli bitkilerin kök ve kabuklarından elde edilen, karbonhidrat ve lipid metabolizması üzerindeki etkileri klinik çalışmalarda incelenen izokinolin alkaloidi.",
        "mechanism": "Hücresel enerji sensörü olan AMPK (AMP-aktifleştirilmiş protein kinaz) enzimini aktive ederek glukoz alımını ve lipid oksidasyonunu etkiler.",
        "safety_warnings": "TİTCK onaylı resmi sağlık beyanı bulunmamaktadır. Kan şekeri düşürücü ilaçlar ve CYP450 enzimleriyle metabolize olan ilaçlarla etkileşime girebilir."
    },
    {
        "name": "N-Asetil Sistein (NAC)",
        "slug": "n-asetil-sistein-nac",
        "query_term": "N-acetylcysteine",
        "study_focus": "Glutatyon sentezi, antioksidan kapasite ve solunum yolu mukolitik desteği",
        "evidence_level": "STRONG",
        "summary": "L-sistein amino asidinin asetillenmiş formu olup vücudun temel endojen antioksidanı olan glutatyonun öncüsüdür.",
        "mechanism": "Hücre içi sistein havuzunu artırarak glutatyon (GSH) biyosentezini hızlandırır ve serbest radikallerin nötralizasyonuna katılır.",
        "safety_warnings": "TİTCK onaylı resmi sağlık beyanı bulunmamaktadır. Nitrogliserin ve kan sulandırıcı ilaçlarla birlikte kullanımında dikkatli olunmalıdır."
    },
    {
        "name": "Kurkumin (Zerdeçal Ekstresi)",
        "slug": "kurkumin-zerdecal-ekstresi",
        "query_term": "Curcumin",
        "study_focus": "Enflamatuar belirteçler, eklem konforu ve oksidatif stres",
        "evidence_level": "MODERATE",
        "summary": "Zerdeçal (Curcuma longa) rizomundan elde edilen, düşük oral biyoyararlanımı nedeniyle genellikle piperin veya lipozomal formlarla incelenen polifenol.",
        "mechanism": "NF-κB sinyal yolağını ve COX-2 gibi pro-enflamatuar aracıları baskılayarak hücresel enflamasyon yanıtını modüle eder.",
        "safety_warnings": "TİTCK onaylı resmi sağlık beyanı bulunmamaktadır. Safra kesesi taşı veya antikoagülan (kan sulandırıcı) kullanımı varsa hekime danışılmalıdır."
    },
    {
        "name": "Koenzim Q10 (Ubikinol / Ubikinon)",
        "slug": "koenzim-q10",
        "query_term": "Coenzyme Q10",
        "study_focus": "Mitokondriyal enerji üretimi (ATP), kardiyovasküler destek ve statin ilişkili kas yorgunluğu",
        "evidence_level": "MODERATE",
        "summary": "Hücrelerin mitokondriyal elektron taşıma zincirinde görev alan, yağda çözünen endojen koenzim.",
        "mechanism": "Mitokondride ATP sentezinde elektron taşıyıcısı olarak görev yapar ve hücre membranlarını lipid peroksidasyonuna karşı korur.",
        "safety_warnings": "TİTCK onaylı resmi sağlık beyanı bulunmamaktadır. Kan sulandırıcı (varfarin) ve tansiyon ilaçlarıyla etkileşim gösterebilir."
    },
    {
        "name": "L-Teanin",
        "slug": "l-teanin",
        "query_term": "L-theanine",
        "study_focus": "Zihinsel odaklanma, alfa beyin dalgaları ve stres algısı",
        "evidence_level": "LIMITED",
        "summary": "Yeşil çay yapraklarında doğal olarak bulunan, sedasyon yaratmadan rahatlama ve odaklanma üzerindeki etkileri incelenen amino asit.",
        "mechanism": "Kan-beyin bariyerini geçerek glutamat reseptörlerini modüle eder, GABA ve dopamin düzeylerini etkileyerek alfa dalga aktivitesini artırır.",
        "safety_warnings": "TİTCK onaylı resmi sağlık beyanı bulunmamaktadır. Tansiyon düşürücü ilaçlarla birlikte kullanımında hekim görüşü alınmalıdır."
    }
]

def fetch_pubmed_studies(term: str, max_results: int = 3):
    query = f"({term}[Title/Abstract]) AND (Clinical Trial[Publication Type] OR Meta-Analysis[Publication Type])"
    encoded_q = urllib.parse.quote(query)
    search_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=pubmed&term={encoded_q}&retmax={max_results}&sort=relevance&retmode=json"
    
    with urllib.request.urlopen(search_url, timeout=15) as resp:
        search_data = json.loads(resp.read().decode("utf-8"))
        
    id_list = search_data.get("esearchresult", {}).get("idlist", [])
    if not id_list:
        return []
        
    ids_str = ",".join(id_list)
    summary_url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi?db=pubmed&id={ids_str}&retmode=json"
    time.sleep(0.4)
    
    with urllib.request.urlopen(summary_url, timeout=15) as resp:
        sum_data = json.loads(resp.read().decode("utf-8"))
        
    studies = []
    result_map = sum_data.get("result", {})
    for pmid in id_list:
        item = result_map.get(pmid, {})
        if not item:
            continue
        title = item.get("title", "").strip()
        pubdate = item.get("pubdate", "")
        source = item.get("source", "")
        studies.append({
            "pmid": pmid,
            "title": title,
            "journal": source,
            "pubdate": pubdate,
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
        })
    return studies

output_records = []
sql_lines = ["USE saglik_beyanlari;\n"]

for ing in RESEARCH_INGREDIENTS:
    print(f"PubMed taranıyor: {ing['name']}...")
    studies = fetch_pubmed_studies(ing["query_term"], max_results=3)
    ing_record = {**ing, "pubmed_studies": studies}
    output_records.append(ing_record)
    
    esc_name = ing["name"].replace("'", "''")
    esc_sum = ing["summary"].replace("'", "''")
    esc_mech = ing["mechanism"].replace("'", "''")
    esc_warn = ing["safety_warnings"].replace("'", "''")
    
    sql_lines.append(
        f"INSERT IGNORE INTO ingredients (name, slug, regulatory_status, summary, mechanism, safety_warnings) "
        f"VALUES ('{esc_name}', '{ing['slug']}', 'UNDER_RESEARCH', '{esc_sum}', '{esc_mech}', '{esc_warn}');"
    )
    
    for st in studies:
        esc_focus = ing["study_focus"].replace("'", "''")
        esc_note = f"{st['title']} ({st['journal']}, {st['pubdate']})".replace("'", "''")
        esc_ref = st["url"].replace("'", "''")
        sql_lines.append(
            f"INSERT INTO research_summaries (ingredient_id, study_focus, evidence_level, clinical_notes, pubmed_reference) "
            f"SELECT id, '{esc_focus}', '{ing['evidence_level']}', '{esc_note}', '{esc_ref}' "
            f"FROM ingredients WHERE slug = '{ing['slug']}';"
        )
    sql_lines.append("")

with open("arastirma_bilesenleri.json", "w", encoding="utf-8") as f:
    json.dump(output_records, f, ensure_ascii=False, indent=2)

with open("research_seed.sql", "w", encoding="utf-8") as f:
    f.write("\n".join(sql_lines))

print(f"Tamamlandı! {len(output_records)} araştırma bileşeni ve PubMed klinik çalışmaları kaydedildi.")

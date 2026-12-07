from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
import mysql.connector
from typing import Optional

app = FastAPI(title="Sağlık Beyanları & Bileşen Rehberi API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    return mysql.connector.connect(
        host="127.0.0.1",
        user="root",
        password="123456",
        database="saglik_beyanlari",
        charset="utf8mb4"
    )

@app.get("/")
def root():
    return {"status": "ok", "message": "Sağlık Beyanları API çalışıyor"}

@app.get("/api/ingredients")
def list_ingredients(
    q: Optional[str] = Query(None, description="Bileşen veya beyan arama terimi"),
    status: Optional[str] = Query(None, description="APPROVED_CLAIM veya UNDER_RESEARCH")
):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    sql = """
        SELECT DISTINCT i.id, i.name, i.slug, i.regulatory_status, i.summary,
               (SELECT COUNT(*) FROM official_claims oc WHERE oc.ingredient_id = i.id) AS claim_count,
               (SELECT COUNT(*) FROM research_summaries rs WHERE rs.ingredient_id = i.id) AS research_count
        FROM ingredients i
        LEFT JOIN official_claims oc ON oc.ingredient_id = i.id
        WHERE 1=1
    """
    params = []

    if status in ("APPROVED_CLAIM", "UNDER_RESEARCH"):
        sql += " AND i.regulatory_status = %s"
        params.append(status)

    if q and q.strip():
        like_q = f"%{q.strip()}%"
        sql += " AND (i.name LIKE %s OR i.summary LIKE %s OR oc.claim_text LIKE %s OR oc.health_relation LIKE %s)"
        params.extend([like_q, like_q, like_q, like_q])

    sql += " ORDER BY i.name ASC"
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return {"count": len(rows), "items": rows}

@app.get("/api/ingredients/{ingredient_id}")
def get_ingredient_detail(ingredient_id: int):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM ingredients WHERE id = %s", (ingredient_id,))
    ingredient = cursor.fetchone()
    if not ingredient:
        cursor.close()
        conn.close()
        raise HTTPException(status_code=404, detail="Bileşen bulunamadı")

    cursor.execute(
        "SELECT id, annex, item_no, claim_text, condition_text, health_relation FROM official_claims WHERE ingredient_id = %s ORDER BY annex, item_no",
        (ingredient_id,)
    )
    ingredient["official_claims"] = cursor.fetchall()

    cursor.execute(
        "SELECT id, study_focus, evidence_level, clinical_notes, pubmed_reference FROM research_summaries WHERE ingredient_id = %s",
        (ingredient_id,)
    )
    ingredient["research_summaries"] = cursor.fetchall()

    cursor.close()
    conn.close()
    return ingredient

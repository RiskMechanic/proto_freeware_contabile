
import sqlite3
def save_records(records):
    conn = sqlite3.connect("database/db.sqlite")
    cur = conn.cursor()
    for r in records:
        cur.execute("""
        INSERT INTO scritture (data, conto, segno, importo)
        VALUES (?, ?, ?, ?)
        """, (r["data"], r["conto"], r["tipo"], r["importo"]))
    conn.commit()
    conn.close()

def get_conti_with_variants():
    conn = sqlite3.connect("database/db.sqlite")
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT conto FROM scritture")
    conti = [row[0] for row in cur.fetchall()]
    conn.close()

    suggestions = []
    for c in conti:
        suggestions.append(f"{c} dare")
        suggestions.append(f"{c} avere")
    return suggestions

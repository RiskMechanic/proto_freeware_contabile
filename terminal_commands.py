# terminal_commands.py
import sqlite3

DB_PATH = "database/db.sqlite"

def crea_conto(nome: str) -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO conti (nome) VALUES (?)", (nome,))
        conn.commit()
        return f"Conto '{nome}' creato."
    except sqlite3.IntegrityError:
        return f"Conto '{nome}' già esistente."
    finally:
        conn.close()

def lista_conti() -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT nome FROM conti ORDER BY nome")
    conti = [row[0] for row in cur.fetchall()]
    conn.close()
    return "Conti:\n" + "\n".join(conti) if conti else "Nessun conto definito."

def visualizza_saldo(conto: str) -> str:
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT saldo FROM saldi WHERE conto=?", (conto,))
    row = cur.fetchone()
    conn.close()
    if row:
        return f"Saldo {conto}: {row[0]}"
    else:
        return f"Conto '{conto}' non trovato."

def help_commands() -> str:
    return (
        "Comandi disponibili:\n"
        "- crea conto <nome>\n"
        "- lista conti\n"
        "- visualizza saldo conto <nome>\n"
    )

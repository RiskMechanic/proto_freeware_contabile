import sys
import sqlite3
import os
from PyQt5.QtWidgets import QApplication
from frontend.editor import Editor

def init_db():
    if not os.path.exists("database"):
        os.makedirs("database")
    conn = sqlite3.connect("database/db.sqlite")
    cur = conn.cursor()

    # Movimenti
    cur.execute("""
    CREATE TABLE IF NOT EXISTS scritture (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        data TEXT NOT NULL,
        conto TEXT NOT NULL,
        segno TEXT CHECK(segno IN ('dare','avere')),
        importo REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Audit trail
    cur.execute("""
    CREATE TABLE IF NOT EXISTS audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action TEXT NOT NULL,
        table_name TEXT NOT NULL,
        record_id INTEGER,
        data_snapshot TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Saldi
    cur.execute("""
    CREATE TABLE IF NOT EXISTS saldi (
        conto TEXT PRIMARY KEY,
        saldo REAL NOT NULL DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Trigger audit
    cur.execute("""
    CREATE TRIGGER IF NOT EXISTS log_insert_scritture
    AFTER INSERT ON scritture
    BEGIN
        INSERT INTO audit_log (action, table_name, record_id, data_snapshot)
        VALUES (
            'INSERT',
            'scritture',
            NEW.id,
            json_object('data', NEW.data, 'conto', NEW.conto, 'segno', NEW.segno, 'importo', NEW.importo)
        );
    END;
    """)

    # Trigger saldi
    cur.execute("""
    CREATE TRIGGER IF NOT EXISTS update_saldo_after_insert
    AFTER INSERT ON scritture
    BEGIN
        INSERT INTO saldi (conto, saldo)
        VALUES (NEW.conto,
            CASE WHEN NEW.segno='dare' THEN NEW.importo ELSE -NEW.importo END
        )
        ON CONFLICT(conto) DO UPDATE SET
            saldo = saldo + CASE WHEN NEW.segno='dare' THEN NEW.importo ELSE -NEW.importo END,
            updated_at = CURRENT_TIMESTAMP;
    END;
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS conti (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nome TEXT UNIQUE NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    conn.commit()
    conn.close()

def main():
    init_db()
    app = QApplication(sys.argv)
    editor = Editor()
    editor.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

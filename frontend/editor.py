import sys
import datetime
import re
import locale
locale.setlocale(locale.LC_ALL, "it_IT.UTF-8")
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QTextEdit, QApplication, QSpacerItem, QSizePolicy, QCompleter, QTableWidget, QTableWidgetItem, QLabel
, QSplitter, QGridLayout, QHeaderView)
from PyQt5.QtGui import QFont, QColor, QPalette, QTextCursor
from PyQt5.QtCore import Qt, pyqtSignal
from db import get_conti_with_variants
from terminal_commands import crea_conto, lista_conti, visualizza_saldo, help_commands

class CompleterTextEdit(QTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.completer = None

    def setCompleter(self, completer: QCompleter):
        if self.completer:
            self.completer.disconnect()
        self.completer = completer
        self.completer.setWidget(self)
        self.completer.activated.connect(self.insertCompletion)

    def insertCompletion(self, completion):
        cursor = self.textCursor()
        cursor.select(cursor.WordUnderCursor)
        cursor.insertText(completion)
        self.setTextCursor(cursor)

    def keyPressEvent(self, e):
        # Se il popup del completer è visibile, gestisci i tasti speciali
        if self.completer and self.completer.popup().isVisible():
            if e.key() in (Qt.Key_Enter, Qt.Key_Return, Qt.Key_Escape,
                        Qt.Key_Tab, Qt.Key_Backtab):
                e.ignore()
                return
        # Shortcut Cmd/Ctrl+Invio → nuovo evento
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            mods = e.modifiers()
            if (mods & Qt.MetaModifier) or (mods & Qt.ControlModifier):
                parent = self.parent()
                if parent and hasattr(parent, "_create_next_event"):
                    clean_text = self.toPlainText().strip()
                    if clean_text and parent.is_valid_entry(clean_text):
                        parent._create_next_event()
                return
        # comportamento normale
        super().keyPressEvent(e)

        # attiva il completer
        if not self.completer:
            return
        prefix = self.textUnderCursor()
        if len(prefix) < 1:
            self.completer.popup().hide()
            return
        self.completer.setCompletionPrefix(prefix)
        rect = self.cursorRect()
        rect.setWidth(self.completer.popup().sizeHintForColumn(0)
                    + self.completer.popup().verticalScrollBar().sizeHint().width())
        self.completer.complete(rect)


    def textUnderCursor(self):
        cursor = self.textCursor()
        cursor.select(cursor.WordUnderCursor)
        return cursor.selectedText()

class CustomTextEdit(QTextEdit):
    # Segnale per chiedere la creazione di un nuovo riquadro evento
    requestNewEvent = pyqtSignal()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            mods = e.modifiers()

            # Cmd (Meta) o Ctrl + Invio → nuovo riquadro evento
            if (mods & Qt.MetaModifier) or (mods & Qt.ControlModifier):
                clean_text = self.toPlainText().replace("\t", " ").strip()
                if self.parent() and hasattr(self.parent(), "is_valid_entry"):
                    if self.parent().is_valid_entry(clean_text):
                       e.accept()
                       self.requestNewEvent.emit()
                    else:
                        e.accept()  # blocca, non crea nuovo riquadro
                return

            # Invio normale → blocca se la riga corrente è vuota
            cursor = self.textCursor()
            cursor.select(QTextCursor.LineUnderCursor)
            current_line = cursor.selectedText()
            if not current_line.strip():
                e.accept()  # non inserire il newline
                return

        # default behavior
        super().keyPressEvent(e)

class TerminalWidget(QWidget):    
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout()
        layout.setSpacing(2)
        layout.setContentsMargins(4, 4, 4, 4)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setMinimumHeight(60)
        self.output.setMaximumHeight(120)

        self.output.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self.input = QLineEdit()
        self.input.setPlaceholderText("Digita comando...")
        self.input.returnPressed.connect(self.execute_command)

        layout.addWidget(self.output)
        layout.addWidget(self.input)
        self.setLayout(layout)

    def execute_command(self):
        cmd = self.input.text().strip()
        self.input.clear()
        result = self.run_command(cmd)
        self.output.append(f"> {cmd}\n{result}\n")
        
        #se il comando era "crea conto", aggiorna i completer
        if cmd.startswith("crea conto") and self.parent() and hasattr(self.parent(), "refresh_completers"):
            self.parent().refresh_completers()

    
    def run_command(self, cmd: str) -> str:
        if cmd.startswith("crea conto"):
            nome = cmd.replace("crea conto", "").strip()
            return crea_conto(nome)
        elif cmd == "lista conti":
            return lista_conti()
        elif cmd.startswith("visualizza saldo conto"):
            nome = cmd.replace("visualizza saldo conto", "").strip()
            return visualizza_saldo(nome)
        elif cmd == "help":
            return help_commands()
        else:
            return "Comando non riconosciuto. Digita 'help' per la lista."

class EventoWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.parent_editor = parent

        row_layout = QHBoxLayout()
        row_layout.setAlignment(Qt.AlignTop)

        font = QFont()
        font.setStyleHint(QFont.Monospace)
        font.setPointSize(12)

        # Blocco data
        self.date_block = QLineEdit()
        self.date_block.setPlaceholderText("gg/mm/aa")
        self.date_block.setAlignment(Qt.AlignCenter)
        self.date_block.setFont(font)
        fm = self.date_block.fontMetrics()
        self.date_block.setFixedWidth(fm.width("00/00/00") + 20)
        initial_height = fm.lineSpacing() + 12
        self.date_block.setFixedHeight(initial_height)
        self.date_block.installEventFilter(self)  # per gestione Tab/validazione
        row_layout.addWidget(self.date_block, alignment=Qt.AlignTop)

        # Blocco scrittura (custom)
        self.text_block = CompleterTextEdit()
        self.text_block.setFont(font)
        self.text_block.setPlaceholderText("Scrivi qui conto/descrizione/importo...")
        self.text_block.setLineWrapMode(QTextEdit.NoWrap)
        self.text_block.setFixedHeight(initial_height)
        self.text_block.textChanged.connect(self.adjust_height)
        # connessione: quando chiede nuovo evento, lo crea nel parent e mette focus sulla nuova data
        suggestions = get_conti_with_variants()
        self.completer = QCompleter(suggestions)
        self.completer.setCaseSensitivity(False)
        self.text_block.setCompleter(self.completer)

        row_layout.addWidget(self.text_block, alignment=Qt.AlignTop)
        self.setLayout(row_layout)

    def _create_next_event(self):
        # 1. Esporta i record dal widget corrente
        records = self.to_records()
        if records:
            from db import save_records   # importa la funzione di salvataggio
            save_records(records)
            for r in records:
                if self.parent_editor and hasattr(self.parent_editor, "mastrini_panel"):
                    self.parent_editor.mastrini_panel.add_entry(r["conto"], r["tipo"], r["importo"])


        # 2. Blocca i campi (non modificabili)
        self.date_block.setReadOnly(True)
        self.text_block.setReadOnly(True)

        # 3. Crea il nuovo evento
        if self.parent_editor:
            layout = self.parent_editor.editor_layout
            current_index = layout.indexOf(self)
            new_event = EventoWidget(self.parent_editor)
            layout.insertWidget(current_index + 1, new_event)
            from db import get_conti_with_variants
            suggestions = get_conti_with_variants()
            completer = QCompleter(suggestions)
            completer.setCaseSensitivity(False)
            new_event.text_block.setCompleter(completer)
            new_event.date_block.setFocus()


    def adjust_height(self):
        """Adatta l'altezza del blocco scrittura al numero di righe."""
        doc = self.text_block.document()
        line_count = doc.blockCount()
        fm = self.text_block.fontMetrics()
        new_height = line_count * (fm.lineSpacing() + 4) + 10
        self.text_block.setFixedHeight(new_height)

        # Mantieni la stessa altezza iniziale per il blocco data (non cresce)
        fm_date = self.date_block.fontMetrics()
        self.date_block.setFixedHeight(fm_date.lineSpacing() + 12)

    def eventFilter(self, source, event):
        # controllo Tab sulla data (validazione e feedback)
        if source is self.date_block and event.type() == event.KeyPress:
            if event.key() == Qt.Key_Tab:
                if not self.is_valid_date(self.date_block.text()):
                    palette = self.date_block.palette()
                    palette.setColor(QPalette.Base, QApplication.palette().color(QPalette.AlternateBase))
                    palette.setColor(QPalette.Text, QApplication.palette().color(QPalette.Text))
                    self.date_block.setPalette(palette)
                    return True  # blocca Tab se data invalida
                else:
                    # feedback: bold e reset colore
                    font = self.date_block.font()
                    font.setBold(True)
                    self.date_block.setFont(font)
                    self.date_block.setPalette(QApplication.palette())
                    return False  # consenti Tab
        return super().eventFilter(source, event)

    def is_valid_date(self, text: str) -> bool:
        """Controlla che la data sia nel formato gg/mm/aa, reale e <= oggi."""
        try:
            if len(text) != 8 or text[2] != "/" or text[5] != "/":
                return False
            g, m, a = text.split("/")
            gi, me, an = int(g), int(m), int(a)
            if not (1 <= gi <= 31 and 1 <= me <= 12 and 0 <= an <= 99):
                return False
            year = 2000 + an
            date_obj = datetime.date(year, me, gi)
            today = datetime.date.today()
            return date_obj <= today
        except Exception:
            return False

    def is_valid_entry(self, text: str) -> bool:
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        if not lines:
            return False

        for line in lines:
            # normalizza tab in spazi
            clean = line.replace("\t", " ").strip()

            # regex: conto (può avere spazi), dare/avere, numero
            m = re.match(r"^(?P<conto>.+?)\s+(?P<tipo>dare|avere)\s+(?P<numero>\d{1,3}(?:\.\d{3})*,\d{2}|\d+)$", clean, re.IGNORECASE)
            if not m:
                return False

            conto = m.group("conto").strip()
            tipo = m.group("tipo").lower()
            numero = m.group("numero")

            if not conto:
                return False
            if tipo not in ("dare", "avere"):
                return False
            # numero già validato dalla regex
        return True
    
    def to_records(self):
        records = []
        if not self.is_valid_date(self.date_block.text()):
            return records

        # converte la data in formato ISO
        g, m, a = self.date_block.text().split("/")
        year = 2000 + int(a)
        date_obj = datetime.date(year, int(m), int(g))

        # prendi ogni riga del blocco testo
        lines = [l.strip() for l in self.text_block.toPlainText().splitlines() if l.strip()]
        for line in lines:
            clean = line.replace("\t", " ").strip()
            m = re.match(r"^(?P<conto>.+?)\s+(?P<segno>dare|avere)\s+(?P<importo>\d{1,3}(?:\.\d{3})*,\d{2}|\d+)$", clean, re.IGNORECASE)
            if m:
                conto = m.group("conto").strip()
                segno = m.group("segno").lower()
                numero = m.group("importo").replace(".", "").replace(",", ".")
                records.append({
                    "data": date_obj.isoformat(),
                    "conto": conto,
                    "tipo": segno,
                    "importo": float(numero)
                })
        return records

class MastrinoWidget(QWidget):
    def __init__(self, conto: str, parent=None):
        super().__init__(parent)
        self.conto=conto
        self.saldo = 0.0

        layout = QVBoxLayout()
        self.label = QLabel(conto)
        self.label.setStyleSheet("font-weight: bold; font-size: 12px;")
        layout.addWidget(self.label)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Dare", "Avere"])
        self.table.verticalHeader().setVisible(False)

        header = self.table.horizontalHeader()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.Stretch)

        self.table.setStyleSheet("""
            QTableWidget {
                gridline-color: black;
                border: 1px solid black;
                font-family: Courier New;
            }
        """)
        
        layout.addWidget(self.table)

        self.saldo_label = QLabel("Saldo: 0,00")
        self.saldo_label.setAlignment(Qt.AlignCenter)
        self.saldo_label.setStyleSheet("font-weight: bold; padding-top: 4px; font-size: 11px;")
        layout.addWidget(self.saldo_label)

        self.setLayout(layout)
        self.setMinimumWidth(300)
        self.setMaximumWidth(500)

    def add_entry(self, tipo: str, importo: float):
        row = self.table.rowCount()
        self.table.insertRow(row)
        formatted = locale.format_string("%.2f", importo, grouping=True)
        item = QTableWidgetItem(formatted)
        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if tipo == "dare":
            self.table.setItem(row, 0, item)
            self.saldo += importo
        else:
            self.table.setItem(row, 1, item)
            self.saldo -= importo
        
        saldo_formatted = locale.format_string("%.2f", self.saldo, grouping=True)
        self.saldo_label.setText(f"Saldo: {saldo_formatted}")

class MastriniPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._mastrini = {} 
        self.editor = parent  
        self.tot_dare = 0.0
        self.tot_avere = 0.0
        self.layout = QVBoxLayout()
        self.layout.setSpacing(6)
        self.layout.setContentsMargins(8, 8, 8, 8)
        self.setLayout(self.layout)
        self.placeholder = QLabel("Nessun mastrino attivo")
        self.placeholder.setStyleSheet("""
            QLabel {
                color: #666;
                font-style: italic;
                padding: 4px 6px;
            }
        """)
        self.layout.addWidget(self.placeholder, alignment=Qt.AlignTop)
        
        self.setMinimumWidth(300)
        self.setMaximumWidth(500)
        self.layout.addWidget(self.placeholder)
        self.setStyleSheet("border: 1px solid black;")


    def ensure_mastrino(self, conto: str) -> MastrinoWidget:
        if conto not in self._mastrini:
            if self.placeholder is not None:
                self.layout.removeWidget(self.placeholder)
                self.placeholder.deleteLater()
                self.placeholder = None
            w = MastrinoWidget(conto, self)
            self._mastrini[conto] = w
            self.layout.addWidget(w)
        return self._mastrini[conto]

    def add_entry(self, conto: str, tipo: str, importo: float):
        m = self.ensure_mastrino(conto)
        m.add_entry(tipo, importo)
        if self.editor and hasattr(self.editor, "add_entry_global"):
            self.editor.add_entry_global(tipo, importo)


    

class Editor(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ContaIDE - Riquadri evento")
        self.resize(1000, 600)

        # layout verticale principale
        self.main_layout = QVBoxLayout()
        self.setLayout(self.main_layout)

        # splitter orizzontale per editor + mastrini
        splitter = QSplitter(Qt.Horizontal)


        # contenitore editor
        editor_container = QWidget()
        self.editor_layout = QVBoxLayout()
        editor_container.setLayout(self.editor_layout)
        editor_container.setMinimumWidth(500)
        editor_container.setMaximumWidth(700)
        self.add_evento()
        self.editor_layout.addItem(QSpacerItem(0, 0, QSizePolicy.Minimum, QSizePolicy.Expanding))                         
        splitter.addWidget(editor_container)
        
        # mastrini
        self.mastrini_panel = MastriniPanel(self)
        self.mastrini_panel.setMinimumWidth(300)
        self.mastrini_panel.setMaximumWidth(500)
        self.mastrini_panel.setStyleSheet("Border: 1px solid black;")
        splitter.addWidget(self.mastrini_panel)

        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        self.main_layout.addWidget(splitter)

        # riquadro mismatch fisso
        mismatch_layout = QHBoxLayout()
        mismatch_layout.setContentsMargins(0, 0, 8, 0)
        mismatch_layout.setSpacing(0)
        mismatch_layout.setAlignment(Qt.AlignRight)

        self.mismatch_label = QLabel("Dare = Avere (0)")
        self.mismatch_label.setStyleSheet("color: black; font-size: 10px;")
        self.mismatch_label.setFixedSize(220, 20)

        mismatch_layout.addWidget(self.mismatch_label)

        self.main_layout.addLayout(mismatch_layout)

        # terminale in basso
        self.terminal = TerminalWidget(self)
        self.terminal.setMinimumHeight(120)
        self.terminal.setMaximumHeight(160)
        self.terminal.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.main_layout.addWidget(self.terminal)

        # totali globali
        self.tot_dare = 0.0
        self.tot_avere = 0.0

    
    def update_mismatch(self):
        if self.tot_dare == 0 and self.tot_avere == 0:
            # nessun mastrino → mismatch 0 in nero
            self.mismatch_label.setText("Dare = Avere (0)")
            self.mismatch_label.setStyleSheet("color: black; font-size: 10px;")
        elif round(self.tot_dare - self.tot_avere, 2) == 0:
            # mastrini presenti ma bilanciati
            dare_fmt = locale.format_string("%.2f", self.tot_dare, grouping=True)
            self.mismatch_label.setText(f"Dare = Avere ({dare_fmt})")
            self.mismatch_label.setStyleSheet("color: black; font-size: 10px;")
        else:
            # mismatch → rosso
            dare_fmt = locale.format_string("%.2f", self.tot_dare, grouping=True)
            avere_fmt = locale.format_string("%.2f", self.tot_avere, grouping=True)
            self.mismatch_label.setText(f"Mismatch: Dare {dare_fmt} ≠ Avere {avere_fmt}")
            self.mismatch_label.setStyleSheet("color: red; font-size: 10px;")

    def add_entry_global(self, tipo: str, importo: float):
        if tipo == "dare":
            self.tot_dare += importo
        else:
            self.tot_avere += importo
        self.update_mismatch()


    def add_evento(self):
        evento = EventoWidget(self)
        # Inserisci nel layout editor, prima dello spacer
        self.editor_layout.insertWidget(self.editor_layout.count() - 1, evento)
        return evento


    def refresh_completers(self):
        from db import get_conti_with_variants
        suggestions = get_conti_with_variants()
        for i in range(self.editor_layout.count() - 1):  # escludi lo spacer
            item = self.editor_layout.itemAt(i)
            widget = item.widget()
            if isinstance(widget, EventoWidget):
                completer = QCompleter(suggestions)
                completer.setCaseSensitivity(False)
                widget.text_block.setCompleter(completer)

    def export_all(self):
        all_records = []
        for i in range(self.editor_layout.count() - 1):  # escludi lo spacer
            widget = self.editor_layout.itemAt(i).widget()
            if isinstance(widget, EventoWidget):
                all_records.extend(widget.to_records())
        return all_records



if __name__ == "__main__":
    app = QApplication(sys.argv)
    editor = Editor()
    editor.show()
    sys.exit(app.exec_())

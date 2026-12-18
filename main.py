"""Desktop application for Fahrrad Koch GmbH."""
import sqlite3
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import (
    QApplication, QAbstractItemView, QComboBox, QDialog, QTextBrowser, QFormLayout, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox,
    QStackedWidget, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

from database import Database, money

SECTIONS = {
    "customers": ("Kunden", "Kunde", ("Vorname", "Nachname", "Anschrift", "E-Mail", "Telefon")),
    "orders": ("Bestellungen", "Bestellung", ("Datum", "Kunde", "Gesamtpreis")),
    "products": ("Artikel", "Artikel", ("Bezeichnung", "Beschreibung", "Einzelpreis", "Lagerbestand")),
}


def button(layout, text, action):
    widget = QPushButton(text)
    widget.clicked.connect(action)
    layout.addWidget(widget)
    return widget


def make_table(headers):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    table.verticalHeader().hide()
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    return table


def fill_table(table, rows):
    table.setRowCount(len(rows))
    for index, row in enumerate(rows):
        for column, value in enumerate(row):
            table.setItem(index, column, QTableWidgetItem(str(value)))


def show_error(parent, error):
    if isinstance(error, sqlite3.IntegrityError):
        message = "Der Eintrag gehört zu einer Bestellung oder ein gewählter Eintrag fehlt."
    elif isinstance(error, sqlite3.Error):
        message = "Die Datenbank ist belegt oder nicht erreichbar. Bitte offene Änderungen in DataGrip abschließen."
    else:
        message = str(error)
    QMessageBox.warning(parent, "Vorgang nicht möglich", message)


class Page(QWidget):
    def __init__(self, window, table):
        super().__init__()
        self.window = window
        self.table = table
        _, singular, labels = SECTIONS[table]
        layout = QVBoxLayout(self)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        bar.addWidget(QLabel("Suchen"))
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        bar.addWidget(self.search)
        button(bar, f"{singular} anlegen", lambda: self.open_editor(None))
        self.view = make_table(("Nr.", *labels))
        if table == "products":
            header = self.view.horizontalHeader()
            header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self.view)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        self.count = QLabel()
        actions.addWidget(self.count)
        hints = {
            "customers": "Klick auf „Nr.“ kehrt die Reihenfolge um. Doppelklick öffnet die Kontaktdaten.",
            "orders": "Klick auf „Nr.“ kehrt die Reihenfolge um. Doppelklick öffnet die Bestellung.",
            "products": "Klick auf „Nr.“ kehrt die Reihenfolge um. Doppelklick öffnet den Artikel.",
        }
        hint = QLabel(hints[table])
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #53665b; font-size: 12px; padding-left: 10px;")
        actions.addWidget(hint, 1)
        self.edit = button(actions, "Ansehen / Bearbeiten", self.open_selected)
        self.remove = button(actions, "Löschen", self.delete)
        self.records = []
        self.descending = table == "orders"
        header = self.view.horizontalHeader()
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(True)
        header.sectionClicked.connect(self.sort_by_number)
        self.update_sort_indicator()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.refresh)
        self.search.textChanged.connect(lambda: self.timer.start(100))
        self.view.itemSelectionChanged.connect(self.update_buttons)
        self.view.cellDoubleClicked.connect(self.open_selected)
        self.update_buttons()

    def sort_by_number(self, column):
        if column == 0:
            self.descending = not self.descending
            self.refresh()
        self.update_sort_indicator()

    def update_sort_indicator(self):
        order = Qt.SortOrder.DescendingOrder if self.descending else Qt.SortOrder.AscendingOrder
        self.view.horizontalHeader().setSortIndicator(0, order)

    def update_buttons(self):
        selected = bool(self.view.selectedItems())
        self.edit.setEnabled(selected)
        self.remove.setEnabled(selected)

    def refresh(self):
        try:
            rows = self.window.db.rows(self.table, self.search.text().strip())
        except sqlite3.OperationalError as error:
            if "locked" in str(error).lower():
                self.count.setText("Datenbank belegt · Aktualisierung folgt")
                self.timer.start(350)
                return
            show_error(self, error)
            return
        rows.sort(key=lambda row: row[0], reverse=self.descending)
        if rows != self.records:
            selected = self.view.currentRow()
            key = self.records[selected][0] if 0 <= selected < len(self.records) else None
            self.records = rows
            display = []
            for record in rows:
                cells = list(record)
                if self.table in ("products", "orders"):
                    cells[3] = money(cells[3])
                if self.table == "products" and record[4] < 5:
                    cells[4] = f"{record[4]} · geringer Lagerbestand"
                display.append(cells)
            self.view.clearSelection()
            fill_table(self.view, display)
            for index, record in enumerate(rows):
                if self.table == "products" and record[4] <= 10:
                    if record[4] < 5:
                        background, foreground = "#ffdddd", "#981b1b"
                    else:
                        background, foreground = "#fff2ad", "#584300"
                    for column in range(self.view.columnCount()):
                        item = self.view.item(index, column)
                        item.setBackground(QColor(background))
                        item.setForeground(QColor(foreground))
                if record[0] == key:
                    self.view.selectRow(index)
        self.count.setText(f"Treffer: {len(rows)}")
        self.update_buttons()

    def open_selected(self, *_):
        if self.view.selectedItems():
            self.open_editor(self.records[self.view.currentRow()])

    def open_editor(self, record):
        try:
            editor = Editor(self, record)
        except (ValueError, sqlite3.Error) as error:
            show_error(self, error)
            return
        self.window.stack.addWidget(editor)
        self.window.stack.setCurrentWidget(editor)

    def delete(self):
        if not self.view.selectedItems():
            return
        key = self.records[self.view.currentRow()][0]
        question = f"{SECTIONS[self.table][1]} Nr. {key} dauerhaft löschen?"
        if QMessageBox.question(self, "Löschen bestätigen", question,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            try:
                self.window.db.delete(self.table, key)
            except (ValueError, sqlite3.Error) as error:
                show_error(self, error)
            self.refresh()


class Editor(QWidget):
    def __init__(self, page, record):
        super().__init__()
        self.page = page
        self.db = page.window.db
        self.key = record[0] if record else None
        layout = QVBoxLayout(self)
        action = f"Nr. {self.key} bearbeiten" if record else "anlegen"
        layout.addWidget(QLabel(f"<h2>{SECTIONS[page.table][1]} {action}</h2>"))
        form = QFormLayout()
        layout.addLayout(form)
        if page.table == "orders":
            self.build_order(form, layout)
        else:
            self.fields = []
            for index, label in enumerate(SECTIONS[page.table][2], 1):
                value = record[index] if record else ""
                if page.table == "products" and index == 3:
                    label += " (€)"
                    if record:
                        value = money(value).split()[0]
                field = QLineEdit(str(value))
                form.addRow(label, field)
                self.fields.append(field)
            layout.addStretch()
        actions = QHBoxLayout()
        layout.addLayout(actions)
        actions.addStretch()
        button(actions, "Abbrechen", self.finish)
        button(actions, "Speichern", self.save)

    def build_order(self, form, layout):
        customers = self.db.rows("customers")
        self.products = {row[0]: row for row in self.db.rows("products")}
        if not customers or not self.products:
            raise ValueError("Bitte zuerst einen Kunden und einen Artikel anlegen.")
        customer_id, self.lines = self.db.order_details(self.key) if self.key else (None, {})
        self.prices = {key: row[3] for key, row in self.products.items()}
        for key, (_, price) in self.lines.items():
            self.prices[key] = price
        self.customer = QComboBox()
        for key, first, last, *_ in customers:
            self.customer.addItem(f"{first} {last} · Nr. {key}", key)
        if customer_id is not None:
            self.customer.setCurrentIndex(self.customer.findData(customer_id))
        form.addRow("Kunde", self.customer)
        self.product = QComboBox()
        for key, row in self.products.items():
            self.product.addItem(f"{row[1]} · {money(self.prices[key])} · Nr. {key}", key)
        form.addRow("Artikel", self.product)
        self.quantity = QSpinBox()
        self.quantity.setRange(1, 1_000_000)
        form.addRow("Menge", self.quantity)
        button(layout, "Artikel hinzufügen / Menge setzen", self.set_line)
        self.cart = make_table(("Artikel", "Menge", "Stückpreis", "Summe"))
        layout.addWidget(self.cart)
        self.cart.cellClicked.connect(self.select_line)
        actions = QHBoxLayout()
        layout.addLayout(actions)
        button(actions, "Position entfernen", self.remove_line)
        actions.addStretch()
        self.total = QLabel()
        actions.addWidget(self.total)
        self.draw()

    def set_line(self):
        key = self.product.currentData()
        self.lines[key] = (self.quantity.value(), self.prices[key])
        self.draw()

    def select_line(self, index, column):
        key = list(self.lines)[index]
        self.product.setCurrentIndex(self.product.findData(key))
        self.quantity.setValue(self.lines[key][0])

    def remove_line(self):
        if self.cart.selectedItems():
            del self.lines[list(self.lines)[self.cart.currentRow()]]
            self.draw()

    def draw(self):
        rows = []
        total = 0
        for key, (quantity, price) in self.lines.items():
            subtotal = quantity * price
            rows.append((self.products[key][1], quantity, money(price), money(subtotal)))
            total += subtotal
        fill_table(self.cart, rows)
        self.total.setText(f"Gesamtpreis   {money(total)}")

    def save(self):
        try:
            if self.page.table == "orders":
                quantities = {key: line[0] for key, line in self.lines.items()}
                self.db.save_order(self.key, self.customer.currentData(), quantities)
            else:
                self.db.save_record(self.page.table, self.key, [field.text() for field in self.fields])
        except (ValueError, sqlite3.Error) as error:
            show_error(self, error)
            return
        self.finish()
        self.page.refresh()

    def finish(self):
        stack = self.page.window.stack
        stack.setCurrentIndex(0)
        stack.removeWidget(self)
        self.deleteLater()


class Window(QWidget):
    def __init__(self, db):
        super().__init__()
        self.db = db
        self.setWindowTitle("Fahrrad Koch GmbH · Verwaltung")
        self.resize(1000, 570)
        layout = QVBoxLayout(self)
        header = QWidget()
        header.setStyleSheet("background: white; color: #23332d; font-size: 19px; font-weight: bold")
        brand = QHBoxLayout(header)
        icon = QPixmap(62, 34)
        icon.fill(Qt.GlobalColor.transparent)
        painter = QPainter(icon)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#34483e"), 2))
        for x in (4, 40):
            painter.drawEllipse(x, 14, 18, 18)
        painter.drawLine(49, 23, 42, 4)
        painter.drawLine(42, 4, 49, 4)
        painter.drawLine(24, 9, 22, 5)
        painter.drawLine(22, 5, 17, 5)
        painter.setPen(QPen(QColor("#39805c"), 2))
        for x1, y1, x2, y2 in [(13, 23, 24, 9), (24, 9, 31, 23), (31, 23, 13, 23),
                               (31, 23, 44, 9), (44, 9, 24, 9)]:
            painter.drawLine(x1, y1, x2, y2)
        painter.end()
        bike = QLabel()
        bike.setPixmap(icon)
        brand.addWidget(bike)
        brand.addWidget(QLabel("Radsport Koch"))
        brand.addStretch()
        help_button = button(brand, "Hilfe", self.show_help)
        help_button.setStyleSheet("background: #205838; color: white; padding: 8px 24px;")
        layout.addWidget(header)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)
        self.tabs = QTabWidget()
        self.stack.addWidget(self.tabs)
        for table, (title, _, _) in SECTIONS.items():
            self.tabs.addTab(Page(self, table), title)
        self.tabs.currentChanged.connect(self.refresh_tab)
        self.tabs.setCurrentIndex(1)

    def show_help(self):
        table = self.tabs.currentWidget().table
        title, singular, _ = SECTIONS[table]
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Hilfe für {title}")
        dialog.resize(640, 520)
        layout = QVBoxLayout(dialog)
        text = QTextBrowser()
        text.setStyleSheet("font-size: 19px; color: #172e23; padding: 10px; border: none;")
        layout.addWidget(text)
        if self.stack.currentWidget() == self.tabs:
            examples = {"customers": "einen Nachnamen", "orders": "einen Kundennamen",
                        "products": "eine Artikelbezeichnung"}
            steps = [
                "Klicken Sie oben einmal auf <b>Kunden</b>, <b>Bestellungen</b> oder <b>Artikel</b>. Die grüne Linie zeigt Ihre Auswahl.",
                f"Klicken Sie auf <b>Suchen</b> und tippen Sie {examples[table]} ein. Leeren Sie das Suchfeld, um wieder alle Einträge zu sehen.",
                f"Für einen neuen Eintrag klicken Sie auf <b>{singular} anlegen</b>.",
                "Zum Ändern klicken Sie einmal auf die gewünschte Zeile und dann unten auf <b>Ansehen / Bearbeiten</b>.",
                "Zum Sortieren klicken Sie auf <b>Nr.</b> über der ersten Spalte. Ein weiterer Klick kehrt die Reihenfolge um.",
                "Zum Löschen wählen Sie die Zeile und klicken auf <b>Löschen</b>. Prüfen Sie die Nummer, bevor Sie bestätigen.",
            ]
            if table == "products":
                steps.append("Rot bedeutet weniger als 5 Stück auf Lager. Gelb bedeutet 5 bis 10 Stück. Ab 11 Stück ist die Zeile weiß.")
        else:
            title = singular + " bearbeiten"
            instructions = {
                "customers": [
                    "Klicken Sie in das Feld <b>Vorname</b> und geben Sie den Vornamen ein. Tragen Sie auch den Nachnamen ein.",
                    "Anschrift, E-Mail und Telefon können Sie ergänzen. Mit der Tabulatortaste wechseln Sie zum nächsten Feld.",
                ],
                "products": [
                    "Tragen Sie die Bezeichnung und bei Bedarf eine Beschreibung ein.",
                    "Geben Sie den Preis in Euro ein, zum Beispiel <b>24,95</b>. Lassen Sie das Eurozeichen weg.",
                    "Geben Sie beim Lagerbestand die verfügbare Stückzahl als ganze Zahl ein.",
                ],
                "orders": [
                    "Klicken Sie auf den Pfeil neben <b>Kunde</b> und wählen Sie den Namen aus.",
                    "Wählen Sie unter <b>Artikel</b> ein Produkt und geben Sie die gewünschte <b>Menge</b> ein.",
                    "Klicken Sie auf <b>Artikel hinzufügen / Menge setzen</b>. Wiederholen Sie das für jeden weiteren Artikel.",
                    "Zum Ändern klicken Sie auf eine Zeile, geben die neue Gesamtmenge ein und klicken erneut auf <b>Artikel hinzufügen / Menge setzen</b>.",
                    "Prüfen Sie den Gesamtpreis. Mit <b>Position entfernen</b> nehmen Sie den markierten Artikel aus der Bestellung.",
                ],
            }
            steps = instructions[table] + [
                "Mit <b>Speichern</b> übernehmen Sie die Eingaben. Mit <b>Abbrechen</b> verwerfen Sie die Änderungen."
            ]
        paragraphs = [f"<p><b>{index}.</b> {step}</p>" for index, step in enumerate(steps, 1)]
        text.setHtml(f"<h2>{title}</h2>" + "".join(paragraphs))
        close = button(layout, "Hilfe schließen", dialog.accept)
        close.setStyleSheet("font-size: 18px; padding: 9px;")
        dialog.exec()
        dialog.deleteLater()

    def refresh_tab(self, index):
        self.tabs.widget(index).timer.start(0)


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet("""
        QWidget { background: white; color: #26332c; }
        QTabWidget::pane { border: 0; border-top: 1px solid #dce2de; }
        QTabBar::tab { padding: 9px 22px; background: white; border-bottom: 2px solid transparent; }
        QTabBar::tab:selected { color: #205838; border-bottom-color: #34794f; }
        QPushButton, QLineEdit, QComboBox, QSpinBox {
            background: white; border: 1px solid #bcc8c0; border-radius: 4px; padding: 5px 9px;
        }
        QPushButton:hover, QTabBar::tab:hover { background: #f0f5f1; }
        QPushButton:pressed { background: #e2ebe5; }
        QPushButton:disabled { color: #727c75; border-color: #dce2de; }
        QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPushButton:focus { border-color: #34794f; }
        QTableWidget { border: 1px solid #dce2de; gridline-color: #e7ebe8;
                       selection-background-color: #dcece1; selection-color: #183825; }
        QHeaderView::section { background: #f4f6f4; color: #35463b; border: 0;
                               border-bottom: 1px solid #dce2de; padding: 5px; }
    """)
    try:
        db = Database(Path(__file__).with_name("fahrrad_koch.db"))
    except sqlite3.Error as error:
        show_error(None, error)
        return
    window = Window(db)
    window.show()
    try:
        app.exec()
    finally:
        db.connection.close()


if __name__ == "__main__":
    main()

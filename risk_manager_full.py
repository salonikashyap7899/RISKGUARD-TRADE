# risk_manager_full.py
import sys, json, threading, time
from datetime import datetime
from math import ceil
import requests
from collections import deque

from PyQt5.QtCore import Qt, pyqtSignal, QObject, QThread
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QComboBox, QDoubleSpinBox,
    QPushButton, QGridLayout, QMessageBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QHBoxLayout, QGroupBox, QFileDialog
)
from PyQt5.QtGui import QIcon

# matplotlib embedding
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

# websocket client (synchronous client in thread)
import websocket

# -------------- SETTINGS --------------
BACKEND_URL = "http://127.0.0.1:5000"  # change if backend is remote
RISK_PERCENT = 1.0
DAILY_MAX_TRADES = 4
DAILY_MAX_PER_SYMBOL = 2
MAX_TICKS = 200
# --------------------------------------

# Worker thread to receive Binance trade updates for a given symbol
class BinanceWorker(QThread):
    tick = pyqtSignal(dict)
    connected = pyqtSignal()
    disconnected = pyqtSignal()

    def __init__(self, symbol="btcusdt"):
        super().__init__()
        self.symbol = symbol.lower()
        self._running = True
        self.ws = None

    def run(self):
        url = f"wss://stream.binance.com:9443/ws/{self.symbol}@trade"
        def on_message(ws, message):
            try:
                data = json.loads(message)
                # emit a small dict with price and time
                p = float(data.get("p", 0))
                t = int(data.get("T", int(time.time()*1000)))
                self.tick.emit({"price": p, "time": t})
            except Exception:
                pass

        def on_open(ws):
            self.connected.emit()

        def on_close(ws):
            self.disconnected.emit()

        while self._running:
            try:
                self.ws = websocket.WebSocketApp(url,
                                                 on_message=on_message,
                                                 on_open=on_open,
                                                 on_close=on_close)
                self.ws.run_forever()  # blocking; will reconnect on next loop iteration if stops
            except Exception:
                time.sleep(1)

    def stop(self):
        self._running = False
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass
        self.wait(2000)


# Matplotlib canvas for small tick chart
class TickCanvas(FigureCanvas):
    def __init__(self, parent=None, width=5, height=2, dpi=100):
        fig = Figure(figsize=(width, height), dpi=dpi, tight_layout=True)
        self.ax = fig.add_subplot(111)
        super().__init__(fig)
        self.setParent(parent)
        self.ax.set_facecolor("#2b2b2b")
        fig.patch.set_facecolor("#2b2b2b")
        self.ax.tick_params(colors="white", which="both")
        self.ax.spines["bottom"].set_color("white")
        self.ax.spines["top"].set_color("white")
        self.ax.spines["left"].set_color("white")
        self.ax.spines["right"].set_color("white")

    def plot_ticks(self, prices):
        self.ax.clear()
        if not prices:
            self.ax.set_facecolor("#2b2b2b")
            return
        self.ax.plot(prices, linewidth=1)
        self.ax.set_title("Recent ticks", color="white", fontsize=9)
        self.ax.tick_params(colors="white", which="both")
        self.ax.set_facecolor("#2b2b2b")
        self.draw()


# Main Application
class RiskManagerApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Risk Manager — Dark • RealTime • Chart • Backend")
        self.resize(1000, 640)

        # in-memory store
        self.ticks = deque(maxlen=MAX_TICKS)
        self.history = []  # local execution history

        self.daily_stats = {"date": datetime.utcnow().date().isoformat(), "total":0, "by_symbol":{}}

        self.init_ui()
        self.apply_dark_theme()

        # Binance worker (start paused)
        self.binance_worker = None

    def init_ui(self):
        layout = QVBoxLayout()
        header = QLabel("<h2 style='color:#fff'>Risk Manager — 1% Fixed Risk</h2>")
        header.setTextFormat(Qt.RichText)
        layout.addWidget(header)

        # Form grid
        grid = QGridLayout()

        grid.addWidget(QLabel("Account Balance (USD):"), 0, 0)
        self.balance = QDoubleSpinBox()
        self.balance.setRange(1, 1e12)
        self.balance.setDecimals(2)
        self.balance.setValue(10000.0)
        grid.addWidget(self.balance, 0, 1)

        grid.addWidget(QLabel("Symbol (Binance, e.g. BTCUSDT):"), 0, 2)
        self.symbol = QLineEdit("BTCUSDT")
        grid.addWidget(self.symbol, 0, 3)

        grid.addWidget(QLabel("Side:"), 1, 0)
        self.side = QComboBox()
        self.side.addItems(["LONG","SHORT"])
        grid.addWidget(self.side, 1, 1)

        grid.addWidget(QLabel("Entry Price:"), 1, 2)
        self.entry = QDoubleSpinBox()
        self.entry.setDecimals(8)
        self.entry.setRange(0.00000001, 1e12)
        grid.addWidget(self.entry, 1, 3)

        grid.addWidget(QLabel("Stop Loss (required):"), 2, 0)
        self.sl = QDoubleSpinBox()
        self.sl.setDecimals(8)
        self.sl.setRange(0.00000001, 1e12)
        grid.addWidget(self.sl, 2, 1)

        grid.addWidget(QLabel("Suggested Units:"), 2, 2)
        self.suggested_units = QLineEdit()
        self.suggested_units.setReadOnly(True)
        grid.addWidget(self.suggested_units, 2, 3)

        grid.addWidget(QLabel("Suggested Leverage:"), 3, 0)
        self.suggested_lev = QLineEdit()
        self.suggested_lev.setReadOnly(True)
        grid.addWidget(self.suggested_lev, 3, 1)

        grid.addWidget(QLabel("Override Units (opt):"), 3, 2)
        self.override_units = QDoubleSpinBox()
        self.override_units.setDecimals(8)
        grid.addWidget(self.override_units, 3, 3)

        grid.addWidget(QLabel("Override Leverage (opt):"), 4, 0)
        self.override_lev = QDoubleSpinBox()
        self.override_lev.setDecimals(2)
        self.override_lev.setRange(0.1, 1000)
        grid.addWidget(self.override_lev, 4, 1)

        # Execute + Reset + Push to backend toggle
        self.exec_btn = QPushButton("Execute Trade")
        self.exec_btn.clicked.connect(self.execute_trade)
        self.reset_btn = QPushButton("Reset Daily")
        self.reset_btn.clicked.connect(self.reset_daily)
        self.push_backend_btn = QPushButton("Push to backend (OFF)")
        self.push_backend_btn.setCheckable(True)
        self.push_backend_btn.toggled.connect(self.toggle_push)
        btn_row = QHBoxLayout()
        btn_row.addWidget(self.exec_btn)
        btn_row.addWidget(self.reset_btn)
        btn_row.addWidget(self.push_backend_btn)
        grid.addLayout(btn_row, 5, 0, 1, 4)

        # Info label
        self.info = QLabel("")
        self.info.setWordWrap(True)
        grid.addWidget(self.info, 6, 0, 1, 4)

        # Live price + chart group
        right_group = QGroupBox("Live Price & Chart")
        right_layout = QVBoxLayout()
        self.price_label = QLabel("Price: —")
        self.price_label.setStyleSheet("font-size:18px; color:#fff")
        right_layout.addWidget(self.price_label)
        self.canvas = TickCanvas(self, width=6, height=2)
        right_layout.addWidget(self.canvas)
        right_group.setLayout(right_layout)

        # Trade history table
        self.table = QTableWidget(0,6)
        self.table.setHorizontalHeaderLabels(["Time","Symbol","Side","Units","Lev","Notional"])
        # assemble main horizontal layout
        h = QHBoxLayout()
        left_widget = QGroupBox("New Trade")
        left_layout = QVBoxLayout()
        left_layout.addLayout(grid)
        left_widget.setLayout(left_layout)

        right_column = QVBoxLayout()
        right_column.addWidget(right_group)
        right_column.addWidget(self.table)
        h.addWidget(left_widget, 2)
        right_widget = QWidget()
        right_widget.setLayout(right_column)
        h.addWidget(right_widget, 3)

        layout.addLayout(h)
        self.setLayout(layout)

        # Signals
        self.entry.valueChanged.connect(self.recalculate)
        self.sl.valueChanged.connect(self.recalculate)
        self.balance.valueChanged.connect(self.recalculate)
        self.symbol.editingFinished.connect(self.restart_worker_if_running)

    def apply_dark_theme(self):
        dark = """
        QWidget { background-color: #212121; color: #eaeaea; font-family: Arial; }
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox { background-color: #2b2b2b; border: 1px solid #3a3a3a; padding:4px; }
        QPushButton { background-color: #2f6f6f; color: white; padding:6px; border-radius:6px; }
        QPushButton:disabled { background-color: #555; color: #aaa; }
        QGroupBox { border: 1px solid #333; margin-top: 6px; }
        QTableWidget { background-color: #1f1f1f; gridline-color: #333; }
        """
        self.setStyleSheet(dark)

    def restart_worker_if_running(self):
        # stop and restart worker when symbol changed
        if self.binance_worker and self.binance_worker.isRunning():
            self.binance_worker.stop()
            self.binance_worker = None
        # start with new symbol
        self.start_binance_worker()

    def start_binance_worker(self):
        sym = self.symbol.text().strip().lower()
        if not sym:
            return
        if self.binance_worker and self.binance_worker.isRunning():
            # already running
            return
        self.binance_worker = BinanceWorker(sym)
        self.binance_worker.tick.connect(self.on_tick)
        self.binance_worker.start()

    def on_tick(self, payload):
        price = payload.get("price")
        self.ticks.append(price)
        self.price_label.setText(f"Price: {price:.8f}")
        # update chart
        self.canvas.plot_ticks(list(self.ticks))
        # update entry default if empty
        if self.entry.value() == 0:
            self.entry.setValue(price)

    def recalculate(self):
        entry = float(self.entry.value())
        sl = float(self.sl.value())
        balance = float(self.balance.value())
        if entry <= 0 or sl <= 0:
            self.suggested_units.setText("")
            self.suggested_lev.setText("")
            self.info.setText("Provide Entry and Stop Loss to calculate suggested units and leverage.")
            return
        distance = abs(entry - sl)
        if distance == 0:
            self.info.setText("Entry and SL must not be equal.")
            return
        risk_amount = (balance * RISK_PERCENT) / 100.0
        units = risk_amount / distance
        notional = units * entry
        lev = notional / balance
        if lev < 1:
            lev = 1.0
        lev = ceil(lev*2)/2.0
        self.suggested_units.setText(f"{units:.8f}")
        self.suggested_lev.setText(f"{lev:.2f}x")
        self.info.setText(f"Risk per trade: ${risk_amount:.2f} | Stop distance: {distance:.8f} | Notional: ${notional:.2f}")

    def can_execute(self, units, lev):
        if float(self.sl.value()) <= 0:
            QMessageBox.warning(self, "Missing SL", "Stop Loss is required.")
            return False
        total = self.daily_stats.get("total", 0)
        if total >= DAILY_MAX_TRADES:
            QMessageBox.warning(self, "Daily limit", "Daily max trades reached.")
            return False
        sym = self.symbol.text().strip().upper()
        sym_count = self.daily_stats.get("by_symbol", {}).get(sym, 0)
        if sym_count >= DAILY_MAX_PER_SYMBOL:
            QMessageBox.warning(self, "Symbol limit", f"Daily max trades reached for {sym}.")
            return False
        suggested_units = float(self.suggested_units.text() or 0)
        suggested_lev = float((self.suggested_lev.text() or "0").rstrip("x"))
        if units > suggested_units + 1e-9:
            QMessageBox.warning(self, "Override units", "Override units exceed suggested units.")
            return False
        if lev > suggested_lev + 1e-9:
            QMessageBox.warning(self, "Override leverage", "Override leverage exceeds suggested leverage.")
            return False
        return True

    def execute_trade(self):
        try:
            entry = float(self.entry.value())
            sl = float(self.sl.value())
            balance = float(self.balance.value())
        except Exception:
            QMessageBox.warning(self, "Inputs", "Entry/SL/Balance invalid.")
            return
        distance = abs(entry - sl)
        risk_amount = (balance * RISK_PERCENT) / 100.0
        suggested_units = risk_amount / distance
        suggested_lev = ceil(((suggested_units * entry) / balance)*2)/2.0
        user_units = float(self.override_units.value()) if self.override_units.value() > 0 else suggested_units
        user_lev = float(self.override_lev.value()) if self.override_lev.value() > 0 else suggested_lev

        if not self.can_execute(user_units, user_lev):
            return

        notional = user_units * entry
        # record locally
        now = datetime.utcnow().strftime("%H:%M:%S UTC")
        row = [now, self.symbol.text().strip().upper(), self.side.currentText(),
               f"{user_units:.8f}", f"{user_lev:.2f}x", f"${notional:.2f}"]
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, val in enumerate(row):
            self.table.setItem(r, c, QTableWidgetItem(val))

        # update daily stats
        self.daily_stats["total"] = self.daily_stats.get("total", 0) + 1
        sym = self.symbol.text().strip().upper()
        self.daily_stats.setdefault("by_symbol", {})[sym] = self.daily_stats.get("by_symbol", {}).get(sym, 0) + 1

        QMessageBox.information(self, "Executed", f"Trade executed:\nUnits: {user_units:.8f}\nLeverage: {user_lev:.2f}x")

        # send to backend if toggled
        if self.push_backend_btn.isChecked():
            try:
                payload = {
                    "symbol": sym,
                    "side": self.side.currentText(),
                    "entry": entry,
                    "stop_loss": sl,
                    "units": user_units,
                    "leverage": user_lev,
                    "notional": notional
                }
                resp = requests.post(BACKEND_URL + "/orders", json=payload, timeout=5)
                if resp.status_code == 200:
                    print("Pushed order to backend:", resp.json())
                else:
                    print("Backend responded:", resp.status_code, resp.text)
            except Exception as e:
                print("Backend push failed:", e)

    def reset_daily(self):
        reply = QMessageBox.question(self, "Reset", "Reset counts and table?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.No:
            return
        self.daily_stats = {"date": datetime.utcnow().date().isoformat(), "total":0, "by_symbol":{}}
        self.table.setRowCount(0)

    def toggle_push(self, val):
        if val:
            self.push_backend_btn.setText("Push to backend (ON)")
        else:
            self.push_backend_btn.setText("Push to backend (OFF)")

    def closeEvent(self, ev):
        if self.binance_worker and self.binance_worker.isRunning():
            self.binance_worker.stop()
        ev.accept()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = RiskManagerApp()
    win.show()
    # start worker
    win.start_binance_worker()
    sys.exit(app.exec_())

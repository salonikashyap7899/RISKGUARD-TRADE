"""
Risk Manager - PyQt5 single-file application
Features implemented:
- Enforces 1% risk per trade (configurable account balance)
- Requires Stop Loss (SL) before executing a trade
- Calculates position size (units) so that distance * units = 1% of account balance
- Suggests leverage based on position notional / account balance (rounded to 0.5)
- Optional overrides for units and leverage, but blocks execution if they exceed suggested values
- Daily limits: max 4 trades per day overall, max 2 trades per symbol per day
- Persists trade history and daily stats in a local JSON file (trades.json)
- Attractive-ish UI using PyQt5 with validation, tooltips, and responsive layout

Requirements:
- Python 3.8+
- PyQt5: install with `pip install PyQt5`

Run:
python risk_manager_pyqt.py

This is a standalone demo app. For production, integrate with broker APIs and use contract-specific sizing.
"""

import sys
import json
import os
from datetime import datetime
from math import ceil

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QComboBox, QDoubleSpinBox,
    QPushButton, QGridLayout, QMessageBox, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QHBoxLayout, QGroupBox, QSpinBox, QFileDialog
)

DATA_FILE = "trades.json"
DAILY_MAX_TRADES = 4
DAILY_MAX_PER_SYMBOL = 2
RISK_PERCENT = 1.0  # fixed 1%


def load_data():
    if not os.path.exists(DATA_FILE):
        return {"trades": [], "stats": {}}
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {"trades": [], "stats": {}}


def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


class RiskManagerApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Risk Manager - 1% Fixed Risk")
        self.resize(900, 600)

        self.data = load_data()
        self.today = datetime.utcnow().date().isoformat()

        # Ensure today's stats exist
        if "stats" not in self.data:
            self.data["stats"] = {}
        if self.today not in self.data["stats"]:
            self.data["stats"][self.today] = {"total": 0, "by_symbol": {}}

        self.init_ui()
        self.refresh_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()

        header = QLabel("<h2>Risk Manager — Enforce 1% Risk, Mandatory Stop Loss</h2>")
        header.setTextFormat(Qt.RichText)
        main_layout.addWidget(header)

        form_group = QGroupBox("New Trade")
        form_layout = QGridLayout()

        # Account balance
        form_layout.addWidget(QLabel("Account Balance (USD):"), 0, 0)
        self.balance_input = QDoubleSpinBox()
        self.balance_input.setRange(1, 10_000_000_000)
        self.balance_input.setValue(10000.00)
        self.balance_input.setDecimals(2)
        self.balance_input.setToolTip("Total equity / usable capital")
        form_layout.addWidget(self.balance_input, 0, 1)

        # Symbol
        form_layout.addWidget(QLabel("Symbol:"), 0, 2)
        self.symbol_input = QLineEdit("BTCUSD")
        self.symbol_input.setToolTip("Trading symbol (e.g., BTCUSD, EURUSD)")
        form_layout.addWidget(self.symbol_input, 0, 3)

        # Side
        form_layout.addWidget(QLabel("Side:"), 1, 0)
        self.side_input = QComboBox()
        self.side_input.addItems(["LONG", "SHORT"])
        form_layout.addWidget(self.side_input, 1, 1)

        # Entry price
        form_layout.addWidget(QLabel("Entry Price:"), 1, 2)
        self.entry_input = QDoubleSpinBox()
        self.entry_input.setRange(0.0000001, 1_000_000_000)
        self.entry_input.setDecimals(8)
        self.entry_input.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.entry_input, 1, 3)

        # Stop loss
        form_layout.addWidget(QLabel("Stop Loss (required):"), 2, 0)
        self.sl_input = QDoubleSpinBox()
        self.sl_input.setRange(0.0000001, 1_000_000_000)
        self.sl_input.setDecimals(8)
        self.sl_input.valueChanged.connect(self.recalculate)
        form_layout.addWidget(self.sl_input, 2, 1)

        # Suggested units (read-only)
        form_layout.addWidget(QLabel("Suggested Units (based on 1% risk):"), 2, 2)
        self.suggested_units = QLineEdit()
        self.suggested_units.setReadOnly(True)
        form_layout.addWidget(self.suggested_units, 2, 3)

        # Suggested leverage
        form_layout.addWidget(QLabel("Suggested Leverage:"), 3, 0)
        self.suggested_leverage = QLineEdit()
        self.suggested_leverage.setReadOnly(True)
        form_layout.addWidget(self.suggested_leverage, 3, 1)

        # Overrides
        form_layout.addWidget(QLabel("Override Units (optional):"), 3, 2)
        self.override_units = QDoubleSpinBox()
        self.override_units.setRange(0, 1_000_000_000)
        self.override_units.setDecimals(8)
        form_layout.addWidget(self.override_units, 3, 3)

        form_layout.addWidget(QLabel("Override Leverage (optional):"), 4, 0)
        self.override_leverage = QDoubleSpinBox()
        self.override_leverage.setRange(0.1, 1000)
        self.override_leverage.setDecimals(2)
        form_layout.addWidget(self.override_leverage, 4, 1)

        # Execute + Reset
        self.execute_btn = QPushButton("Execute Trade")
        self.execute_btn.clicked.connect(self.execute_trade)
        self.execute_btn.setStyleSheet("padding:10px; font-weight:bold; background-color:#1f7a8c; color:white; border-radius:6px;")

        self.reset_daily_btn = QPushButton("Reset Daily Counts")
        self.reset_daily_btn.clicked.connect(self.reset_daily_counts)
        self.reset_daily_btn.setStyleSheet("padding:8px; background-color:#f2a365; border-radius:6px;")

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(self.execute_btn)
        btn_layout.addWidget(self.reset_daily_btn)
        form_layout.addLayout(btn_layout, 5, 0, 1, 4)

        # Info labels
        self.info_label = QLabel("")
        self.info_label.setWordWrap(True)
        form_layout.addWidget(self.info_label, 6, 0, 1, 4)

        form_group.setLayout(form_layout)

        # Right side: history and stats
        right_group = QGroupBox("Trade History (today)")
        right_layout = QVBoxLayout()

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Time", "Symbol", "Side", "Units", "Leverage", "Notional (USD)"])
        self.table.horizontalHeader().setStretchLastSection(True)
        right_layout.addWidget(self.table)

        # Export/Import
        exp_imp_layout = QHBoxLayout()
        self.export_btn = QPushButton("Export CSV")
        self.export_btn.clicked.connect(self.export_csv)
        self.import_btn = QPushButton("Import JSON")
        self.import_btn.clicked.connect(self.import_json)
        exp_imp_layout.addWidget(self.export_btn)
        exp_imp_layout.addWidget(self.import_btn)
        right_layout.addLayout(exp_imp_layout)

        right_group.setLayout(right_layout)

        # Layout overall
        top_layout = QHBoxLayout()
        top_layout.addWidget(form_group, 2)
        top_layout.addWidget(right_group, 3)

        main_layout.addLayout(top_layout)

        # Footer
        footer = QLabel("Demo local risk manager — does NOT place real broker orders. Integrate broker API for live trading.")
        footer.setStyleSheet("color:gray;")
        main_layout.addWidget(footer)

        self.setLayout(main_layout)

    def recalculate(self):
        entry = float(self.entry_input.value())
        sl = float(self.sl_input.value())
        balance = float(self.balance_input.value())

        if entry <= 0 or sl <= 0:
            self.suggested_units.setText("")
            self.suggested_leverage.setText("")
            self.info_label.setText("Please provide positive Entry Price and Stop Loss to calculate suggested units and leverage.")
            return

        distance = abs(entry - sl)
        if distance == 0:
            self.suggested_units.setText("")
            self.suggested_leverage.setText("")
            self.info_label.setText("Entry and Stop Loss must not be equal.")
            return

        risk_amount = (balance * RISK_PERCENT) / 100.0
        units = risk_amount / distance
        notional = units * entry
        leverage = notional / balance
        if leverage < 1:
            leverage = 1.0
        # Round leverage to nearest 0.5 (ceil)
        leverage = ceil(leverage * 2) / 2.0

        # Update UI
        self.suggested_units.setText(f"{units:.8f}")
        self.suggested_leverage.setText(f"{leverage:.2f}x")

        self.info_label.setText(f"Risk per trade: ${risk_amount:.2f} | Stop distance: {distance:.8f} | Position notional: ${notional:.2f}")

    def refresh_ui(self):
        # Load today's trades
        self.table.setRowCount(0)
        trades = [t for t in self.data.get("trades", []) if t.get("date") == self.today]
        for t in reversed(trades):
            self.add_trade_row(t)

        stats = self.data.get("stats", {}).get(self.today, {"total": 0, "by_symbol": {}})
        total = stats.get("total", 0)
        symbol = self.symbol_input.text().strip().upper()
        by_symbol = stats.get("by_symbol", {})
        sym_count = by_symbol.get(symbol, 0) if symbol else 0
        self.info_label.setText(self.info_label.text() + f"\n\nDaily trades used: {total}/{DAILY_MAX_TRADES}. Trades today on {symbol}: {sym_count}/{DAILY_MAX_PER_SYMBOL}.")

    def add_trade_row(self, t):
        r = self.table.rowCount()
        self.table.insertRow(r)
        self.table.setItem(r, 0, QTableWidgetItem(f"{t.get('time')}") )
        self.table.setItem(r, 1, QTableWidgetItem(t.get('symbol')))
        self.table.setItem(r, 2, QTableWidgetItem(t.get('side')))
        self.table.setItem(r, 3, QTableWidgetItem(f"{t.get('units'):.8f}"))
        self.table.setItem(r, 4, QTableWidgetItem(f"{t.get('leverage'):.2f}x"))
        self.table.setItem(r, 5, QTableWidgetItem(f"${t.get('notional'):.2f}"))

    def can_execute_checks(self, units, leverage):
        # SL present
        if float(self.sl_input.value()) <= 0:
            QMessageBox.warning(self, "Missing SL", "Stop Loss is required to execute a trade.")
            return False

        # daily totals
        stats = self.data.get("stats", {}).get(self.today, {"total": 0, "by_symbol": {}})
        total = stats.get("total", 0)
        if total >= DAILY_MAX_TRADES:
            QMessageBox.warning(self, "Daily Limit Reached", f"Daily max trades reached ({DAILY_MAX_TRADES}).")
            return False

        symbol = self.symbol_input.text().strip().upper()
        sym_count = stats.get("by_symbol", {}).get(symbol, 0)
        if sym_count >= DAILY_MAX_PER_SYMBOL:
            QMessageBox.warning(self, "Symbol Limit Reached", f"Daily max trades reached for {symbol} ({DAILY_MAX_PER_SYMBOL}).")
            return False

        # overrides check
        suggested_units = float(self.suggested_units.text()) if self.suggested_units.text() else 0
        suggested_lev = float(self.suggested_leverage.text().rstrip('x')) if self.suggested_leverage.text() else 0
        if units > suggested_units + 1e-9:
            QMessageBox.warning(self, "Override Too Large", "Override units exceed suggested units based on 1% risk.")
            return False
        if leverage > suggested_lev + 1e-9:
            QMessageBox.warning(self, "Override Too Large", "Override leverage exceeds suggested leverage.")
            return False

        return True

    def execute_trade(self):
        try:
            entry = float(self.entry_input.value())
            sl = float(self.sl_input.value())
            balance = float(self.balance_input.value())
        except Exception:
            QMessageBox.critical(self, "Invalid Input", "Entry, Stop Loss, and Balance must be valid numbers.")
            return

        if entry <= 0 or sl <= 0:
            QMessageBox.warning(self, "Invalid Prices", "Entry and Stop Loss must be positive numbers.")
            return

        distance = abs(entry - sl)
        if distance == 0:
            QMessageBox.warning(self, "Invalid SL", "Stop Loss must be different from entry price.")
            return

        risk_amount = (balance * RISK_PERCENT) / 100.0
        suggested_units = risk_amount / distance
        notional = suggested_units * entry
        suggested_lev = notional / balance
        if suggested_lev < 1:
            suggested_lev = 1.0
        suggested_lev = ceil(suggested_lev * 2) / 2.0

        user_units = float(self.override_units.value()) if self.override_units.value() > 0 else suggested_units
        user_lev = float(self.override_leverage.value()) if self.override_leverage.value() > 0 else suggested_lev

        # Do checks
        if not self.can_execute_checks(user_units, user_lev):
            return

        # Record trade
        now = datetime.utcnow()
        trade = {
            "id": int(now.timestamp()*1000),
            "date": self.today,
            "time": now.strftime('%H:%M:%S UTC'),
            "symbol": self.symbol_input.text().strip().upper(),
            "side": self.side_input.currentText(),
            "entry": entry,
            "stop_loss": sl,
            "units": user_units,
            "notional": user_units * entry,
            "leverage": user_lev
        }

        self.data.setdefault("trades", []).append(trade)

        # Update stats
        s = self.data.setdefault("stats", {}).setdefault(self.today, {"total": 0, "by_symbol": {}})
        s["total"] = s.get("total", 0) + 1
        s["by_symbol"][trade["symbol"]] = s["by_symbol"].get(trade["symbol"], 0) + 1

        save_data(self.data)

        # Refresh UI
        self.add_trade_row(trade)
        QMessageBox.information(self, "Trade Executed", f"Trade executed!\nUnits: {user_units:.8f}\nLeverage: {user_lev:.2f}x")
        self.refresh_ui()

        # Clear overrides
        self.override_units.setValue(0)
        self.override_leverage.setValue(0)

    def reset_daily_counts(self):
        reply = QMessageBox.question(self, "Reset Daily", "Reset today's counts and clear today's trades?", QMessageBox.Yes | QMessageBox.No)
        if reply == QMessageBox.No:
            return
        # Remove today's trades
        self.data["trades"] = [t for t in self.data.get("trades", []) if t.get("date") != self.today]
        # Reset stats for today
        self.data.setdefault("stats", {})[self.today] = {"total": 0, "by_symbol": {}}
        save_data(self.data)
        # Refresh
        self.table.setRowCount(0)
        QMessageBox.information(self, "Reset", "Today's counts and trades have been reset.")

    def export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", "trades_today.csv", "CSV Files (*.csv);;All Files (*)")
        if not path:
            return
        trades = [t for t in self.data.get("trades", []) if t.get("date") == self.today]
        try:
            with open(path, "w") as f:
                f.write("time,symbol,side,entry,stop_loss,units,leverage,notional\n")
                for t in trades:
                    f.write(f"{t['time']},{t['symbol']},{t['side']},{t['entry']},{t['stop_loss']},{t['units']},{t['leverage']},{t['notional']}\n")
            QMessageBox.information(self, "Exported", f"Exported {len(trades)} trades to {path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Failed", str(e))

    def import_json(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open JSON", "", "JSON Files (*.json);;All Files (*)")
        if not path:
            return
        try:
            with open(path, "r") as f:
                ext = json.load(f)
            # Merge imported trades (simple append)
            existing_ids = {t['id'] for t in self.data.get('trades', [])}
            added = 0
            for t in ext.get('trades', []):
                if t.get('id') not in existing_ids:
                    self.data.setdefault('trades', []).append(t)
                    added += 1
            save_data(self.data)
            QMessageBox.information(self, "Imported", f"Imported {added} new trades from {path}")
            self.refresh_ui()
        except Exception as e:
            QMessageBox.critical(self, "Import Failed", str(e))


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = RiskManagerApp()
    window.show()
    sys.exit(app.exec_())

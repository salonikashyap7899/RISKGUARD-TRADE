# backend.py
from flask import Flask, request, jsonify
from flask_cors import CORS
from sqlalchemy import create_engine, Column, Integer, Float, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime

app = Flask(__name__)
CORS(app)

engine = create_engine('sqlite:///orders.db', connect_args={"check_same_thread": False})
Base = declarative_base()
Session = sessionmaker(bind=engine)
session = Session()

class Order(Base):
    __tablename__ = 'orders'
    id = Column(Integer, primary_key=True)
    symbol = Column(String, nullable=False)
    side = Column(String, nullable=False)
    entry = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    units = Column(Float, nullable=False)
    leverage = Column(Float, nullable=False)
    notional = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

Base.metadata.create_all(engine)

@app.route('/orders', methods=['POST'])
def create_order():
    data = request.get_json()
    order = Order(
        symbol=data['symbol'],
        side=data['side'],
        entry=float(data['entry']),
        stop_loss=float(data['stop_loss']),
        units=float(data['units']),
        leverage=float(data['leverage']),
        notional=float(data['notional'])
    )
    session.add(order)
    session.commit()
    return jsonify({"status":"ok","id": order.id})

@app.route('/orders', methods=['GET'])
def list_orders():
    orders = session.query(Order).order_by(Order.created_at.desc()).limit(200).all()
    return jsonify([{
        "id": o.id,
        "symbol": o.symbol,
        "side": o.side,
        "entry": o.entry,
        "stop_loss": o.stop_loss,
        "units": o.units,
        "leverage": o.leverage,
        "notional": o.notional,
        "created_at": o.created_at.isoformat()
    } for o in orders])

if __name__ == '__main__':
    app.run(port=5000, debug=True)

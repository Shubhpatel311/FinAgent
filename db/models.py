from sqlalchemy import Column, Integer, String, Float, Boolean, Date, DateTime, JSON, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
import datetime

Base = declarative_base()
engine = create_engine("sqlite:///reports.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)

class BacktestRecord(Base):
    __tablename__ = "backtest_records"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    run_date = Column(DateTime, default=datetime.datetime.utcnow)
    tickers = Column(JSON)
    start_date = Column(String)
    end_date = Column(String)
    metrics = Column(JSON)
    equity_curve = Column(JSON)

class PredictionLog(Base):
    __tablename__ = "prediction_logs"
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    prediction_date = Column(Date, index=True)
    ticker = Column(String, index=True)
    verdict = Column(String)
    score = Column(Float)
    predicted_return_pct = Column(Float)
    entry_price = Column(Float)
    actual_close_price = Column(Float, nullable=True)
    actual_return_pct = Column(Float, nullable=True)
    was_correct = Column(Boolean, nullable=True)
    verified_at = Column(DateTime, nullable=True)

Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

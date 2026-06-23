from sqlalchemy.orm import Session
from sqlalchemy import func
from db.models import PredictionLog, BacktestRecord
import datetime

def log_prediction(db: Session, prediction_date, ticker, verdict, score, predicted_return_pct, entry_price):
    log = PredictionLog(
        prediction_date=prediction_date,
        ticker=ticker,
        verdict=verdict,
        score=score,
        predicted_return_pct=predicted_return_pct,
        entry_price=entry_price
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log

def get_unverified_predictions(db: Session, date):
    return db.query(PredictionLog).filter(
        PredictionLog.prediction_date == date,
        PredictionLog.actual_close_price == None
    ).all()

def update_verification(db: Session, log_id: int, actual_close: float, actual_return_pct: float, was_correct: bool, verified_at: datetime.datetime):
    log = db.query(PredictionLog).filter(PredictionLog.id == log_id).first()
    if log:
        log.actual_close_price = actual_close
        log.actual_return_pct = actual_return_pct
        log.was_correct = was_correct
        log.verified_at = verified_at
        db.commit()
        db.refresh(log)
    return log

def get_accuracy_stats(db: Session, days: int = 30):
    cutoff = datetime.date.today() - datetime.timedelta(days=days)
    logs = db.query(PredictionLog).filter(PredictionLog.prediction_date >= cutoff, PredictionLog.was_correct != None).all()
    
    total = len(logs)
    correct = sum(1 for l in logs if l.was_correct)
    win_rate = (correct / total * 100) if total > 0 else 0
    
    returns_correct = [l.actual_return_pct for l in logs if l.was_correct and l.actual_return_pct is not None]
    returns_incorrect = [l.actual_return_pct for l in logs if not l.was_correct and l.actual_return_pct is not None]
    
    avg_return_on_correct = sum(returns_correct) / len(returns_correct) if returns_correct else 0
    avg_loss_on_incorrect = sum(returns_incorrect) / len(returns_incorrect) if returns_incorrect else 0
    
    best_call = max(logs, key=lambda x: x.actual_return_pct if x.actual_return_pct else -999, default=None)
    worst_call = min(logs, key=lambda x: x.actual_return_pct if x.actual_return_pct else 999, default=None)
    
    return {
        "win_rate": win_rate,
        "total_predictions": total,
        "correct": correct,
        "avg_return_on_correct": avg_return_on_correct,
        "avg_loss_on_incorrect": avg_loss_on_incorrect,
        "best_call": {"ticker": best_call.ticker, "date": str(best_call.prediction_date), "return_pct": best_call.actual_return_pct} if best_call else None,
        "worst_call": {"ticker": worst_call.ticker, "date": str(worst_call.prediction_date), "return_pct": worst_call.actual_return_pct} if worst_call else None
    }

import yfinance as yf
from db.crud import get_unverified_predictions, update_verification
from db.models import SessionLocal
import datetime

async def verify_todays_predictions():
    db = SessionLocal()
    today = datetime.date.today()
    logs = get_unverified_predictions(db, today)
    
    if not logs:
        db.close()
        return
        
    tickers = [log.ticker for log in logs]
    data = yf.download(tickers, period="1d", group_by='ticker')
    
    for log in logs:
        try:
            df = data[log.ticker] if len(tickers) > 1 else data
            close_price = df['Close'].iloc[-1]
            
            actual_return_pct = ((close_price - log.entry_price) / log.entry_price) * 100
            
            was_correct = False
            if log.verdict == "BUY" and actual_return_pct > 0:
                was_correct = True
            elif log.verdict == "SELL" and actual_return_pct < 0:
                was_correct = True
                
            update_verification(db, log.id, float(close_price), float(actual_return_pct), was_correct, datetime.datetime.utcnow())
        except Exception as e:
            print(f"Failed to verify {log.ticker}: {e}")
            
    db.close()

import yfinance as yf
import pandas as pd
import numpy as np

# Mocking compute_stock_score since prediction_scorer.py implementation details were omitted
def compute_stock_score(row):
    # Dummy logic: Buy if close > open, Sell otherwise
    return "BUY" if row['Close'] > row['Open'] else "SELL"

def run_backtest(tickers: list[str], start_date: str, end_date: str, strategy: str = "premarket_signals") -> dict:
    all_data = yf.download(tickers, start=start_date, end=end_date, group_by='ticker')
    
    equity_curve = []
    trades = []
    initial_capital = 100000.0
    capital = initial_capital
    
    # Flatten if single ticker
    if len(tickers) == 1:
        all_data = {tickers[0]: all_data}
    
    dates = all_data[tickers[0]].index if isinstance(all_data, dict) else all_data.index
    
    for date in dates:
        daily_pnl = 0
        for ticker in tickers:
            try:
                df = all_data[ticker] if isinstance(all_data, dict) else all_data[ticker]
                if date not in df.index: continue
                
                row = df.loc[date]
                verdict = compute_stock_score(row)
                
                if verdict == "BUY":
                    # Buy at open, sell at close
                    # Handle both scalar and pandas Series (from yfinance MultiIndex)
                    entry_val = row['Open']
                    exit_val = row['Close']
                    
                    if hasattr(entry_val, "item"):
                        entry = entry_val.item()
                    elif hasattr(entry_val, "iloc"):
                        entry = entry_val.iloc[0]
                    else:
                        entry = float(entry_val)
                        
                    if hasattr(exit_val, "item"):
                        exit = exit_val.item()
                    elif hasattr(exit_val, "iloc"):
                        exit = exit_val.iloc[0]
                    else:
                        exit = float(exit_val)
                        
                    pnl_pct = (exit - entry) / entry
                    trade_pnl = capital * 0.1 * pnl_pct # 10% allocation per trade
                    daily_pnl += trade_pnl
                    
                    trades.append({
                        "date": date.strftime("%Y-%m-%d"),
                        "ticker": ticker,
                        "action": "BUY",
                        "entry": float(entry),
                        "exit": float(exit),
                        "pnl_pct": float(pnl_pct * 100)
                    })
            except Exception:
                continue
                
        capital += daily_pnl
        equity_curve.append({"date": date.strftime("%Y-%m-%d"), "value": float(capital)})
        
    total_return_pct = (capital - initial_capital) / initial_capital * 100
    winning_trades = [t for t in trades if t['pnl_pct'] > 0]
    win_rate = len(winning_trades) / len(trades) * 100 if trades else 0
    
    # Approximate Sharpe
    daily_returns = pd.Series([e['value'] for e in equity_curve]).pct_change().dropna()
    if daily_returns.empty or daily_returns.std() == 0:
        sharpe_ratio = 0.0
    else:
        sharpe_ratio = daily_returns.mean() / daily_returns.std() * np.sqrt(252)
        
    # Max Drawdown
    cummax = pd.Series([e['value'] for e in equity_curve]).cummax()
    drawdown = (pd.Series([e['value'] for e in equity_curve]) - cummax) / cummax
    max_drawdown = drawdown.min() * 100 if not drawdown.empty else 0.0
    
    # Safe float conversions for JSON
    sharpe_ratio = 0.0 if pd.isna(sharpe_ratio) or np.isinf(sharpe_ratio) else float(sharpe_ratio)
    max_drawdown = 0.0 if pd.isna(max_drawdown) or np.isinf(max_drawdown) else float(max_drawdown)
    
    return {
        "tickers": tickers,
        "start_date": start_date,
        "end_date": end_date,
        "total_return_pct": float(total_return_pct),
        "win_rate": float(win_rate),
        "sharpe_ratio": sharpe_ratio,
        "max_drawdown": max_drawdown,
        "total_trades": len(trades),
        "profitable_trades": len(winning_trades),
        "equity_curve": equity_curve,
        "trades": trades
    }

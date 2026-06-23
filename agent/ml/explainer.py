import pandas as pd
import numpy as np
import lightgbm as lgb
import shap
import joblib
import os

os.makedirs("./models", exist_ok=True)

def train_explainer(historical_data: pd.DataFrame) -> shap.Explainer:
    features = ['rsi', 'macd_signal', 'volume_ratio', 'fii_net', 'sentiment_score', 'dow_futures_pct', 'pcr', 'vix']
    
    X = historical_data[features]
    y = (historical_data['next_day_return'] > 0).astype(int)
    
    model = lgb.LGBMClassifier(n_estimators=100, random_state=42)
    model.fit(X, y)
    
    explainer = shap.TreeExplainer(model)
    
    joblib.dump(model, "./models/lgbm_scorer.pkl")
    with open("./models/shap_explainer.pkl", "wb") as f:
        joblib.dump(explainer, f)
        
    return explainer

def explain_prediction(ticker: str, ticker_features: dict) -> dict:
    try:
        model = joblib.load("./models/lgbm_scorer.pkl")
        with open("./models/shap_explainer.pkl", "rb") as f:
            explainer = joblib.load(f)
    except FileNotFoundError:
        return {"error": "Models not trained yet"}
        
    features = ['rsi', 'macd_signal', 'volume_ratio', 'fii_net', 'sentiment_score', 'dow_futures_pct', 'pcr', 'vix']
    X_pred = pd.DataFrame([ticker_features], columns=features).fillna(0)
    
    shap_vals = explainer.shap_values(X_pred)[1] if isinstance(explainer.shap_values(X_pred), list) else explainer.shap_values(X_pred)
    shap_vals = shap_vals[0]
    
    expected_value = explainer.expected_value[1] if isinstance(explainer.expected_value, list) else explainer.expected_value
    pred_proba = model.predict_proba(X_pred)[0][1]
    
    verdict = "BUY" if pred_proba > 0.6 else ("SELL" if pred_proba < 0.4 else "HOLD")
    
    contributions = []
    for feat, val, contrib in zip(features, X_pred.iloc[0], shap_vals):
        contributions.append({
            "feature": feat,
            "value": float(val),
            "contribution": float(contrib)
        })
        
    contributions.sort(key=lambda x: abs(x['contribution']), reverse=True)
    
    return {
        "ticker": ticker,
        "verdict": verdict,
        "shap_values": contributions,
        "base_value": float(expected_value),
        "prediction_proba": float(pred_proba)
    }

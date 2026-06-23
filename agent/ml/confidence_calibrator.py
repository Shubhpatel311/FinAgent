from typing import TypedDict, Literal

class CalibrationResult(TypedDict):
    confidence_level: Literal["high", "medium", "low", "very_low"]
    degraded: bool
    reasons: list[str]
    recommendation: str

HIGH_RISK_EVENTS = ["RBI policy", "Union Budget", "F&O expiry", "US Fed meeting", "CPI data"]

def check_india_vix(vix_value: float) -> tuple[bool, str]:
    if vix_value > 20:
        return True, "India VIX above 20 — elevated market fear"
    if vix_value > 15:
        return True, "India VIX elevated — moderate caution"
    return False, ""

def check_macro_events(events_today: list[str]) -> tuple[bool, str]:
    for event in events_today:
        if any(hr.lower() in event.lower() for hr in HIGH_RISK_EVENTS):
            return True, f"High-impact event today: {event}"
    return False, ""

def check_global_gap(dow_futures_pct: float, sgx_nifty_pct: float) -> tuple[bool, str]:
    if abs(dow_futures_pct) > 1.5 or abs(sgx_nifty_pct) > 1.5:
        return True, "Extreme overnight move — gap risk high"
    return False, ""

def calibrate_confidence(vix: float, events_today: list[str], dow_futures_pct: float, sgx_nifty_pct: float, pcr: float) -> CalibrationResult:
    reasons = []
    
    vix_flag, vix_msg = check_india_vix(vix)
    if vix_flag: reasons.append(vix_msg)
        
    macro_flag, macro_msg = check_macro_events(events_today)
    if macro_flag: reasons.append(macro_msg)
        
    gap_flag, gap_msg = check_global_gap(dow_futures_pct, sgx_nifty_pct)
    if gap_flag: reasons.append(gap_msg)
        
    triggers = len(reasons)
    
    levels = ["high", "medium", "low", "very_low"]
    confidence_level = levels[min(triggers, 3)]
    
    degraded = triggers >= 2
    
    if degraded:
        recommendation = "Reduce position sizes. Avoid leveraged trades today. Predictions overridden to HOLD."
    else:
        recommendation = "Normal trading conditions. Follow signals with standard risk management."
        
    return {
        "confidence_level": confidence_level,
        "degraded": degraded,
        "reasons": reasons,
        "recommendation": recommendation
    }

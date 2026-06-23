# FinAgent — Autonomous Financial Reasoning & Data Agent

A production-grade multi-step financial research agent that retrieves live financial data, reasons over it using a grounded LLM, and outputs structured JSON reports with **zero hallucinated figures**.

## Architecture

```
POST /analyze → FastAPI → LangChain AgentExecutor → Tools → FinancialReport (JSON)
                                    ↓
                    ┌───────────────┼───────────────┐
                    │               │               │
              market_data.py   earnings.py   fund_balance.py
              (yfinance +      (SEC EDGAR)   (AMFI India)
              Alpha Vantage)
```

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set up environment variables
cp .env.example .env
# Edit .env with your API keys

# 3. Run the server
uvicorn main:app --reload --port 8000

# 4. Test the endpoint
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Compare recent performance of NVDA and MSFT",
    "tickers": ["NVDA", "MSFT"],
    "date_range": "1mo",
    "report_type": "comparison",
    "fund_codes": []
  }'

# 5. Run tests
pytest tests/ -v
```

## API Keys

| Service | URL | Free Tier |
|---|---|---|
| OpenRouter | [openrouter.ai](https://openrouter.ai) | Pay-per-token |
| Alpha Vantage | [alphavantage.co](https://www.alphavantage.co/support/#api-key) | 25 req/day |

## Anti-Hallucination Strategy

1. **Prompt Engineering** — System prompt forbids generating figures from memory
2. **Raw Data Snapshots** — Every tool response stored verbatim in the report
3. **Confidence Scoring** — Auto-degrades to "low" when tools fail
4. **Schema Enforcement** — Pydantic v2 validates all output fields

## Tech Stack

Python 3.11 • FastAPI • LangChain • OpenRouter (GPT-OSS 120B) • Pydantic v2 • tenacity • yfinance • SEC EDGAR • AMFI India

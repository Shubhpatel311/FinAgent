"""
pdf_exporter.py — PDF Report Generator (fpdf2)

Generates styled PDF reports from FinancialReport objects using fpdf2.
Pure Python, no system dependencies (no GTK3 required).
"""

from __future__ import annotations

import io
import logging
from typing import Any

from fpdf import FPDF

logger = logging.getLogger(__name__)


class FinReportPDF(FPDF):
    """Custom FPDF subclass with FinAgent branding."""

    def header(self):
        self.set_font("Helvetica", "B", 16)
        self.set_text_color(100, 108, 255)  # Brand purple
        self.cell(0, 10, "FinAgent Report", align="C", new_x="LMARGIN", new_y="NEXT")
        self.ln(4)
        self.set_draw_color(100, 108, 255)
        self.line(10, self.get_y(), 200, self.get_y())
        self.ln(6)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f"Page {self.page_no()}/{{nb}}", align="C")

    def section_title(self, title: str):
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(40, 40, 40)
        self.cell(0, 10, title, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)

    def body_text(self, text: str):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(60, 60, 60)
        self.multi_cell(0, 6, text)
        self.ln(4)

    def bullet_list(self, items: list[str], color: tuple = (60, 60, 60)):
        self.set_font("Helvetica", "", 10)
        self.set_text_color(*color)
        for item in items:
            self.cell(8)  # indent
            self.cell(4, 6, chr(8226))  # bullet
            self.multi_cell(0, 6, f"  {item}")
        self.ln(4)

    def confidence_badge(self, confidence: str):
        colors = {
            "high": (0, 200, 100),
            "medium": (255, 179, 0),
            "low": (255, 75, 75),
        }
        color = colors.get(confidence, (128, 128, 128))
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*color)
        self.cell(0, 8, f"Confidence: {confidence.upper()}", new_x="LMARGIN", new_y="NEXT")
        self.ln(4)


def export_report_pdf(report: dict[str, Any] | Any) -> bytes:
    """
    Generate a styled PDF from a FinancialReport.

    Args:
        report: A FinancialReport instance or dict with report fields.

    Returns:
        PDF file content as bytes.
    """
    # Accept either Pydantic model or dict
    if hasattr(report, "model_dump"):
        data = report.model_dump()
    elif isinstance(report, dict):
        data = report
    else:
        raise ValueError("report must be a FinancialReport or dict")

    pdf = FinReportPDF()
    pdf.alias_nb_pages()
    pdf.add_page()

    # ── Metadata ──
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(128, 128, 128)
    pdf.cell(0, 6, f"Generated: {data.get('date_generated', 'N/A')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, f"Query: {data.get('query', 'N/A')}", new_x="LMARGIN", new_y="NEXT")
    tickers = data.get("tickers", [])
    pdf.cell(0, 6, f"Tickers: {', '.join(tickers) if tickers else 'N/A'}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # ── Confidence ──
    pdf.confidence_badge(data.get("confidence", "medium"))

    # ── Trend Summary ──
    pdf.section_title("Trend Summary")
    pdf.body_text(data.get("trend_summary", "No summary available."))

    # ── Key Signals ──
    signals = data.get("key_signals", [])
    if signals:
        pdf.section_title("Key Signals")
        pdf.bullet_list(signals, color=(33, 150, 243))

    # ── Risk Flags ──
    flags = data.get("risk_flags", [])
    if flags:
        pdf.section_title("Risk Flags")
        pdf.bullet_list(flags, color=(255, 75, 75))

    # ── Data Sources ──
    sources = data.get("data_sources", [])
    if sources:
        pdf.section_title("Data Sources")
        pdf.bullet_list(sources, color=(128, 128, 128))

    # ── Forecast (if present) ──
    forecast = data.get("forecast")
    if forecast:
        pdf.section_title("Price Forecast")
        pdf.body_text(
            f"Ticker: {forecast.get('ticker', 'N/A')} | "
            f"Forecast Days: {forecast.get('forecast_days', 'N/A')} | "
            f"Trend: {forecast.get('trend_direction', 'N/A')}"
        )

    # ── Risk Metrics (if present) ──
    risk = data.get("risk_metrics")
    if risk:
        pdf.section_title("Risk Metrics")
        pdf.body_text(
            f"Sharpe Ratio: {risk.get('sharpe_ratio', 'N/A')} | "
            f"VaR 95%: {risk.get('var_95', 'N/A')} | "
            f"Max Drawdown: {risk.get('max_drawdown', 'N/A')}"
        )

    # Output to bytes
    output = pdf.output()
    if isinstance(output, str):
        return output.encode("latin-1")
    return bytes(output)

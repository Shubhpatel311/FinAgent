import React, { useState } from 'react';

const QueryPanel = ({ onSubmit, loading }) => {
  const [query, setQuery] = useState('Compare recent performance of NVDA and MSFT');
  const [tickers, setTickers] = useState('NVDA, MSFT');
  const [dateRange, setDateRange] = useState('1mo');
  const [reportType, setReportType] = useState('comparison');
  const [fundCodes, setFundCodes] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    const payload = {
      query,
      tickers: tickers.split(',').map(t => t.trim()).filter(Boolean),
      date_range: dateRange,
      report_type: reportType,
      fund_codes: fundCodes.split(',').map(f => f.trim()).filter(Boolean)
    };
    onSubmit(payload);
  };

  return (
    <div className="card">
      <h2>New Analysis</h2>
      <form onSubmit={handleSubmit}>
        <div>
          <label>Query</label>
          <textarea 
            value={query} 
            onChange={(e) => setQuery(e.target.value)}
            rows="3"
            required
          />
        </div>
        
        <div>
          <label>Tickers (comma separated)</label>
          <input 
            type="text" 
            value={tickers} 
            onChange={(e) => setTickers(e.target.value)} 
            required
          />
        </div>

        <div>
          <label>Date Range</label>
          <select value={dateRange} onChange={(e) => setDateRange(e.target.value)}>
            <option value="1mo">1 Month</option>
            <option value="3mo">3 Months</option>
            <option value="6mo">6 Months</option>
            <option value="1y">1 Year</option>
          </select>
        </div>

        <div>
          <label>Report Type</label>
          <select value={reportType} onChange={(e) => setReportType(e.target.value)}>
            <option value="comparison">Comparison</option>
            <option value="trend">Trend</option>
            <option value="risk_scan">Risk Scan</option>
          </select>
        </div>

        <div>
          <label>Mutual Fund Codes (optional)</label>
          <input 
            type="text" 
            value={fundCodes} 
            onChange={(e) => setFundCodes(e.target.value)} 
            placeholder="e.g. 119551"
          />
        </div>

        <button type="submit" disabled={loading}>
          {loading ? 'Analyzing...' : 'Run Analysis'}
        </button>
      </form>
    </div>
  );
};

export default QueryPanel;

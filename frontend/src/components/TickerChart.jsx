import React from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts';

const TickerChart = ({ raw_data_snapshot }) => {
  if (!raw_data_snapshot) return null;

  const marketDataKey = Object.keys(raw_data_snapshot).find(k => k.startsWith('get_market_data'));
  const earningsKey = Object.keys(raw_data_snapshot).find(k => k.startsWith('get_earnings_report'));

  const marketData = marketDataKey ? raw_data_snapshot[marketDataKey] : {};
  const earningsData = earningsKey ? raw_data_snapshot[earningsKey] : {};

  const tickers = Object.keys(marketData).filter(k => k !== 'source' && k !== 'error' && typeof marketData[k] === 'object');
  
  if (tickers.length === 0) return null;

  const chartData = tickers.map(ticker => ({
    name: ticker,
    pct_change: marketData[ticker]?.pct_change || 0,
    revenue_billions: (earningsData[ticker]?.revenue || 0) / 1e9
  }));

  return (
    <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
      <div className="card" style={{ flex: '1 1 300px', height: '300px' }}>
        <h4 style={{ margin: '0 0 1rem 0' }}>Performance (%)</h4>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData}>
            <XAxis dataKey="name" stroke="#888" />
            <YAxis stroke="#888" />
            <Tooltip contentStyle={{ backgroundColor: '#333', border: 'none' }} />
            <Bar dataKey="pct_change" fill="#8884d8" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="card" style={{ flex: '1 1 300px', height: '300px' }}>
        <h4 style={{ margin: '0 0 1rem 0' }}>Revenue (Billions)</h4>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData}>
            <XAxis dataKey="name" stroke="#888" />
            <YAxis stroke="#888" />
            <Tooltip contentStyle={{ backgroundColor: '#333', border: 'none' }} />
            <Bar dataKey="revenue_billions" fill="#82ca9d" />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

export default TickerChart;

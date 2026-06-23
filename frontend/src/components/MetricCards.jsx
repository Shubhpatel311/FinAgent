import React from 'react';

const MetricCards = ({ raw_data_snapshot }) => {
  if (!raw_data_snapshot) return null;

  const marketDataKey = Object.keys(raw_data_snapshot).find(k => k.startsWith('get_market_data'));
  const earningsKey = Object.keys(raw_data_snapshot).find(k => k.startsWith('get_earnings_report'));

  const marketData = marketDataKey ? raw_data_snapshot[marketDataKey] : {};
  const earningsData = earningsKey ? raw_data_snapshot[earningsKey] : {};

  // Extract tickers that actually have data
  const tickers = Object.keys(marketData).filter(k => k !== 'source' && k !== 'error' && typeof marketData[k] === 'object');

  if (tickers.length === 0) return null;

  return (
    <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap', marginBottom: '1rem' }}>
      {tickers.map(ticker => {
        const mData = marketData[ticker] || {};
        const eData = earningsData[ticker] || {};
        const pctChange = mData.pct_change || 0;
        
        return (
          <div key={ticker} className="card" style={{ flex: '1 1 200px', minWidth: '200px' }}>
            <h3 style={{ margin: '0 0 0.5rem 0' }}>{ticker}</h3>
            <div style={{ fontSize: '1.5rem', fontWeight: 'bold' }}>
              ${mData.current_price?.toFixed(2) || 'N/A'}
            </div>
            <div className={pctChange >= 0 ? 'text-green' : 'text-red'}>
              {pctChange >= 0 ? '▲' : '▼'} {Math.abs(pctChange).toFixed(2)}%
            </div>
            
            {eData.eps && (
              <div style={{ marginTop: '1rem', fontSize: '0.9rem', color: '#aaa' }}>
                EPS: ${eData.eps}
              </div>
            )}
            {eData.revenue && (
              <div style={{ fontSize: '0.9rem', color: '#aaa' }}>
                Rev: ${(eData.revenue / 1e9).toFixed(2)}B
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};

export default MetricCards;

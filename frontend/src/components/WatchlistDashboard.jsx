import React, { useState, useEffect } from 'react';

/**
 * WatchlistDashboard — Manage ticker watchlist and view alert timeline.
 * Loads/adds/removes tickers via /auth/watchlist endpoint.
 */
function WatchlistDashboard({ token }) {
  const [tickers, setTickers] = useState([]);
  const [newTicker, setNewTicker] = useState('');
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
  };

  // Load current watchlist
  useEffect(() => {
    if (!token) return;

    fetch('/auth/me', { headers })
      .then(res => res.json())
      .then(data => {
        setTickers(data.watchlist_tickers || []);
      })
      .catch(err => console.error('Failed to load watchlist:', err));

    // Load history for timeline
    fetch('/history')
      .then(res => res.json())
      .then(data => setHistory(data || []))
      .catch(err => console.error('Failed to load history:', err));
  }, [token]);

  const updateWatchlist = async (updatedTickers) => {
    try {
      const res = await fetch('/auth/watchlist', {
        method: 'PATCH',
        headers,
        body: JSON.stringify({ tickers: updatedTickers }),
      });
      const data = await res.json();
      setTickers(data.watchlist_tickers || updatedTickers);
    } catch (err) {
      console.error('Failed to update watchlist:', err);
    }
  };

  const addTicker = () => {
    const ticker = newTicker.trim().toUpperCase();
    if (!ticker || tickers.includes(ticker)) return;
    const updated = [...tickers, ticker];
    setNewTicker('');
    updateWatchlist(updated);
  };

  const removeTicker = (ticker) => {
    const updated = tickers.filter(t => t !== ticker);
    updateWatchlist(updated);
  };

  if (!token) {
    return (
      <div className="card" style={{ textAlign: 'center', color: '#888' }}>
        <p>Please log in to manage your watchlist.</p>
      </div>
    );
  }

  // Filter history to only show reports for watchlist tickers
  const relevantHistory = history.filter(report => {
    const reportTickers = report.tickers || [];
    return reportTickers.some(t => tickers.includes(t));
  });

  return (
    <div>
      <div className="card">
        <h3 style={{ margin: '0 0 1rem 0' }}>📋 Watchlist</h3>

        <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1rem' }}>
          <input
            value={newTicker}
            onChange={(e) => setNewTicker(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && addTicker()}
            placeholder="Add ticker (e.g., NVDA)"
            style={{ flex: 1, marginBottom: 0 }}
          />
          <button
            onClick={addTicker}
            style={{ background: '#646cff', color: '#fff', marginBottom: 0 }}
          >
            Add
          </button>
        </div>

        {tickers.length === 0 ? (
          <p style={{ color: '#666', fontSize: '0.9rem' }}>No tickers in watchlist.</p>
        ) : (
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {tickers.map(ticker => (
              <span
                key={ticker}
                className="badge"
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.4rem',
                  background: 'rgba(100,108,255,0.15)',
                  color: '#646cff',
                  padding: '0.3rem 0.6rem',
                }}
              >
                {ticker}
                <button
                  onClick={() => removeTicker(ticker)}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: '#ff4b4b',
                    cursor: 'pointer',
                    padding: 0,
                    fontSize: '1rem',
                    lineHeight: 1,
                  }}
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Alert Timeline */}
      <div className="card">
        <h3 style={{ margin: '0 0 1rem 0' }}>🕐 Alert Timeline</h3>
        {relevantHistory.length === 0 ? (
          <p style={{ color: '#666', fontSize: '0.9rem' }}>
            No alerts for your watchlist tickers yet.
          </p>
        ) : (
          <div>
            {relevantHistory.slice(0, 10).map((report, i) => (
              <div
                key={i}
                style={{
                  borderLeft: `3px solid ${
                    report.confidence === 'high' ? '#00e676' :
                    report.confidence === 'medium' ? '#ffb300' : '#ff4b4b'
                  }`,
                  paddingLeft: '0.75rem',
                  marginBottom: '0.75rem',
                }}
              >
                <div style={{ fontSize: '0.8rem', color: '#888' }}>
                  {report.date_generated || 'N/A'}
                </div>
                <div style={{ fontSize: '0.9rem', fontWeight: 500 }}>
                  {(report.tickers || []).join(', ')}
                </div>
                <div style={{ fontSize: '0.85rem', color: '#aaa' }}>
                  {(report.key_signals || []).slice(0, 2).join(' • ') || 'No signals'}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default WatchlistDashboard;

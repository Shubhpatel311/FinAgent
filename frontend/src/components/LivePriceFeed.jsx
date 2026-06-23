import React, { useState, useEffect, useRef } from 'react';

/**
 * LivePriceFeed — WebSocket-based real-time price ticker.
 *
 * Connects to /ws/prices?tickers=... and displays live price updates
 * with percentage change badges. Auto-reconnects after 3s on disconnect.
 */
function LivePriceFeed({ tickers = [] }) {
  const [prices, setPrices] = useState({});
  const [connected, setConnected] = useState(false);
  const wsRef = useRef(null);
  const reconnectTimer = useRef(null);

  const connectWs = () => {
    if (!tickers.length) return;

    const tickerParam = tickers.join(',');
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/prices?tickers=${tickerParam}`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
      console.log('[LivePriceFeed] Connected');
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'price_update') {
          setPrices(prev => ({
            ...prev,
            [data.ticker]: {
              price: data.price,
              change_pct: data.change_pct,
              timestamp: data.timestamp,
            },
          }));
        }
      } catch (e) {
        console.error('[LivePriceFeed] Parse error:', e);
      }
    };

    ws.onclose = () => {
      setConnected(false);
      console.log('[LivePriceFeed] Disconnected — reconnecting in 3s');
      reconnectTimer.current = setTimeout(connectWs, 3000);
    };

    ws.onerror = (err) => {
      console.error('[LivePriceFeed] Error:', err);
      ws.close();
    };
  };

  useEffect(() => {
    connectWs();
    return () => {
      if (wsRef.current) wsRef.current.close();
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
    };
  }, [tickers.join(',')]);

  if (!tickers.length) return null;

  return (
    <div className="card" style={{ marginBottom: '1rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
        <h3 style={{ margin: 0 }}>Live Prices</h3>
        <span style={{
          display: 'inline-block',
          width: 8,
          height: 8,
          borderRadius: '50%',
          background: connected ? '#00e676' : '#ff4b4b',
          boxShadow: connected ? '0 0 6px #00e676' : '0 0 6px #ff4b4b',
        }} title={connected ? 'Connected' : 'Disconnected'} />
      </div>

      <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
        {tickers.map(ticker => {
          const data = prices[ticker.toUpperCase()];
          const pct = data?.change_pct ?? 0;
          const isPositive = pct >= 0;

          return (
            <div
              key={ticker}
              style={{
                flex: '1 1 140px',
                background: '#222',
                borderRadius: 8,
                padding: '0.75rem 1rem',
                border: '1px solid #333',
                textAlign: 'center',
              }}
            >
              <div style={{ fontWeight: 600, fontSize: '0.9rem', color: '#999', marginBottom: 4 }}>
                {ticker.toUpperCase()}
              </div>
              <div style={{ fontSize: '1.4rem', fontWeight: 700, color: '#fff' }}>
                {data ? `$${data.price.toLocaleString()}` : '—'}
              </div>
              {data && (
                <span
                  className="badge"
                  style={{
                    marginTop: 6,
                    background: isPositive ? 'rgba(0,230,118,0.15)' : 'rgba(255,75,75,0.15)',
                    color: isPositive ? '#00e676' : '#ff4b4b',
                    fontWeight: 600,
                  }}
                >
                  {isPositive ? '+' : ''}{pct.toFixed(2)}%
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default LivePriceFeed;

import React, { useEffect, useState } from 'react';
import MetricCards from './MetricCards';
import TickerChart from './TickerChart';
import SignalsList from './SignalsList';
import RiskFlags from './RiskFlags';
import SourceBadges from './SourceBadges';

const ReportHistory = () => {
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [expandedId, setExpandedId] = useState(null);

  useEffect(() => {
    const fetchHistory = async () => {
      try {
        const res = await fetch('/history');
        if (!res.ok) throw new Error('Failed to fetch history');
        const data = await res.json();
        setHistory(data);
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    };

    fetchHistory();
  }, []);

  if (loading) return <div>Loading report history...</div>;
  if (error) return <div style={{ color: 'red' }}>Error: {error}</div>;

  if (history.length === 0) {
    return (
      <div className="card" style={{ textAlign: 'center', padding: '2rem' }}>
        <h2>No Reports Yet</h2>
        <p style={{ color: '#aaa' }}>Run a New Analysis to generate and save your first report!</p>
      </div>
    );
  }

  return (
    <div>
      <h2 style={{ borderBottom: '1px solid #444', paddingBottom: '0.5rem', marginBottom: '1.5rem' }}>
        Historical Reports
      </h2>
      
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {history.map((report) => (
          <div key={report.db_id} className="card" style={{ padding: '1rem', background: 'rgba(255,255,255,0.02)' }}>
            <div 
              style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', cursor: 'pointer' }}
              onClick={() => setExpandedId(expandedId === report.db_id ? null : report.db_id)}
            >
              <div>
                <h3 style={{ margin: '0 0 0.5rem 0' }}>Query: {report.query}</h3>
                <div style={{ fontSize: '0.85rem', color: '#aaa', display: 'flex', gap: '1rem' }}>
                  <span><strong>Date:</strong> {new Date(report.date_generated).toLocaleString()}</span>
                  <span><strong>Tickers:</strong> {report.tickers?.join(', ')}</span>
                  <span>
                    <strong>Confidence:</strong> 
                    <span style={{ 
                      marginLeft: '0.5rem',
                      color: report.confidence === 'high' ? '#4caf50' : report.confidence === 'medium' ? '#ffeb3b' : '#f44336'
                    }}>
                      {report.confidence?.toUpperCase()}
                    </span>
                  </span>
                </div>
              </div>
              <div style={{ fontSize: '1.5rem', color: '#666' }}>
                {expandedId === report.db_id ? '▲' : '▼'}
              </div>
            </div>

            {expandedId === report.db_id && (
              <div style={{ marginTop: '2rem', borderTop: '1px solid #333', paddingTop: '1.5rem' }}>
                <MetricCards raw_data_snapshot={report.raw_data_snapshot} />
                <TickerChart raw_data_snapshot={report.raw_data_snapshot} />
                
                <div className="card" style={{ background: 'rgba(0,0,0,0.2)' }}>
                  <h4 style={{ margin: '0 0 1rem 0' }}>Trend Summary</h4>
                  <p style={{ whiteSpace: 'pre-wrap' }}>{report.trend_summary}</p>
                </div>

                <div style={{ display: 'flex', gap: '1rem', flexWrap: 'wrap' }}>
                  <div style={{ flex: '1 1 300px' }}>
                    <SignalsList key_signals={report.key_signals} />
                  </div>
                  <div style={{ flex: '1 1 300px' }}>
                    <RiskFlags risk_flags={report.risk_flags} confidence={report.confidence} />
                  </div>
                </div>

                <SourceBadges data_sources={report.data_sources} />
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

export default ReportHistory;

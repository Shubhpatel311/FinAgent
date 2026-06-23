import React, { useState } from 'react';
import QueryPanel from './components/QueryPanel';
import MetricCards from './components/MetricCards';
import TickerChart from './components/TickerChart';
import SignalsList from './components/SignalsList';
import RiskFlags from './components/RiskFlags';
import SourceBadges from './components/SourceBadges';
import RawDataDrawer from './components/RawDataDrawer';
import ReportHistory from './components/ReportHistory';
import IngestPanel from './components/IngestPanel';
import PendingReviews from './components/PendingReviews';
import AccuracyDashboard from './components/AccuracyDashboard';
import { runAnalysis, runAnalysisStream } from './api';

function App() {
  const [activeTab, setActiveTab] = useState('new'); // new, history, pending
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [streamLog, setStreamLog] = useState([]);
  const [error, setError] = useState(null);

  const handleAnalyze = async (payload) => {
    setLoading(true);
    setReport(null);
    setStreamLog([]);
    setError(null);

    try {
      // For Upgrade 1 we are asked to use runAnalysisStream, but since the backend stream endpoint
      // isn't implemented until Upgrade 5, we will fallback to standard runAnalysis if stream fails.
      try {
        await runAnalysisStream(payload, (data) => {
          if (data.type === 'complete') {
            setReport(data.report);
          } else if (data.type === 'paused') {
            alert('Agent paused for human review! Redirecting to the Pending Reviews tab.');
            setActiveTab('pending');
          } else {
            setStreamLog(prev => [...prev, data]);
          }
        });
      } catch (streamErr) {
        console.warn('Streaming endpoint failed (perhaps not implemented yet). Falling back to standard POST /analyze', streamErr);
        const data = await runAnalysis(payload);
        if (data.status === 'paused') {
          alert('Agent paused for human review! Redirecting to the Pending Reviews tab.');
          setActiveTab('pending');
        } else {
          setReport(data);
        }
      }
    } catch (err) {
      console.error(err);
      setError(err.message || 'An error occurred during analysis');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h1 style={{ textAlign: 'center', marginBottom: '2rem' }}>FinAgent Dashboard</h1>
      
      <div style={{ display: 'flex', gap: '1rem', marginBottom: '2rem', borderBottom: '1px solid #333', paddingBottom: '1rem' }}>
        <button 
          style={{ background: activeTab === 'new' ? '#646cff' : 'transparent' }}
          onClick={() => setActiveTab('new')}
        >
          New Analysis
        </button>
        <button 
          style={{ background: activeTab === 'ingest' ? '#646cff' : 'transparent' }}
          onClick={() => setActiveTab('ingest')}
        >
          RAG Ingestion
        </button>
        <button 
          style={{ background: activeTab === 'history' ? '#646cff' : 'transparent' }}
          onClick={() => setActiveTab('history')}
        >
          History
        </button>
        <button 
          style={{ background: activeTab === 'pending' ? '#646cff' : 'transparent' }}
          onClick={() => setActiveTab('pending')}
        >
          Pending Reviews
        </button>
        <button 
          style={{ background: activeTab === 'accuracy' ? '#10b981' : 'transparent', color: activeTab === 'accuracy' ? 'white' : 'inherit' }}
          onClick={() => setActiveTab('accuracy')}
        >
          ML Accuracy
        </button>
      </div>

      {error && (
        <div className="card text-red" style={{ borderColor: '#ff4b4b' }}>
          <strong>Error: </strong> {error}
        </div>
      )}

      {activeTab === 'new' && (
        <div>
          <QueryPanel onSubmit={handleAnalyze} loading={loading} />
          
          {streamLog.length > 0 && !report && (
            <div className="card">
              <h3>Live Execution Log</h3>
              <ul style={{ fontFamily: 'monospace', fontSize: '0.9rem', color: '#aaa' }}>
                {streamLog.map((log, i) => (
                  <li key={i}>[{log.type}] {log.tool ? `Calling ${log.tool}...` : JSON.stringify(log)}</li>
                ))}
              </ul>
            </div>
          )}

          {report && (
            <div style={{ marginTop: '2rem' }}>
              <h2 style={{ borderBottom: '1px solid #444', paddingBottom: '0.5rem' }}>Analysis Results</h2>
              
              <MetricCards raw_data_snapshot={report.raw_data_snapshot} />
              
              <TickerChart raw_data_snapshot={report.raw_data_snapshot} />
              
              <div className="card">
                <h3 style={{ margin: '0 0 1rem 0' }}>Trend Summary</h3>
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
              <RawDataDrawer raw_data_snapshot={report.raw_data_snapshot} />
            </div>
          )}
        </div>
      )}

      {activeTab === 'ingest' && (
        <div style={{ maxWidth: '600px', margin: '0 auto' }}>
          <IngestPanel />
        </div>
      )}

      {activeTab === 'history' && <ReportHistory />}

      {activeTab === 'pending' && (
        <div style={{ maxWidth: '800px', margin: '0 auto' }}>
          <PendingReviews />
        </div>
      )}

      {activeTab === 'accuracy' && (
        <div style={{ maxWidth: '1000px', margin: '0 auto' }}>
          <AccuracyDashboard />
        </div>
      )}
    </div>
  );
}

export default App;

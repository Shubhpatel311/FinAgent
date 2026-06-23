import React, { useState } from 'react';
import { ingestDocument } from '../api';

const IngestPanel = () => {
  const [filePath, setFilePath] = useState('');
  const [ticker, setTicker] = useState('');
  const [docType, setDocType] = useState('10-K');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setResult(null);
    setError(null);

    try {
      const data = await ingestDocument({
        file_path: filePath,
        ticker: ticker.toUpperCase(),
        doc_type: docType
      });
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="card">
      <h2>Ingest Financial Document (RAG)</h2>
      <p style={{ color: '#aaa', fontSize: '0.9rem', marginBottom: '1rem' }}>
        Provide the absolute local path to a PDF file on your computer to add it to the agent's knowledge base.
      </p>
      <form onSubmit={handleSubmit}>
        <div>
          <label>Absolute File Path (e.g. C:\Users\Admin\Desktop\report.pdf)</label>
          <input 
            type="text" 
            value={filePath} 
            onChange={(e) => setFilePath(e.target.value)}
            placeholder="C:\path\to\document.pdf"
            required
          />
        </div>
        
        <div>
          <label>Ticker Symbol</label>
          <input 
            type="text" 
            value={ticker} 
            onChange={(e) => setTicker(e.target.value)} 
            placeholder="e.g. NVDA"
            required
          />
        </div>

        <div>
          <label>Document Type</label>
          <select value={docType} onChange={(e) => setDocType(e.target.value)}>
            <option value="10-K">10-K (Annual Report)</option>
            <option value="10-Q">10-Q (Quarterly Report)</option>
            <option value="8-K">8-K (Current Report)</option>
            <option value="Earnings Call">Earnings Call Transcript</option>
            <option value="Other">Other</option>
          </select>
        </div>

        <button type="submit" disabled={loading} style={{ background: '#2196f3', color: 'white' }}>
          {loading ? 'Ingesting PDF...' : 'Ingest Document'}
        </button>
      </form>

      {error && (
        <div style={{ marginTop: '1rem', color: '#ff4b4b', background: 'rgba(255,75,75,0.1)', padding: '1rem', borderRadius: '4px' }}>
          <strong>Error: </strong> {error}
        </div>
      )}

      {result && (
        <div style={{ marginTop: '1rem', color: '#00e676', background: 'rgba(0,230,118,0.1)', padding: '1rem', borderRadius: '4px' }}>
          <strong>Success!</strong> Successfully ingested <strong>{result.chunks_stored} chunks</strong> of data for {result.ticker}. The agent can now use this context in analysis!
        </div>
      )}
    </div>
  );
};

export default IngestPanel;

import React from 'react';

const SourceBadges = ({ data_sources }) => {
  if (!data_sources || data_sources.length === 0) return null;

  return (
    <div style={{ marginBottom: '1rem' }}>
      <h4 style={{ margin: '0 0 0.5rem 0', fontSize: '0.9rem', color: '#aaa' }}>Data Sources</h4>
      <div>
        {data_sources.map((source, idx) => (
          <span key={idx} className="badge" style={{ backgroundColor: '#444' }}>
            {source}
          </span>
        ))}
      </div>
    </div>
  );
};

export default SourceBadges;

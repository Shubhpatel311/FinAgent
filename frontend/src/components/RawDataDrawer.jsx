import React, { useState } from 'react';

const RawDataDrawer = ({ raw_data_snapshot }) => {
  const [expanded, setExpanded] = useState(false);

  if (!raw_data_snapshot) return null;

  return (
    <div className="card">
      <div 
        style={{ display: 'flex', justifyContent: 'space-between', cursor: 'pointer' }}
        onClick={() => setExpanded(!expanded)}
      >
        <h4 style={{ margin: 0 }}>Raw Data Snapshot</h4>
        <span>{expanded ? '▼' : '▶'}</span>
      </div>
      
      {expanded && (
        <pre style={{ 
          background: '#111', 
          padding: '1rem', 
          borderRadius: '4px',
          overflowX: 'auto',
          fontSize: '0.8rem',
          marginTop: '1rem'
        }}>
          {JSON.stringify(raw_data_snapshot, null, 2)}
        </pre>
      )}
    </div>
  );
};

export default RawDataDrawer;

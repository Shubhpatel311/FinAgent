import React from 'react';
import { AlertTriangle, ShieldCheck } from 'lucide-react';

const RiskFlags = ({ risk_flags, confidence }) => {
  let badgeColor = '#ff4b4b'; // low
  if (confidence === 'high') badgeColor = '#00e676';
  else if (confidence === 'medium') badgeColor = '#ffb300';

  return (
    <div className="card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <h3 style={{ margin: 0 }}>Risk Flags</h3>
        <span className="badge" style={{ backgroundColor: badgeColor, color: '#000' }}>
          Confidence: {confidence.toUpperCase()}
        </span>
      </div>

      {!risk_flags || risk_flags.length === 0 ? (
        <div style={{ display: 'flex', alignItems: 'center', color: '#00e676' }}>
          <ShieldCheck size={20} style={{ marginRight: '8px' }} />
          <span>No major risks flagged by the agent.</span>
        </div>
      ) : (
        <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
          {risk_flags.map((flag, idx) => (
            <li key={idx} style={{ marginBottom: '0.5rem', display: 'flex', alignItems: 'flex-start', color: '#ffb300' }}>
              <AlertTriangle size={16} style={{ marginRight: '8px', flexShrink: 0, marginTop: '2px' }} />
              <span>{flag}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};

export default RiskFlags;

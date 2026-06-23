import React from 'react';

const SignalsList = ({ key_signals }) => {
  if (!key_signals || key_signals.length === 0) return null;

  return (
    <div className="card">
      <h3 style={{ margin: '0 0 1rem 0' }}>Key Signals</h3>
      <ul style={{ listStyle: 'none', padding: 0, margin: 0 }}>
        {key_signals.map((signal, idx) => {
          let dotColor = '#888';
          const lower = signal.toLowerCase();
          if (lower.includes('price') || lower.includes('return')) dotColor = '#2196f3'; // blue
          else if (lower.includes('earning') || lower.includes('revenue') || lower.includes('eps')) dotColor = '#ffb300'; // amber
          
          if (lower.includes('outperform') || lower.includes('growth') || lower.includes('positive')) dotColor = '#00e676'; // green
          else if (lower.includes('decline') || lower.includes('underperform') || lower.includes('negative')) dotColor = '#ff4b4b'; // red

          return (
            <li key={idx} style={{ marginBottom: '0.5rem', display: 'flex', alignItems: 'flex-start' }}>
              <span style={{ color: dotColor, marginRight: '8px', fontSize: '1.2rem', lineHeight: '1rem' }}>•</span>
              <span>{signal}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
};

export default SignalsList;

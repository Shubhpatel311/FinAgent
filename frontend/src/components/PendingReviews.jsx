import React, { useEffect, useState } from 'react';

const PendingReviews = () => {
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState('');
  const [processingId, setProcessingId] = useState(null);
  const [error, setError] = useState(null);

  const fetchReviews = async () => {
    try {
      const res = await fetch('/pending-reviews');
      const data = await res.json();
      setReviews(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReviews();
    const interval = setInterval(fetchReviews, 5000); // poll every 5s
    return () => clearInterval(interval);
  }, []);

  const handleResume = async (threadId, isApproval) => {
    setProcessingId(threadId);
    try {
      const payload = isApproval ? "All data looks good. Proceed to final report." : feedback;
      const res = await fetch(`/resume/${threadId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ feedback: payload })
      });
      
      if (!res.ok) throw new Error("Failed to resume graph");
      
      setFeedback('');
      fetchReviews();
      alert("Agent resumed successfully! Check the History tab shortly for the final report.");
    } catch (err) {
      setError(err.message);
    } finally {
      setProcessingId(null);
    }
  };

  if (loading) return <div>Loading pending reviews...</div>;

  return (
    <div className="card">
      <h2>Pending Human Reviews (LangGraph)</h2>
      <p style={{ color: '#aaa' }}>
        When the agent encounters errors or missing data, it pauses execution and waits here for your instructions.
      </p>

      {error && <div style={{ color: 'red' }}>Error: {error}</div>}

      {reviews.length === 0 ? (
        <div style={{ padding: '2rem', textAlign: 'center', background: 'rgba(255,255,255,0.05)', borderRadius: '8px' }}>
          No pending reviews. The agent is either idle or fully confident!
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {reviews.map(rev => (
            <div key={rev.thread_id} style={{ border: '1px solid #444', padding: '1rem', borderRadius: '8px' }}>
              <h3>Thread: {rev.thread_id.substring(0, 8)}...</h3>
              <p><strong>Query:</strong> {rev.query}</p>
              <p style={{ color: '#ffb74d' }}><strong>Reason:</strong> {rev.reason}</p>
              
              <div style={{ marginTop: '1rem' }}>
                <textarea 
                  placeholder="Provide instructions to the agent (e.g. 'Ignore the yfinance error and estimate based on previous quarter')"
                  style={{ width: '100%', padding: '0.5rem', marginBottom: '0.5rem', minHeight: '60px' }}
                  onChange={(e) => setFeedback(e.target.value)}
                />
                <div style={{ display: 'flex', gap: '1rem' }}>
                  <button 
                    onClick={() => handleResume(rev.thread_id, true)} 
                    disabled={processingId === rev.thread_id}
                    style={{ background: '#4caf50', color: 'white' }}
                  >
                    {processingId === rev.thread_id ? 'Resuming...' : 'Approve As Is'}
                  </button>
                  <button 
                    onClick={() => handleResume(rev.thread_id, false)} 
                    disabled={processingId === rev.thread_id || !feedback.trim()}
                    style={{ background: '#ff9800', color: 'white' }}
                  >
                    {processingId === rev.thread_id ? 'Resuming...' : 'Send Feedback & Resume'}
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default PendingReviews;

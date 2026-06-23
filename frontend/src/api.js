export const runAnalysis = async (payload) => {
  const response = await fetch('/analyze', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!response.ok) throw new Error('Analysis failed');
  return response.json();
};

export const ingestDocument = async (payload) => {
  const response = await fetch('/ingest', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Ingestion failed');
  }
  return response.json();
};

export const runAnalysisStream = async (payload, onChunk) => {
  const response = await fetch('/analyze/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });
  
  if (!response.ok) throw new Error('Stream failed');
  
  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n\n');
    buffer = lines.pop(); // Keep the last incomplete part

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          const data = JSON.parse(line.substring(6));
          onChunk(data);
        } catch (e) {
          console.error('Error parsing stream data', e);
        }
      }
    }
  }
};

export const getHistory = async () => {
  const response = await fetch('/history');
  if (!response.ok) throw new Error('Failed to fetch history');
  return response.json();
};

export const getReport = async (id) => {
  const response = await fetch(`/history/${id}`);
  if (!response.ok) throw new Error('Failed to fetch report');
  return response.json();
};

export const resumeReview = async (threadId, decision) => {
  const response = await fetch(`/resume/${threadId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(decision)
  });
  if (!response.ok) throw new Error('Failed to resume review');
  return response.json();
};

export const getPendingReviews = async () => {
  const response = await fetch('/pending-reviews');
  if (!response.ok) throw new Error('Failed to fetch pending reviews');
  return response.json();
};

import React, { useState, useRef } from 'react';

/**
 * ChatFollowUp — Follow-up chat panel grounded in report context.
 * Uses SSE streaming from /chat/followup.
 * System prompt: "Answer ONLY from the report data provided."
 */
function ChatFollowUp({ reportId }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const abortRef = useRef(null);

  const sendMessage = async () => {
    if (!input.trim() || streaming) return;

    const userMsg = input.trim();
    setInput('');
    setMessages(prev => [...prev, { role: 'user', content: userMsg }]);
    setStreaming(true);

    let assistantContent = '';
    setMessages(prev => [...prev, { role: 'assistant', content: '' }]);

    try {
      const res = await fetch('/chat/followup', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ report_id: reportId, message: userMsg }),
      });

      if (!res.ok) throw new Error('Chat request failed');

      const reader = res.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n\n');
        buffer = lines.pop();

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.substring(6));
              if (data.type === 'chunk') {
                assistantContent += data.content;
                setMessages(prev => {
                  const updated = [...prev];
                  updated[updated.length - 1] = { role: 'assistant', content: assistantContent };
                  return updated;
                });
              }
            } catch (e) {}
          }
        }
      }
    } catch (err) {
      setMessages(prev => {
        const updated = [...prev];
        updated[updated.length - 1] = { role: 'assistant', content: `Error: ${err.message}` };
        return updated;
      });
    } finally {
      setStreaming(false);
    }
  };

  if (!reportId) return null;

  return (
    <div className="card" style={{ marginTop: '1rem' }}>
      <h3 style={{ margin: '0 0 1rem 0' }}>💬 Follow-Up Chat</h3>
      <p style={{ fontSize: '0.8rem', color: '#888', marginBottom: '0.75rem' }}>
        Ask questions grounded in this report. The AI will only use data from the report.
      </p>

      <div style={{
        maxHeight: 300,
        overflowY: 'auto',
        background: '#111',
        borderRadius: 6,
        padding: '0.75rem',
        marginBottom: '0.75rem',
      }}>
        {messages.length === 0 && (
          <p style={{ color: '#555', fontSize: '0.9rem', textAlign: 'center' }}>
            No messages yet. Ask a follow-up question about the report.
          </p>
        )}
        {messages.map((msg, i) => (
          <div
            key={i}
            style={{
              marginBottom: '0.5rem',
              padding: '0.5rem 0.75rem',
              borderRadius: 6,
              background: msg.role === 'user' ? 'rgba(100,108,255,0.15)' : 'rgba(255,255,255,0.05)',
              borderLeft: msg.role === 'user' ? '3px solid #646cff' : '3px solid #444',
            }}
          >
            <span style={{ fontSize: '0.75rem', color: '#888' }}>
              {msg.role === 'user' ? 'You' : 'FinAgent'}
            </span>
            <p style={{ margin: '4px 0 0', whiteSpace: 'pre-wrap', fontSize: '0.9rem' }}>
              {msg.content || (streaming && msg.role === 'assistant' ? '...' : '')}
            </p>
          </div>
        ))}
      </div>

      <div style={{ display: 'flex', gap: '0.5rem' }}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
          placeholder="Ask a follow-up question..."
          style={{ flex: 1, marginBottom: 0 }}
          disabled={streaming}
        />
        <button
          onClick={sendMessage}
          disabled={streaming || !input.trim()}
          style={{ background: '#646cff', color: '#fff', marginBottom: 0 }}
        >
          {streaming ? '...' : 'Send'}
        </button>
      </div>
    </div>
  );
}

export default ChatFollowUp;

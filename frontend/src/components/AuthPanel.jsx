import React, { useState } from 'react';

/**
 * AuthPanel — Login/Register form component.
 * JWT token is stored in memory (not localStorage) for security.
 */
function AuthPanel({ onAuth, token }) {
  const [mode, setMode] = useState('login'); // login | register
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    const endpoint = mode === 'login' ? '/auth/login' : '/auth/register';

    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });

      const data = await res.json();

      if (!res.ok) {
        throw new Error(data.detail || 'Authentication failed');
      }

      if (mode === 'login') {
        onAuth(data.access_token);
      } else {
        // Auto-login after registration
        setMode('login');
        const loginRes = await fetch('/auth/login', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, password }),
        });
        const loginData = await loginRes.json();
        if (loginRes.ok) {
          onAuth(loginData.access_token);
        }
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (token) {
    return (
      <div className="card" style={{ textAlign: 'center' }}>
        <p style={{ color: '#00e676' }}>✓ Authenticated</p>
        <button onClick={() => onAuth(null)} style={{ fontSize: '0.85rem' }}>
          Logout
        </button>
      </div>
    );
  }

  return (
    <div className="card" style={{ maxWidth: 400, margin: '0 auto' }}>
      <h3 style={{ margin: '0 0 1rem 0' }}>
        {mode === 'login' ? 'Login' : 'Register'}
      </h3>

      {error && (
        <div style={{ color: '#ff4b4b', marginBottom: '0.75rem', fontSize: '0.9rem' }}>
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit}>
        <label style={{ fontSize: '0.85rem', color: '#999' }}>Email</label>
        <input
          type="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
          required
        />

        <label style={{ fontSize: '0.85rem', color: '#999' }}>Password</label>
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Min 6 characters"
          required
          minLength={6}
        />

        <button
          type="submit"
          disabled={loading}
          style={{ width: '100%', background: '#646cff', color: '#fff', marginTop: '0.5rem' }}
        >
          {loading ? 'Please wait...' : mode === 'login' ? 'Login' : 'Register'}
        </button>
      </form>

      <p style={{ textAlign: 'center', marginTop: '1rem', fontSize: '0.85rem', color: '#999' }}>
        {mode === 'login' ? (
          <>Don't have an account? <a href="#" onClick={(e) => { e.preventDefault(); setMode('register'); }} style={{ color: '#646cff' }}>Register</a></>
        ) : (
          <>Already have an account? <a href="#" onClick={(e) => { e.preventDefault(); setMode('login'); }} style={{ color: '#646cff' }}>Login</a></>
        )}
      </p>
    </div>
  );
}

export default AuthPanel;

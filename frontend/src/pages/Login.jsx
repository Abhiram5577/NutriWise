import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { LeafLogo } from '../components/Navbar';
import './Auth.css';

const FEATURES = [
  'Track your nutrition',
  'Detect deficiency risks',
  'Get personalized meal plans',
  'Improve your overall health',
];

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({ email: '', password: '' });
  const [rememberMe, setRememberMe] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [infoMsg, setInfoMsg] = useState('');
  const [loading, setLoading] = useState(false);

  const handleChange = (e) => {
    setForm({ ...form, [e.target.name]: e.target.value });
    setError('');
    setInfoMsg('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setInfoMsg('');

    if (!form.email || !form.password) {
      setError('Please fill in all fields.');
      return;
    }

    setLoading(true);
    try {
      await login({ email: form.email, password: form.password, rememberMe });
      navigate('/');
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(detail || 'Login failed. Please check your credentials.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-split-page">
      {/* ── Left Column: Botanical Showcase ── */}
      <div className="auth-split-left">
        <div className="auth-brand-top">
          <LeafLogo size={38} />
          <span className="auth-brand-wordmark">NutriWise</span>
        </div>

        <h1 className="auth-hero-heading">
          AI-powered Nutrition &amp; Deficiency Risk Assessment
        </h1>
        <p className="auth-hero-sub">
          Bridge whole-food nutrition with clinical biomarker intelligence for lasting metabolic balance.
        </p>

        <ul className="auth-feature-list">
          {FEATURES.map((feat) => (
            <li key={feat} className="auth-feature-item">
              <span className="auth-check-badge">✓</span>
              <span>{feat}</span>
            </li>
          ))}
        </ul>

        <div className="auth-visual-card">
          <img
            src="/assets/hero_wellness.jpg"
            alt="Healthy botanical nutrition bowl"
            className="auth-visual-thumb"
          />
          <div className="auth-visual-caption">
            <strong>10+ Tracked Micronutrients</strong>
            <span>Personalized risk insights from your meals, symptoms, and lab reports.</span>
          </div>
        </div>
      </div>

      {/* ── Right Column: Login Card ── */}
      <div className="auth-split-right">
        <form className="auth-card fade-in" onSubmit={handleSubmit} id="login-card">
          <div className="auth-header">
            <h2 className="auth-title">Welcome Back!</h2>
            <p className="auth-subtitle">Log in to continue your health journey</p>
          </div>

          {error && (
            <div className="auth-error" id="login-error">
              <span>⚠️</span> {error}
            </div>
          )}

          {infoMsg && (
            <div className="auth-error" style={{ background: '#E6F4EC', borderColor: '#B7E1C7', color: '#167A45' }}>
              {infoMsg}
            </div>
          )}

          <div className="auth-fields">
            <div className="auth-input-group">
              <span className="auth-input-icon">
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="2" y="4" width="20" height="16" rx="2" />
                  <path d="M22 6l-10 7L2 6" />
                </svg>
              </span>
              <input
                type="email"
                id="login-email"
                name="email"
                placeholder="Email address"
                value={form.email}
                onChange={handleChange}
                autoComplete="email"
              />
            </div>

            <div className="auth-input-group">
              <span className="auth-input-icon">
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="3" y="11" width="18" height="11" rx="2" />
                  <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                </svg>
              </span>
              <input
                type={showPassword ? 'text' : 'password'}
                id="login-password"
                name="password"
                placeholder="Password"
                value={form.password}
                onChange={handleChange}
                autoComplete="current-password"
              />
              <button
                type="button"
                className="password-toggle-btn"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                id="toggle-password-visibility"
              >
                {showPassword ? (
                  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94" />
                    <path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19" />
                    <line x1="1" y1="1" x2="23" y2="23" />
                  </svg>
                ) : (
                  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                    <circle cx="12" cy="12" r="3" />
                  </svg>
                )}
              </button>
            </div>
          </div>

          <div className="auth-options-row">
            <label className="auth-checkbox-label">
              <input
                type="checkbox"
                checked={rememberMe}
                onChange={(e) => setRememberMe(e.target.checked)}
              />
              <span>Remember me on this device</span>
            </label>
          </div>

          <button
            type="submit"
            className="btn btn-primary auth-submit"
            disabled={loading}
            id="login-submit-btn"
          >
            {loading ? 'Logging in…' : 'Log In'}
          </button>

          <p className="auth-footer">
            Don't have an account?{' '}
            <Link to="/register" className="auth-link" id="go-to-register">
              Register
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}

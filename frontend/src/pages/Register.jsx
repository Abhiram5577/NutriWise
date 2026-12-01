import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { LeafLogo } from '../components/Navbar';
import './Auth.css';

export default function Register() {
  const { register } = useAuth();

  const [form, setForm] = useState({
    name: '',
    email: '',
    username: '',
    password: '',
    confirmPassword: '',
  });
  const [agreeTerms, setAgreeTerms] = useState(true);
  const [policyModal, setPolicyModal] = useState(null); // 'terms' | 'privacy' | null
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState(false);

  const handleChange = (e) => {
    setForm({ ...form, [e.target.name]: e.target.value });
    setError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    const derivedUsername =
      form.username.trim() ||
      form.email.split('@')[0].replace(/[^a-zA-Z0-9_]/g, '').slice(0, 20);

    if (!form.name || !form.email || !form.password || !form.confirmPassword) {
      setError('Please fill in all required fields.');
      return;
    }
    if (!agreeTerms) {
      setError('Please agree to the Terms of Service and Privacy Policy.');
      return;
    }
    if (form.password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (!/[A-Z]/.test(form.password)) {
      setError('Password must contain at least one uppercase letter (A-Z).');
      return;
    }
    if (!/[a-z]/.test(form.password)) {
      setError('Password must contain at least one lowercase letter (a-z).');
      return;
    }
    if (!/[0-9]/.test(form.password)) {
      setError('Password must contain at least one number (0-9).');
      return;
    }
    if (form.password !== form.confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    if (derivedUsername.length < 3) {
      setError('Username must be at least 3 characters.');
      return;
    }

    setLoading(true);
    try {
      await register({
        name: form.name,
        email: form.email,
        username: derivedUsername,
        password: form.password,
      });
      setSuccess(true);
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (Array.isArray(detail)) {
        setError(detail.map((d) => d.msg || d.message).join('. '));
      } else {
        setError(detail || 'Registration failed. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  if (success) {
    return (
      <div className="auth-split-page">
        <div className="auth-split-left">
          <div className="auth-brand-top">
            <LeafLogo size={38} />
            <span className="auth-brand-wordmark">NutriWise</span>
          </div>
          <h1 className="auth-hero-heading">Start Your Health Journey</h1>
          <p className="auth-hero-sub">
            Your NutriWise account is ready. Sign in to complete your health profile.
          </p>
        </div>
        <div className="auth-split-right">
          <div className="auth-card fade-in" id="register-success-card" style={{ textAlign: 'center' }}>
            <div style={{ fontSize: '2.5rem', marginBottom: '0.75rem' }}>✅</div>
            <h2 className="auth-title">Account Created!</h2>
            <p className="auth-subtitle" style={{ marginBottom: '1.5rem' }}>
              Your account has been created successfully.
            </p>
            <Link to="/login" className="btn btn-primary auth-submit" id="go-to-login-after-register">
              Log In Now
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-split-page">
      {/* ── Left Column: Showcase ── */}
      <div className="auth-split-left">
        <div className="auth-brand-top">
          <LeafLogo size={38} />
          <span className="auth-brand-wordmark">NutriWise</span>
        </div>

        <h1 className="auth-hero-heading">Start Your Health Journey</h1>
        <p className="auth-hero-sub">
          Create an account to get personalized nutrition insights, meal plans, and longitudinal progress tracking.
        </p>

        <div className="auth-visual-card">
          <img
            src="/assets/biomarkers.jpg"
            alt="Personalized nutrition checklist"
            className="auth-visual-thumb"
          />
          <div className="auth-visual-caption">
            <strong>Built for Clinical Clarity</strong>
            <span>Connect your daily meals, symptoms, and blood test markers in one place.</span>
          </div>
        </div>
      </div>

      {/* ── Right Column: Register Card ── */}
      <div className="auth-split-right">
        <form className="auth-card fade-in" onSubmit={handleSubmit} id="register-card">
          <div className="auth-header">
            <h2 className="auth-title">Create Your Account</h2>
            <p className="auth-subtitle">Start tracking your nutrition and deficiency risks</p>
          </div>

          {error && (
            <div className="auth-error" id="register-error">
              <span>⚠️</span> {error}
            </div>
          )}

          <div className="auth-fields">
            <div className="auth-input-group">
              <span className="auth-input-icon">
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                  <circle cx="12" cy="7" r="4" />
                </svg>
              </span>
              <input
                type="text"
                id="register-name"
                name="name"
                placeholder="Full Name"
                value={form.name}
                onChange={handleChange}
                autoComplete="name"
              />
            </div>

            <div className="auth-input-group">
              <span className="auth-input-icon">
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="2" y="4" width="20" height="16" rx="2" />
                  <path d="M22 6l-10 7L2 6" />
                </svg>
              </span>
              <input
                type="email"
                id="register-email"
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
                  <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
                  <circle cx="8.5" cy="7" r="4" />
                  <line x1="20" y1="8" x2="20" y2="14" />
                  <line x1="23" y1="11" x2="17" y2="11" />
                </svg>
              </span>
              <input
                type="text"
                id="register-username"
                name="username"
                placeholder="Username (optional)"
                value={form.username}
                onChange={handleChange}
                autoComplete="username"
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
                id="register-password"
                name="password"
                placeholder="Password (min 8 chars, A-Z, 0-9)"
                value={form.password}
                onChange={handleChange}
                autoComplete="new-password"
              />
              <button
                type="button"
                className="password-toggle-btn"
                onClick={() => setShowPassword((s) => !s)}
                aria-label="Toggle password"
              >
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
                  <circle cx="12" cy="12" r="3" />
                </svg>
              </button>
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
                id="register-confirm-password"
                name="confirmPassword"
                placeholder="Confirm Password"
                value={form.confirmPassword}
                onChange={handleChange}
                autoComplete="new-password"
              />
            </div>
          </div>

          <div className="auth-options-row">
            <label className="auth-checkbox-label">
              <input
                type="checkbox"
                checked={agreeTerms}
                onChange={(e) => setAgreeTerms(e.target.checked)}
              />
              <span>
                I agree to the{' '}
                <button type="button" className="auth-link" style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 0 }} onClick={() => setPolicyModal('terms')}>
                  Terms of Service
                </button>{' '}
                and{' '}
                <button type="button" className="auth-link" style={{ background: 'none', border: 'none', cursor: 'pointer', padding: 0 }} onClick={() => setPolicyModal('privacy')}>
                  Privacy Policy
                </button>
              </span>
            </label>
          </div>

          {policyModal && (
            <div className="recipe-modal-overlay" onClick={(e) => { if (e.target === e.currentTarget) setPolicyModal(null); }} role="dialog" aria-modal="true">
              <div className="recipe-modal-box" style={{ maxWidth: 480 }}>
                <button type="button" className="recipe-modal-close" onClick={() => setPolicyModal(null)}>✕</button>
                <h2 style={{ marginBottom: '0.65rem' }}>
                  {policyModal === 'terms' ? 'Terms of Service' : 'Privacy Policy'}
                </h2>
                <p style={{ fontSize: '0.88rem' }}>
                  {policyModal === 'terms'
                    ? 'NutriWise provides statistical nutritional screening and educational dietary guidance only. Assessments are not a substitute for professional medical diagnosis or clinical care.'
                    : 'Your dietary logs, symptoms, and lab values are stored securely in PostgreSQL, protected with TLS transport and JWT authentication, and never written to server audit logs.'}
                </p>
              </div>
            </div>
          )}

          <button
            type="submit"
            className="btn btn-primary auth-submit"
            disabled={loading}
            id="register-submit-btn"
          >
            {loading ? 'Creating Account…' : 'Register'}
          </button>

          <p className="auth-footer">
            Already have an account?{' '}
            <Link to="/login" className="auth-link" id="go-to-login">
              Login
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
}

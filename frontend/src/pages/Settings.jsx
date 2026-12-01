import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { changeUserPassword, deleteCurrentUser } from '../api/auth';
import './ShowcasePages.css';

const TABS = [
  {
    id: 'account',
    label: 'Account',
    icon: (
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
        <circle cx="12" cy="7" r="4" />
      </svg>
    ),
  },
  {
    id: 'notifications',
    label: 'Notifications',
    icon: (
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
        <path d="M13.73 21a2 2 0 0 1-3.46 0" />
      </svg>
    ),
  },
  {
    id: 'privacy',
    label: 'Privacy & Data',
    icon: (
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      </svg>
    ),
  },
  {
    id: 'appearance',
    label: 'Appearance',
    icon: (
      <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="5" />
        <line x1="12" y1="1" x2="12" y2="3" />
        <line x1="12" y1="21" x2="12" y2="23" />
        <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" />
        <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" />
        <line x1="1" y1="12" x2="3" y2="12" />
        <line x1="21" y1="12" x2="23" y2="12" />
        <line x1="4.22" y1="19.78" x2="5.64" y2="18.36" />
        <line x1="18.36" y1="5.64" x2="19.78" y2="4.22" />
      </svg>
    ),
  },
];

export default function Settings() {
  const { user, updateUserProfile, logout } = useAuth();
  const [activeTab, setActiveTab] = useState('account');

  const prefs = user?.notification_prefs || {};
  const [mealReminders, setMealReminders] = useState(prefs.meal_reminders ?? true);
  const [insightAlerts, setInsightAlerts] = useState(prefs.insight_alerts ?? true);
  const [weeklyDigest, setWeeklyDigest] = useState(prefs.weekly_digest ?? true);

  const [pwOpen, setPwOpen] = useState(false);
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '', confirm_password: '' });
  const [pwBusy, setPwBusy] = useState(false);
  const [pwMsg, setPwMsg] = useState({ type: '', text: '' });

  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deletePw, setDeletePw] = useState('');
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [deleteErr, setDeleteErr] = useState('');

  useEffect(() => {
    const p = user?.notification_prefs || {};
    setMealReminders(p.meal_reminders ?? true);
    setInsightAlerts(p.insight_alerts ?? true);
    setWeeklyDigest(p.weekly_digest ?? true);
  }, [user]);

  async function togglePref(key, nextVal) {
    const nextPrefs = {
      meal_reminders: mealReminders,
      insight_alerts: insightAlerts,
      weekly_digest: weeklyDigest,
      [key]: nextVal,
    };
    if (key === 'meal_reminders') setMealReminders(nextVal);
    if (key === 'insight_alerts') setInsightAlerts(nextVal);
    if (key === 'weekly_digest') setWeeklyDigest(nextVal);
    try {
      await updateUserProfile({ notification_prefs: nextPrefs });
    } catch { /* silent */ }
  }

  async function handleChangePassword(e) {
    e.preventDefault();
    setPwMsg({ type: '', text: '' });

    const { current_password, new_password, confirm_password } = pwForm;
    if (
      new_password.length < 8 ||
      !/[A-Z]/.test(new_password) ||
      !/[a-z]/.test(new_password) ||
      !/[0-9]/.test(new_password)
    ) {
      setPwMsg({
        type: 'error',
        text: 'New password must be at least 8 characters and include uppercase, lowercase, and a number.',
      });
      return;
    }
    if (new_password !== confirm_password) {
      setPwMsg({ type: 'error', text: 'New password and confirmation do not match.' });
      return;
    }

    setPwBusy(true);
    try {
      const res = await changeUserPassword({ current_password, new_password });
      setPwMsg({
        type: 'success',
        text: res?.message || 'Password updated successfully. Other sessions have been signed out.',
      });
      setPwForm({ current_password: '', new_password: '', confirm_password: '' });
    } catch (err) {
      const detail = err.response?.data?.detail;
      const text = Array.isArray(detail) ? detail.map((d) => d.msg).join('. ') : (detail || 'Failed to update password.');
      setPwMsg({ type: 'error', text });
    } finally {
      setPwBusy(false);
    }
  }

  async function handleDeleteAccount(e) {
    e.preventDefault();
    if (!deletePw) return;
    setDeleteBusy(true);
    setDeleteErr('');
    try {
      await deleteCurrentUser(deletePw);
      logout();
    } catch (err) {
      setDeleteErr(err.response?.data?.detail || 'Failed to delete account.');
      setDeleteBusy(false);
    }
  }

  function handleExportData() {
    const payload = {
      exported_at: new Date().toISOString(),
      account: {
        id: user?.id,
        name: user?.name,
        email: user?.email,
        username: user?.username,
        phone: user?.phone,
        date_of_birth: user?.date_of_birth,
      },
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'nutriwise-account-summary.json';
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">Manage your account, security, privacy, and preferences.</p>
        </div>
      </div>

      <div className="set-grid">
        <div className="nw-card set-nav-card">
          {TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              className={`set-nav-btn ${activeTab === t.id ? 'active' : ''}`}
              onClick={() => setActiveTab(t.id)}
            >
              <span style={{ display: 'inline-flex', alignItems: 'center' }}>{t.icon}</span>
              <span>{t.label}</span>
            </button>
          ))}
        </div>

        <div className="nw-card" style={{ padding: '1.5rem' }}>
          {activeTab === 'account' && (
            <div>
              <h2 style={{ marginBottom: '0.5rem' }}>Account Settings</h2>

              <div className="set-row">
                <div>
                  <strong>Change Password</strong>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Update your account password</p>
                </div>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => { setPwOpen((o) => !o); setPwMsg({ type: '', text: '' }); }}
                >
                  {pwOpen ? 'Close' : 'Update ›'}
                </button>
              </div>

              {pwOpen && (
                <form
                  onSubmit={handleChangePassword}
                  style={{ padding: '1rem', background: 'var(--bg-inset)', borderRadius: '10px', marginBottom: '0.85rem', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}
                >
                  {pwMsg.text && <div className={`hp-alert hp-alert--${pwMsg.type}`} style={{ marginBottom: 0 }}>{pwMsg.text}</div>}
                  <input
                    type="password"
                    className="hp-input"
                    placeholder="Current password"
                    value={pwForm.current_password}
                    onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
                    required
                  />
                  <input
                    type="password"
                    className="hp-input"
                    placeholder="New password (min 8 chars, A-Z, a-z, 0-9)"
                    value={pwForm.new_password}
                    onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
                    required
                  />
                  <input
                    type="password"
                    className="hp-input"
                    placeholder="Confirm new password"
                    value={pwForm.confirm_password}
                    onChange={(e) => setPwForm({ ...pwForm, confirm_password: e.target.value })}
                    required
                  />
                  <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                    <button type="submit" className="btn btn-primary" style={{ padding: '0.45rem 1rem', fontSize: '0.84rem' }} disabled={pwBusy}>
                      {pwBusy ? 'Saving…' : 'Save New Password'}
                    </button>
                  </div>
                </form>
              )}

              <div className="set-row" style={{ flexDirection: 'column', alignItems: 'stretch' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '1rem' }}>
                  <div>
                    <strong style={{ color: 'var(--risk-high-text)' }}>Delete Account</strong>
                    <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Permanently remove your account and all health records</p>
                  </div>
                  {!confirmDelete && (
                    <button
                      type="button"
                      className="btn btn-secondary"
                      style={{ color: 'var(--risk-high-text)', borderColor: '#FECACA' }}
                      onClick={() => setConfirmDelete(true)}
                    >
                      Delete Account
                    </button>
                  )}
                </div>

                {confirmDelete && (
                  <form onSubmit={handleDeleteAccount} style={{ marginTop: '0.85rem', padding: '0.9rem', background: '#FEF2F2', borderRadius: '10px', display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
                    {deleteErr && <div className="hp-alert hp-alert--error" style={{ marginBottom: 0 }}>{deleteErr}</div>}
                    <input
                      type="password"
                      className="hp-input"
                      placeholder="Enter your password to confirm permanent deletion"
                      value={deletePw}
                      onChange={(e) => setDeletePw(e.target.value)}
                      required
                    />
                    <div style={{ display: 'flex', gap: '0.5rem', justifyContent: 'flex-end' }}>
                      <button type="button" className="btn btn-secondary" onClick={() => { setConfirmDelete(false); setDeleteErr(''); setDeletePw(''); }}>
                        Cancel
                      </button>
                      <button
                        type="submit"
                        className="btn btn-primary"
                        style={{ background: 'var(--risk-high-text)' }}
                        disabled={deleteBusy}
                      >
                        {deleteBusy ? 'Deleting…' : 'Permanently Delete'}
                      </button>
                    </div>
                  </form>
                )}
              </div>
            </div>
          )}

          {activeTab === 'notifications' && (
            <div>
              <h2 style={{ marginBottom: '0.5rem' }}>Notification Preferences</h2>
              <div className="set-row">
                <div>
                  <strong>Meal Reminders</strong>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Daily reminders to log meals in Food Diary</p>
                </div>
                <button type="button" role="switch" aria-checked={mealReminders} className={`set-switch ${mealReminders ? 'on' : ''}`} onClick={() => togglePref('meal_reminders', !mealReminders)}>
                  <span className="set-switch-knob" />
                </button>
              </div>
              <div className="set-row">
                <div>
                  <strong>AI Insight Alerts</strong>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Alerts when deficiency risk assessments update</p>
                </div>
                <button type="button" role="switch" aria-checked={insightAlerts} className={`set-switch ${insightAlerts ? 'on' : ''}`} onClick={() => togglePref('insight_alerts', !insightAlerts)}>
                  <span className="set-switch-knob" />
                </button>
              </div>
              <div className="set-row">
                <div>
                  <strong>Weekly Progress Digest</strong>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Summary of plan adherence and nutrient trends</p>
                </div>
                <button type="button" role="switch" aria-checked={weeklyDigest} className={`set-switch ${weeklyDigest ? 'on' : ''}`} onClick={() => togglePref('weekly_digest', !weeklyDigest)}>
                  <span className="set-switch-knob" />
                </button>
              </div>
            </div>
          )}

          {activeTab === 'privacy' && (
            <div>
              <h2 style={{ marginBottom: '0.5rem' }}>Privacy &amp; Data</h2>
              <div className="set-row">
                <div>
                  <strong>HIPAA-Aware Security &amp; PHI-Safe Logging</strong>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Health payloads are never written to server audit logs.</p>
                </div>
                <span className="status-pill pill-low">Enabled</span>
              </div>
              <div className="set-row">
                <div>
                  <strong>Export Account Summary</strong>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Download a JSON snapshot of your account metadata</p>
                </div>
                <button type="button" className="btn btn-secondary" onClick={handleExportData}>
                  Export JSON
                </button>
              </div>
              <div className="set-row">
                <div>
                  <strong>Dietary &amp; Allergy Filters</strong>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Manage clinical exclusions in Health Profile</p>
                </div>
                <Link to="/health-profile" className="btn btn-secondary">Open Profile</Link>
              </div>
            </div>
          )}

          {activeTab === 'appearance' && (
            <div>
              <h2 style={{ marginBottom: '0.5rem' }}>Appearance</h2>
              <div className="set-row">
                <div>
                  <strong>Botanical Health Theme</strong>
                  <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>Soft mint canvas (#F4F7F5) with crisp white cards</p>
                </div>
                <span className="status-pill pill-low">Active</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

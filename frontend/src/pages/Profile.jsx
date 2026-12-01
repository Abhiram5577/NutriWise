import { useState, useRef, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import './ShowcasePages.css';

export default function Profile() {
  const { user, updateUserProfile } = useAuth();
  const fileRef = useRef(null);

  const [form, setForm] = useState({
    name: user?.name || '',
    email: user?.email || '',
    phone: user?.phone || '',
    dob: user?.date_of_birth || '',
  });
  const [avatarUrl, setAvatarUrl] = useState(user?.avatar_url || '');
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState({ type: '', text: '' });

  useEffect(() => {
    if (user) {
      setForm({
        name: user.name || '',
        email: user.email || '',
        phone: user.phone || '',
        dob: user.date_of_birth || '',
      });
      setAvatarUrl(user.avatar_url || '');
    }
  }, [user]);

  const initials = (form.name || user?.username || 'U')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  async function handleAvatarUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 300 * 1024) {
      setMsg({ type: 'error', text: 'Please select an image smaller than 300 KB.' });
      return;
    }
    const reader = new FileReader();
    reader.onload = async () => {
      const result = String(reader.result || '');
      setAvatarUrl(result);
      try {
        await updateUserProfile({ avatar_url: result });
        setMsg({ type: 'success', text: 'Profile photo saved.' });
      } catch {
        setMsg({ type: 'error', text: 'Failed to save profile photo.' });
      }
    };
    reader.readAsDataURL(file);
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    setMsg({ type: '', text: '' });
    try {
      await updateUserProfile({
        name: form.name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || null,
        date_of_birth: form.dob || null,
      });
      setMsg({ type: 'success', text: 'Profile updated and saved to your account.' });
    } catch (err) {
      setMsg({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to update profile.',
      });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">My Profile</h1>
          <p className="page-subtitle">View and update your personal information.</p>
        </div>
        <Link to="/health-profile" className="btn btn-secondary">
          Health Biometrics →
        </Link>
      </div>

      {msg.text && <div className={`hp-alert hp-alert--${msg.type}`}>{msg.text}</div>}

      <div className="prof-grid">
        <div className="nw-card prof-avatar-card">
          <div className="prof-avatar-circle">
            {avatarUrl ? (
              <img src={avatarUrl} alt={form.name} className="prof-avatar-img" />
            ) : (
              initials
            )}
            <button
              type="button"
              className="prof-avatar-upload"
              onClick={() => fileRef.current?.click()}
              title="Upload profile photo"
              aria-label="Upload profile photo"
            >
              📷
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              hidden
              onChange={handleAvatarUpload}
            />
          </div>
          <h2 style={{ fontSize: '1.15rem', marginBottom: '0.25rem' }}>{form.name || user?.username}</h2>
          <p style={{ fontSize: '0.88rem', margin: 0 }}>{form.email}</p>
        </div>

        <form className="nw-card hp-card" onSubmit={handleSubmit}>
          <div className="hp-form-rows">
            <div className="hp-field-row">
              <label htmlFor="prof-name">Full Name</label>
              <input
                id="prof-name"
                type="text"
                className="hp-input"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                required
              />
            </div>

            <div className="hp-field-row">
              <label htmlFor="prof-email">Email</label>
              <input
                id="prof-email"
                type="email"
                className="hp-input"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                required
              />
            </div>

            <div className="hp-field-row">
              <label htmlFor="prof-phone">Phone</label>
              <input
                id="prof-phone"
                type="tel"
                placeholder="+1 (555) 000-0000"
                className="hp-input"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
              />
            </div>

            <div className="hp-field-row">
              <label htmlFor="prof-dob">Date of Birth</label>
              <input
                id="prof-dob"
                type="date"
                className="hp-input"
                value={form.dob}
                onChange={(e) => setForm({ ...form, dob: e.target.value })}
              />
            </div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: '1.5rem' }}>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? 'Updating…' : 'Update Profile'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

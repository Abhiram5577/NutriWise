import { useState, useEffect, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getAssessmentHistory } from '../api/deficiencyRisk';
import { getCurrentMealPlan } from '../api/mealPlans';
import { getLabResults } from '../api/labResults';
import { getFoodEntriesByDate } from '../api/foodDiary';
import './ShowcasePages.css';

const FILTERS = ['All', 'Reminders', 'Insights', 'Plans'];

function formatNotifDate(iso) {
  if (!iso) return 'Today';
  return new Date(iso).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
}

export default function Notifications() {
  const navigate = useNavigate();
  const { user, updateUserProfile } = useAuth();
  const [filter, setFilter] = useState('All');
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState([]);

  const readIds = useMemo(
    () => new Set(Array.isArray(user?.read_notification_ids) ? user.read_notification_ids : []),
    [user?.read_notification_ids]
  );

  useEffect(() => {
    const todayIso = new Date().toLocaleDateString('en-CA');
    Promise.allSettled([
      getAssessmentHistory(),
      getCurrentMealPlan(),
      getLabResults(),
      getFoodEntriesByDate(todayIso),
    ]).then(([histRes, planRes, labRes, fdRes]) => {
      const generated = [];

      const todayEntries = fdRes.status === 'fulfilled' && Array.isArray(fdRes.value) ? fdRes.value : [];
      if (todayEntries.length === 0) {
        generated.push({
          id: `rem-meal-${todayIso}`,
          category: 'Reminders',
          icon: '🔔',
          iconBg: '#DCFCE7',
          title: 'Daily Food Diary Check-In',
          desc: "No meals logged yet today. Log your meals to keep your micronutrient tracking current.",
          time: 'Today',
          link: '/food-diary',
        });
      }

      if (histRes.status === 'fulfilled' && Array.isArray(histRes.value) && histRes.value.length > 0) {
        const latest = histRes.value[0];
        generated.push({
          id: `insight-${latest.id}`,
          category: 'Insights',
          icon: '✨',
          iconBg: '#E0F2FE',
          title: 'Deficiency Risk Assessment Ready',
          desc: `Your latest assessment (${latest.top_risk_level} top risk) is available to review.`,
          time: formatNotifDate(latest.created_at),
          link: '/ai-insights',
        });
      }

      if (planRes.status === 'fulfilled' && planRes.value?.has_plan) {
        generated.push({
          id: `plan-${planRes.value.plan_id}`,
          category: 'Plans',
          icon: '📅',
          iconBg: '#FEF3C7',
          title: 'Active 7-Day Meal Plan',
          desc: `Your personalized meal plan is at ${Math.round(planRes.value.adherence?.adherence_pct ?? 0)}% adherence (${planRes.value.adherence?.completed_meals ?? 0}/${planRes.value.adherence?.total_meals ?? 0} meals).`,
          time: formatNotifDate(planRes.value.created_at),
          link: '/meal-planner',
        });
      }

      if (labRes.status === 'fulfilled' && Array.isArray(labRes.value) && labRes.value.length > 0) {
        const latestLab = labRes.value[0];
        generated.push({
          id: `lab-${latestLab.id}`,
          category: 'Insights',
          icon: '🩸',
          iconBg: '#FEE2E2',
          title: 'Blood Test Processed',
          desc: `${latestLab.test_name} (${latestLab.result_value} ${latestLab.unit}) is recorded in your lab history.`,
          time: latestLab.test_date || 'Recent',
          link: '/blood-tests',
        });
      }

      setItems(generated);
      setLoading(false);
    });
  }, []);

  const visibleItems = useMemo(() => {
    if (filter === 'All') return items;
    return items.filter((it) => it.category === filter);
  }, [items, filter]);

  async function markOneRead(id) {
    if (readIds.has(id)) return;
    const next = Array.from(new Set([...readIds, id]));
    try {
      await updateUserProfile({ read_notification_ids: next });
    } catch { /* silent */ }
  }

  async function markAllRead() {
    const next = Array.from(new Set([...readIds, ...items.map((it) => it.id)]));
    try {
      await updateUserProfile({ read_notification_ids: next });
    } catch { /* silent */ }
  }

  return (
    <div className="page-container fade-in">
      <div className="page-header-row">
        <div>
          <h1 className="page-title">Notifications</h1>
          <p className="page-subtitle">Stay updated with your health insights, reminders, and plan alerts.</p>
        </div>

        <button type="button" className="btn btn-secondary" onClick={markAllRead} disabled={items.length === 0}>
          Mark all as read
        </button>
      </div>

      <div className="fr-pills-row" style={{ marginBottom: '1.15rem' }}>
        {FILTERS.map((f) => (
          <button
            key={f}
            type="button"
            className={`fr-pill ${filter === f ? 'active' : ''}`}
            onClick={() => setFilter(f)}
          >
            {f}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="nw-card widget-loading">
          <div className="widget-loading-inner">
            <div className="widget-spinner" />
            <span>Loading notifications…</span>
          </div>
        </div>
      ) : visibleItems.length === 0 ? (
        <div className="nw-card widget-empty">
          <div className="widget-empty-icon">🔔</div>
          <p className="widget-empty-text">You are all caught up — no notifications in this category.</p>
        </div>
      ) : (
        <div className="notif-list">
          {visibleItems.map((n) => {
            const unread = !readIds.has(n.id);
            return (
              <div
                key={n.id}
                role="button"
                tabIndex={0}
                className={`notif-row ${unread ? 'unread' : ''}`}
                onClick={() => {
                  markOneRead(n.id);
                  navigate(n.link);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    markOneRead(n.id);
                    navigate(n.link);
                  }
                }}
              >
                <div className="notif-left">
                  <span className="notif-icon-badge" style={{ background: n.iconBg }} aria-hidden="true">
                    {n.icon}
                  </span>
                  <div>
                    <strong style={{ color: 'var(--text-primary)', fontSize: '0.94rem' }}>{n.title}</strong>
                    <p style={{ margin: '0.15rem 0 0', fontSize: '0.84rem' }}>{n.desc}</p>
                  </div>
                </div>

                <div className="notif-right">
                  <span className="notif-time">{n.time}</span>
                  {unread && <span className="notif-unread-dot" aria-label="Unread" />}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

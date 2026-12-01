/**
 * FoodDiaryCalendar — monthly calendar heat-mapped by daily calorie intake.
 */
import { useState, useEffect } from 'react';
import { Link } from 'react-router-dom';
import { getFoodDiarySummary, getDailyNutritionSummary } from '../../api/foodDiary';

function getCalColor(calories, target) {
  if (!calories || calories === 0) return 'var(--bg-inset)';
  const ref = target || 2000;
  if (calories < ref * 0.5) return '#c8e6c9';
  if (calories < ref * 0.8) return '#81c784';
  return 'var(--accent-botanical)';
}

function daysInMonth(year, month) {
  return new Date(year, month + 1, 0).getDate();
}

function firstDayOfMonth(year, month) {
  // 0=Sun..6=Sat; shift to Mon=0
  const d = new Date(year, month, 1).getDay();
  return (d + 6) % 7;
}

export default function FoodDiaryCalendar() {
  const today = new Date();
  const [viewYear, setViewYear] = useState(today.getFullYear());
  const [viewMonth, setViewMonth] = useState(today.getMonth());
  const [dataMap, setDataMap] = useState({});   // { "YYYY-MM-DD": rowObj }
  const [calorieTarget, setCalorieTarget] = useState(2000);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    setLoading(true);
    const todayIso = new Date().toLocaleDateString('en-CA');
    Promise.allSettled([
      getFoodDiarySummary(90),
      getDailyNutritionSummary(todayIso),
    ])
      .then(([sumRes, dailyRes]) => {
        if (sumRes.status === 'fulfilled') {
          const map = {};
          (sumRes.value?.rows || []).forEach((r) => { map[r.date] = r; });
          setDataMap(map);
        }
        if (dailyRes.status === 'fulfilled' && dailyRes.value?.targets?.calories) {
          setCalorieTarget(dailyRes.value.targets.calories);
        }
      })
      .finally(() => setLoading(false));
  }, []);

  const totalDays = daysInMonth(viewYear, viewMonth);
  const startDay = firstDayOfMonth(viewYear, viewMonth);
  const monthStr = new Date(viewYear, viewMonth).toLocaleString('en-IN', { month: 'long', year: 'numeric' });

  function prevMonth() {
    if (viewMonth === 0) { setViewYear((y) => y - 1); setViewMonth(11); }
    else setViewMonth((m) => m - 1);
    setSelected(null);
  }
  function nextMonth() {
    const now = new Date();
    if (viewYear === now.getFullYear() && viewMonth === now.getMonth()) return;
    if (viewMonth === 11) { setViewYear((y) => y + 1); setViewMonth(0); }
    else setViewMonth((m) => m + 1);
    setSelected(null);
  }

  const cells = [];
  for (let i = 0; i < startDay; i++) cells.push(null);
  for (let d = 1; d <= totalDays; d++) cells.push(d);

  const selKey = selected
    ? `${viewYear}-${String(viewMonth + 1).padStart(2, '0')}-${String(selected).padStart(2, '0')}`
    : null;
  const selData = selKey ? dataMap[selKey] : null;

  return (
    <div className="glass-card food-cal-section">
      <div className="food-cal-header">
        <div>
          <div className="eyebrow-label">Activity Log</div>
          <h3 className="food-cal-title">Food Diary Calendar</h3>
        </div>
        <div className="food-cal-nav">
          <button className="food-cal-nav-btn" onClick={prevMonth} aria-label="Previous month">‹</button>
          <span className="food-cal-month">{monthStr}</span>
          <button className="food-cal-nav-btn" onClick={nextMonth} aria-label="Next month">›</button>
        </div>
      </div>

      {loading ? (
        <div className="widget-loading-inner"><div className="widget-spinner" /><span>Loading…</span></div>
      ) : (
        <>
          <div className="food-cal-grid">
            {['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map((d) => (
              <div key={d} className="food-cal-day-label">{d}</div>
            ))}
            {cells.map((day, i) => {
              if (!day) return <div key={`pad-${i}`} className="food-cal-cell food-cal-cell--empty" />;
              const dateKey = `${viewYear}-${String(viewMonth + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
              const row = dataMap[dateKey];
              const isToday = day === today.getDate() && viewMonth === today.getMonth() && viewYear === today.getFullYear();
              return (
                <button
                  key={dateKey}
                  className={`food-cal-cell${isToday ? ' food-cal-cell--today' : ''}${selected === day ? ' food-cal-cell--selected' : ''}`}
                  style={{ background: getCalColor(row?.calories, calorieTarget) }}
                  onClick={() => setSelected(selected === day ? null : day)}
                  title={row ? `${Math.round(row.calories)} kcal, ${row.meal_count} meals` : 'No entries'}
                >
                  <span className="food-cal-day-num">{day}</span>
                  {row && <span className="food-cal-dot" />}
                </button>
              );
            })}
          </div>

          {selData && (
            <div className="food-cal-popup fade-in">
              <div className="food-cal-popup-date">{selKey}</div>
              <div className="food-cal-popup-grid">
                <div className="food-cal-popup-item"><span>Meals</span><strong>{selData.meal_count}</strong></div>
                <div className="food-cal-popup-item"><span>Calories</span><strong>{Math.round(selData.calories)} kcal</strong></div>
                <div className="food-cal-popup-item"><span>Protein</span><strong>{Math.round(selData.protein_g)}g</strong></div>
                <div className="food-cal-popup-item"><span>Carbs</span><strong>{Math.round(selData.carbs_g)}g</strong></div>
                <div className="food-cal-popup-item"><span>Fat</span><strong>{Math.round(selData.fat_g)}g</strong></div>
                <div className="food-cal-popup-item"><span>Iron</span><strong>{selData.iron_mg?.toFixed(1)} mg</strong></div>
                <div className="food-cal-popup-item"><span>Vitamin D</span><strong>{selData.vitamin_d_mcg?.toFixed(1)} mcg</strong></div>
                <div className="food-cal-popup-item"><span>Calcium</span><strong>{Math.round(selData.calcium_mg)} mg</strong></div>
              </div>
            </div>
          )}
          {selected && !selData && (
            <div className="food-cal-popup fade-in">
              <p className="widget-empty-text" style={{ margin: 0 }}>No food diary entries for {selKey}.</p>
            </div>
          )}

          <div className="food-cal-legend">
            <span className="food-cal-legend-item"><span className="food-cal-legend-swatch" style={{ background: 'var(--bg-inset)' }} />No data</span>
            <span className="food-cal-legend-item"><span className="food-cal-legend-swatch" style={{ background: '#c8e6c9' }} />Light</span>
            <span className="food-cal-legend-item"><span className="food-cal-legend-swatch" style={{ background: '#81c784' }} />Moderate</span>
            <span className="food-cal-legend-item"><span className="food-cal-legend-swatch" style={{ background: 'var(--accent-botanical)' }} />On target</span>
          </div>

          {Object.keys(dataMap).length === 0 && (
            <div className="food-cal-empty-cta">
              <span>Log your first meal to start filling your daily intake calendar.</span>
              <Link to="/food-diary" className="dash-card-link">Log First Meal →</Link>
            </div>
          )}
        </>
      )}
    </div>
  );
}

import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Navbar from './components/Navbar';
import Dashboard from './pages/Dashboard';
import FoodDiary from './pages/FoodDiary';
import HealthProfile from './pages/HealthProfile';
import Onboarding from './pages/Onboarding';
import Symptoms from './pages/Symptoms';
import BloodTests from './pages/BloodTests';
import AiInsights from './pages/AiInsights';
import Login from './pages/Login';
import Register from './pages/Register';
import FoodRecommendations from './pages/FoodRecommendations';
import MealPlanner from './pages/MealPlanner';
import ProgressTracking from './pages/ProgressTracking';
import Profile from './pages/Profile';
import Settings from './pages/Settings';
import Notifications from './pages/Notifications';

/**
 * ProtectedRoute — redirects unauthenticated users to /login.
 */
function ProtectedRoute({ children }) {
  const { isAuthenticated, loading, hasProfile, profileLoading } = useAuth();
  const location = useLocation();

  if (loading || (isAuthenticated && (profileLoading || hasProfile === null))) {
    return (
      <div className="page-container" style={{ textAlign: 'center', paddingTop: '4rem' }}>
        <div className="widget-spinner" style={{ margin: '0 auto' }} />
        <p style={{ color: 'var(--text-secondary)', marginTop: '0.75rem' }}>Loading…</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (hasProfile === false && location.pathname !== '/onboarding') {
    return <Navigate to="/onboarding" replace />;
  }

  if (hasProfile === true && location.pathname === '/onboarding') {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}

/**
 * GuestRoute — redirects authenticated users away from login/register.
 */
function GuestRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();

  if (loading) return null;
  return isAuthenticated ? <Navigate to="/" replace /> : children;
}

/**
 * AppRoutes — wraps authenticated views inside the persistent Sidebar + Topbar shell.
 */
function AppRoutes() {
  return (
    <Navbar>
      <Routes>
        <Route path="/" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
        <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
        <Route path="/onboarding" element={<ProtectedRoute><Onboarding /></ProtectedRoute>} />
        <Route path="/food-diary" element={<ProtectedRoute><FoodDiary /></ProtectedRoute>} />
        <Route path="/health-profile" element={<ProtectedRoute><HealthProfile /></ProtectedRoute>} />
        <Route path="/symptoms" element={<ProtectedRoute><Symptoms /></ProtectedRoute>} />
        <Route path="/blood-tests" element={<ProtectedRoute><BloodTests /></ProtectedRoute>} />
        <Route path="/ai-insights" element={<ProtectedRoute><AiInsights /></ProtectedRoute>} />
        <Route path="/food-recommendations" element={<ProtectedRoute><FoodRecommendations /></ProtectedRoute>} />
        <Route path="/meal-planner" element={<ProtectedRoute><MealPlanner /></ProtectedRoute>} />
        <Route path="/progress-tracking" element={<ProtectedRoute><ProgressTracking /></ProtectedRoute>} />
        <Route path="/profile" element={<ProtectedRoute><Profile /></ProtectedRoute>} />
        <Route path="/settings" element={<ProtectedRoute><Settings /></ProtectedRoute>} />
        <Route path="/notifications" element={<ProtectedRoute><Notifications /></ProtectedRoute>} />
        <Route path="/login" element={<GuestRoute><Login /></GuestRoute>} />
        <Route path="/register" element={<GuestRoute><Register /></GuestRoute>} />
      </Routes>
    </Navbar>
  );
}

export default function App() {
  return (
    <Router>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </Router>
  );
}

import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth";
import Login from "./pages/Login";
import Diagnose from "./pages/Diagnose";
import Result from "./pages/Result";
import History from "./pages/History";
import Expert from "./pages/Expert";
import Admin from "./pages/Admin";
import Settings from "./pages/Settings";

function Guard({ roles, children }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="checking center"><span className="spinner dark" aria-hidden="true" /> Loading…</p>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return children;
}

/** Logo: a leaf with a small ripe tomato. */
export function Logo({ size = 30 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <path d="M5 26C5 13 13 5 27 5c0 14-8 21-22 21z" fill="#8fc49a" />
      <path d="M6 25 22 10" stroke="#143b27" strokeWidth="1.6" strokeLinecap="round" />
      <circle cx="24" cy="24" r="6" fill="#e0533d" />
      <path d="M21.5 18.6c1 .9 2 1.1 2.5 1.1s1.6-.2 2.5-1.1" stroke="#8fc49a" strokeWidth="1.6" fill="none" strokeLinecap="round" />
    </svg>
  );
}

export default function App() {
  const { user, logout, health } = useAuth();
  return (
    <div className="shell">
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink to="/" className="brand"><Logo /> <span>LeafCare</span></NavLink>
          {user && (
            <nav>
              <NavLink to="/" end>Diagnose</NavLink>
              <NavLink to="/history">History</NavLink>
              {["expert", "admin"].includes(user.role) && <NavLink to="/expert">Expert queue</NavLink>}
              {user.role === "admin" && <NavLink to="/admin">Admin</NavLink>}
              <NavLink to="/settings">Settings</NavLink>
              <button className="link logout" onClick={logout}>Log out</button>
            </nav>
          )}
        </div>
      </header>
      {health?.demo_mode && (
        <div className="demo-banner">
          Demo mode: trained models not found on the server, so predictions are <b>fake</b>.
          Copy your trained models into <code>backend/outputs/</code> to use real predictions.
        </div>
      )}
      <main className="container">
        <Routes>
          <Route path="/login" element={user ? <Navigate to="/" replace /> : <Login />} />
          <Route path="/" element={<Guard><Diagnose /></Guard>} />
          <Route path="/diagnosis/:id" element={<Guard><Result /></Guard>} />
          <Route path="/history" element={<Guard><History /></Guard>} />
          <Route path="/expert" element={<Guard roles={["expert", "admin"]}><Expert /></Guard>} />
          <Route path="/admin" element={<Guard roles={["admin"]}><Admin /></Guard>} />
          <Route path="/settings" element={<Guard><Settings /></Guard>} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="footer">
        LeafCare is a research prototype. For serious crop losses, confirm with your local agriculture officer or KVK.
      </footer>
    </div>
  );
}

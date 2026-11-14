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
  if (loading) return <p className="muted center">Loading…</p>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  const { user, logout, health } = useAuth();
  return (
    <>
      <header className="topbar">
        <NavLink to="/" className="brand">🌿 LeafCare</NavLink>
        {user && (
          <nav>
            <NavLink to="/" end>Diagnose</NavLink>
            <NavLink to="/history">History</NavLink>
            {["expert", "admin"].includes(user.role) && <NavLink to="/expert">Expert queue</NavLink>}
            {user.role === "admin" && <NavLink to="/admin">Admin</NavLink>}
            <NavLink to="/settings">Settings</NavLink>
            <button className="link" onClick={logout}>Log out</button>
          </nav>
        )}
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
    </>
  );
}

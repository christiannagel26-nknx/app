import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Truck, ArrowRight, Warning } from "@phosphor-icons/react";
import { sfx } from "@/lib/sfx";

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [honeypot, setHoneypot] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (honeypot) return;
    setLoading(true);
    setError("");
    const res = await login(username.trim(), password);
    setLoading(false);
    if (res.ok) {
      sfx.cash();
      nav("/");
    } else {
      sfx.error();
      setError(res.error);
    }
  };

  return (
    <div
      className="min-h-screen grid-bg flex items-center justify-center p-6 relative"
      data-testid="login-page"
      style={{
        backgroundImage:
          "linear-gradient(rgba(9,11,16,0.85), rgba(9,11,16,0.95)), url(https://images.pexels.com/photos/11053643/pexels-photo-11053643.jpeg)",
        backgroundSize: "cover",
        backgroundPosition: "center",
      }}
    >
      <div className="max-w-md w-full">
        <div className="mb-8 flex items-center gap-3">
          <div className="w-11 h-11 flex items-center justify-center bg-amber-500 rounded-sm">
            <Truck size={26} weight="duotone" color="#000" />
          </div>
          <div>
            <div className="uc-label" style={{ color: "#94a3b8" }}>
              System Online
            </div>
            <h1
              className="text-2xl font-bold tracking-tight"
              style={{ fontFamily: "Space Grotesk", color: "white" }}
            >
              SPEDITION TYCOON
            </h1>
          </div>
        </div>

        <div className="panel p-8">
          <div className="uc-label mb-1">Zugang zur Leitstelle</div>
          <h2 className="text-3xl font-bold mb-6" style={{ fontFamily: "Space Grotesk" }}>
            Anmelden
          </h2>

          {error && (
            <div
              className="badge-red p-3 rounded-sm mb-4 flex items-center gap-2 text-sm"
              data-testid="login-error"
              style={{ display: "flex" }}
            >
              <Warning size={18} weight="bold" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={submit} className="space-y-4">
            <input
              type="text"
              style={{ display: "none" }}
              value={honeypot}
              onChange={(e) => setHoneypot(e.target.value)}
              tabIndex={-1}
              autoComplete="off"
              name="website"
            />
            <div>
              <label className="uc-label block mb-2">Benutzername</label>
              <input
                data-testid="login-username-input"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoFocus
                required
              />
            </div>
            <div>
              <label className="uc-label block mb-2">Passwort</label>
              <input
                data-testid="login-password-input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <button
              data-testid="login-submit-btn"
              type="submit"
              disabled={loading}
              className="btn-primary w-full flex items-center justify-center gap-2 py-3"
            >
              {loading ? "Verbinde..." : "Einloggen"}
              <ArrowRight size={18} weight="bold" />
            </button>
          </form>

          <div className="mt-6 text-center text-sm" style={{ color: "#94a3b8" }}>
            Noch keine Firma?{" "}
            <Link
              to="/register"
              className="text-amber-500 hover:underline"
              data-testid="link-to-register"
            >
              Jetzt Spedition gründen →
            </Link>
          </div>
        </div>

        <div className="mt-6 text-center uc-label" style={{ color: "#475569" }}>
          v2.4 · Berlin → Rom · Petrol Grid
        </div>
      </div>
    </div>
  );
}

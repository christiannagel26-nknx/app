import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Truck, ArrowRight, Warning } from "@phosphor-icons/react";
import { sfx } from "@/lib/sfx";

export default function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [username, setUsername] = useState("");
  const [company, setCompany] = useState("");
  const [password, setPassword] = useState("");
  const [honeypot, setHoneypot] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (honeypot) return;
    setLoading(true);
    setError("");
    const res = await register(username.trim(), password, company.trim());
    setLoading(false);
    if (res.ok) {
      sfx.levelUp();
      nav("/");
    } else {
      sfx.error();
      setError(res.error);
    }
  };

  return (
    <div
      className="min-h-screen grid-bg flex items-center justify-center p-6"
      data-testid="register-page"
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
              Neuer Standort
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
          <div className="uc-label mb-1">Firma registrieren</div>
          <h2 className="text-3xl font-bold mb-6" style={{ fontFamily: "Space Grotesk" }}>
            Los geht's
          </h2>

          {error && (
            <div className="badge-red p-3 rounded-sm mb-4 flex items-center gap-2 text-sm" data-testid="register-error">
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
                data-testid="register-username-input"
                value={username}
                onChange={(e) => setUsername(e.target.value.toLowerCase())}
                minLength={3}
                maxLength={24}
                autoFocus
                required
              />
              <div className="text-xs mt-1" style={{ color: "#64748b" }}>
                3–24 Zeichen · nur a–z 0–9 ._-
              </div>
            </div>
            <div>
              <label className="uc-label block mb-2">Firmenname</label>
              <input
                data-testid="register-company-input"
                value={company}
                onChange={(e) => setCompany(e.target.value)}
                minLength={2}
                maxLength={40}
                required
              />
            </div>
            <div>
              <label className="uc-label block mb-2">Passwort</label>
              <input
                data-testid="register-password-input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                minLength={6}
                required
              />
            </div>
            <button
              data-testid="register-submit-btn"
              type="submit"
              disabled={loading}
              className="btn-primary w-full flex items-center justify-center gap-2 py-3"
            >
              {loading ? "Registriere..." : "Spedition gründen"}
              <ArrowRight size={18} weight="bold" />
            </button>
          </form>

          <div className="mt-6 text-center text-sm" style={{ color: "#94a3b8" }}>
            Schon dabei?{" "}
            <Link to="/login" className="text-amber-500 hover:underline" data-testid="link-to-login">
              Anmelden →
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

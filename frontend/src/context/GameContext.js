import { createContext, useContext, useEffect, useRef, useState, useCallback } from "react";
import api from "@/api";
import { useAuth } from "@/context/AuthContext";

const GameContext = createContext(null);

export function GameProvider({ children }) {
  const { user } = useAuth();
  const [state, setState] = useState(null);
  const [constants, setConstants] = useState(null);
  const [error, setError] = useState(null);
  const timer = useRef(null);

  const fetchState = useCallback(async () => {
    try {
      const { data } = await api.get("/game/state");
      setState(data);
      setError(null);
    } catch (e) {
      setError(e?.response?.data?.detail || e.message);
    }
  }, []);

  useEffect(() => {
    if (!user || user === false) return;
    // fetch constants once
    api.get("/game/constants").then((r) => setConstants(r.data)).catch(() => {});
    fetchState();
    timer.current = setInterval(fetchState, 3000);
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [user, fetchState]);

  return (
    <GameContext.Provider value={{ state, constants, error, refresh: fetchState }}>
      {children}
    </GameContext.Provider>
  );
}

export function useGame() {
  return useContext(GameContext);
}

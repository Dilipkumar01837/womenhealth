import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { LoadingSkeleton } from "@/components/common/States";
import { clearStoredSession, getCurrentUser, getStoredAccessToken, loginUser, logoutUser, registerUser } from "@/lib/api";

export type AuthUser = {
  id: string;
  email: string;
  name: string;
  phone?: string | null;
  role: string;
  preferred_language: string;
  is_verified: boolean;
  is_active: boolean;
};

type AuthContextValue = {
  user: AuthUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (input: { email: string; name: string; password: string; phone?: string | null }) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  login: async () => undefined,
  register: async () => undefined,
  logout: async () => undefined,
});

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    let active = true;

    async function bootstrap() {
      try {
        const token = getStoredAccessToken();
        if (!token) {
          if (active) setUser(null);
          return;
        }

        const currentUser = await getCurrentUser();
        if (active) {
          setUser(currentUser as AuthUser);
        }
      } catch (error) {
        console.warn("Unable to restore auth session", error);
        if (active) {
          clearStoredSession();
          setUser(null);
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void bootstrap();
    return () => {
      active = false;
    };
  }, []);

  const login = async (email: string, password: string) => {
    await loginUser(email, password);
    const currentUser = await getCurrentUser();
    setUser(currentUser as AuthUser);
    navigate("/");
  };

  const register = async (input: { email: string; name: string; password: string; phone?: string | null }) => {
    await registerUser(input);
    await login(input.email, input.password);
  };

  const logout = async () => {
    try {
      await logoutUser();
    } catch (error) {
      console.warn("Logout request failed", error);
    } finally {
      setUser(null);
      navigate("/login");
    }
  };

  const value = useMemo(() => ({ user, loading, login, register, logout }), [user, loading, navigate]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();

  if (loading) {
    return <LoadingSkeleton />;
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  return <>{children}</>;
}

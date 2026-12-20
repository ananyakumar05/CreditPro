import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { ApiError, onUnauthorized } from "@/api/client";
import { authApi } from "@/api/endpoints";
import type { AuthSessionResponse } from "@/types/api";

interface AuthContextValue {
  session: AuthSessionResponse | null;
  isLoading: boolean;
  /** True when a previously valid session was rejected by the API (e.g. expired token). */
  sessionExpired: boolean;
  login: (email: string, password: string) => Promise<AuthSessionResponse>;
  register: (
    fullName: string,
    email: string,
    password: string,
  ) => Promise<AuthSessionResponse>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<AuthSessionResponse | null>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<AuthSessionResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionExpired, setSessionExpired] = useState(false);
  const sessionRef = useRef<AuthSessionResponse | null>(null);

  useEffect(() => {
    sessionRef.current = session;
  }, [session]);

  // When an authenticated request returns 401 while we believe we are signed in,
  // the cookie session has expired: clear it so route guards send the user to login.
  useEffect(
    () =>
      onUnauthorized(() => {
        if (sessionRef.current) {
          sessionRef.current = null;
          setSession(null);
          setSessionExpired(true);
        }
      }),
    [],
  );

  const refreshSession = useCallback(async () => {
    try {
      const data = await authApi.me();
      setSession(data);
      return data;
    } catch (error) {
      if (error instanceof ApiError && (error.status === 401 || error.status === 403)) {
        setSession(null);
        return null;
      }
      setSession(null);
      return null;
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const data = await authApi.me();
        if (active) {
          setSession(data);
        }
      } catch {
        if (active) {
          setSession(null);
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const data = await authApi.login({ email, password });
    setSessionExpired(false);
    setSession(data);
    return data;
  }, []);

  const register = useCallback(
    async (fullName: string, email: string, password: string) => {
      const data = await authApi.register({
        full_name: fullName,
        email,
        password,
      });
      setSessionExpired(false);
      setSession(data);
      return data;
    },
    [],
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      sessionRef.current = null;
      setSessionExpired(false);
      setSession(null);
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      session,
      isLoading,
      sessionExpired,
      login,
      register,
      logout,
      refreshSession,
    }),
    [session, isLoading, sessionExpired, login, register, logout, refreshSession],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}

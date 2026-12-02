import { create } from "zustand";
import type { User } from "@/types/api";

/** Access token lives in memory only. The refresh token is an httpOnly cookie the browser handles. */
type AuthState = {
  access: string | null;
  user: User | null;
  ready: boolean;
  setSession: (access: string, user: User) => void;
  setUser: (user: User) => void;
  clear: () => void;
  markReady: () => void;
};

/** A non-secret hint that this browser has signed in before, so anonymous visitors skip the refresh call. */
const HINT = "sg_has_session";
const hint = (on: boolean) => {
  try {
    if (on) localStorage.setItem(HINT, "1");
    else localStorage.removeItem(HINT);
  } catch {
    /* storage unavailable: fall back to always refreshing */
  }
};
export const hasSessionHint = () => {
  try {
    return localStorage.getItem(HINT) === "1";
  } catch {
    return true;
  }
};

export const useAuth = create<AuthState>((set) => ({
  access: null,
  user: null,
  ready: false,
  setSession: (access, user) => { hint(true); set({ access, user }); },
  setUser: (user) => set({ user }),
  clear: () => { hint(false); set({ access: null, user: null }); },
  markReady: () => set({ ready: true }),
}));

export const isModerator = (u: User | null) => !!u && (u.role === "moderator" || u.role === "admin");
export const isAdmin = (u: User | null) => !!u && u.role === "admin";

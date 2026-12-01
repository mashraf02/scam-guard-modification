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

export const useAuth = create<AuthState>((set) => ({
  access: null,
  user: null,
  ready: false,
  setSession: (access, user) => set({ access, user }),
  setUser: (user) => set({ user }),
  clear: () => set({ access: null, user: null }),
  markReady: () => set({ ready: true }),
}));

export const isModerator = (u: User | null) => !!u && (u.role === "moderator" || u.role === "admin");
export const isAdmin = (u: User | null) => !!u && u.role === "admin";

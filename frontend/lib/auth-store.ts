"use client"
import { create } from "zustand"
import { persist, createJSONStorage, type StateStorage } from "zustand/middleware"

interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  email: string | null
  _hasHydrated: boolean
  setTokens: (access: string, refresh: string, email?: string) => void
  clear: () => void
  setHasHydrated: (state: boolean) => void
}

const serverStorage: StateStorage = {
  getItem: () => null,
  setItem: () => {},
  removeItem: () => {},
}

function authStorage(): StateStorage {
  return typeof window === "undefined" ? serverStorage : window.localStorage
}

export const useAuth = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      email: null,
      _hasHydrated: false,
      setTokens: (access, refresh, email) =>
        set({ accessToken: access, refreshToken: refresh, email: email ?? null }),
      clear: () =>
        set({ accessToken: null, refreshToken: null, email: null }),
      setHasHydrated: (s) => set({ _hasHydrated: s }),
    }),
    {
      name: "nutrition-auth",
      storage: createJSONStorage(authStorage),
      onRehydrateStorage: () => (state, error) => {
        // Always release protected layouts after the storage attempt. If an old
        // persisted payload is malformed, staying in "restoring session" hides
        // the login redirect and makes the app look down.
        if (error && typeof window !== "undefined") {
          console.warn("Could not restore auth session from localStorage.", error)
        }
        if (state) {
          state.setHasHydrated(true)
          return
        }
        useAuth.setState({ _hasHydrated: true })
      },
      partialize: (state) => ({
        accessToken: state.accessToken,
        refreshToken: state.refreshToken,
        email: state.email,
      }),
    },
  ),
)

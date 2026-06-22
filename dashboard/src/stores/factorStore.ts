import { create } from "zustand";
import client from "@/api/client";

interface FactorInfo {
  name: string;
  category: string;
  requires: string[];
  params: Record<string, unknown>;
}

interface FactorState {
  factors: FactorInfo[];
  loading: boolean;
  error: string | null;
  fetchFactors: (category?: string) => Promise<void>;
}

export const useFactorStore = create<FactorState>((set) => ({
  factors: [],
  loading: false,
  error: null,

  fetchFactors: async (category?: string) => {
    set({ loading: true, error: null });
    try {
      const params = category ? { category } : {};
      const res = await client.get("/factors", { params });
      set({ factors: res.data.factors ?? [], loading: false });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load factors";
      set({ error: msg, loading: false });
    }
  },
}));

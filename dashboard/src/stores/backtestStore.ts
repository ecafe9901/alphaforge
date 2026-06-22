import { create } from "zustand";
import client from "@/api/client";

interface StrategyInfo {
  id: string;
  name: string;
  max_positions: number;
  rebalance_freq: string;
  weight_scheme: string;
  created_at: string;
}

interface BacktestState {
  strategies: StrategyInfo[];
  loading: boolean;
  error: string | null;
  fetchStrategies: () => Promise<void>;
  createStrategy: (data: {
    name: string;
    max_positions?: number;
    rebalance_freq?: string;
    weight_scheme?: string;
  }) => Promise<string | null>;
  runBacktest: (
    strategyId: string,
    opts?: { start?: string; end?: string; mode?: string; t_plus_1?: boolean; price_limit_check?: boolean }
  ) => Promise<string | null>;
}

export const useBacktestStore = create<BacktestState>((set) => ({
  strategies: [],
  loading: false,
  error: null,

  fetchStrategies: async () => {
    set({ loading: true, error: null });
    try {
      const res = await client.get("/strategies");
      set({ strategies: res.data.strategies ?? [], loading: false });
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to load strategies";
      set({ error: msg, loading: false });
    }
  },

  createStrategy: async (data) => {
    try {
      const res = await client.post("/strategies", data);
      return res.data.id ?? null;
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to create strategy";
      set({ error: msg });
      return null;
    }
  },

  runBacktest: async (strategyId, opts) => {
    try {
      const res = await client.post(`/strategies/${strategyId}/backtest`, opts ?? {});
      return res.data.backtest_id ?? null;
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to run backtest";
      set({ error: msg });
      return null;
    }
  },
}));

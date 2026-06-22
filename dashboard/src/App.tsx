import { BrowserRouter, Routes, Route } from "react-router-dom";
import { ConfigProvider, theme } from "antd";
import zhCN from "antd/locale/zh_CN";
import Layout from "@/components/Layout";
import Overview from "@/pages/Overview";
import DataManager from "@/pages/data/DataManager";
import FactorExplorer from "@/pages/factors/FactorExplorer";
import FactorDetail from "@/pages/factors/FactorDetail";
import StrategyList from "@/pages/strategies/StrategyList";
import StrategyDesigner from "@/pages/strategies/StrategyDesigner";
import BacktestRunner from "@/pages/backtest/BacktestRunner";
import BacktestReport from "@/pages/backtest/BacktestReport";

export default function App() {
  return (
    <ConfigProvider
      locale={zhCN}
      theme={{
        algorithm: theme.defaultAlgorithm,
        token: {
          colorPrimary: "#1677ff",
          borderRadius: 6,
        },
      }}
    >
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route path="/" element={<Overview />} />
            <Route path="/data" element={<DataManager />} />
            <Route path="/factors" element={<FactorExplorer />} />
            <Route path="/factors/:id" element={<FactorDetail />} />
            <Route path="/strategies" element={<StrategyList />} />
            <Route path="/strategies/new" element={<StrategyDesigner />} />
            <Route path="/strategies/:id" element={<StrategyDesigner />} />
            <Route path="/backtest" element={<BacktestRunner />} />
            <Route path="/backtest/:id" element={<BacktestReport />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ConfigProvider>
  );
}

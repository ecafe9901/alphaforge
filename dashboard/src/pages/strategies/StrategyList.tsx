import { useEffect } from "react";
import { Button, Card, Table, Typography, Spin } from "antd";
import { PlusOutlined } from "@ant-design/icons";
import { useNavigate } from "react-router-dom";
import { useBacktestStore } from "@/stores/backtestStore";

export default function StrategyList() {
  const navigate = useNavigate();
  const { strategies, loading, fetchStrategies } = useBacktestStore();

  useEffect(() => {
    fetchStrategies();
  }, [fetchStrategies]);

  const columns = [
    { title: "策略名称", dataIndex: "name", key: "name" },
    {
      title: "调仓频率",
      dataIndex: "rebalance_freq",
      key: "rebalance_freq",
      render: (v: string) => {
        const labels: Record<string, string> = { daily: "每日", weekly: "每周", monthly: "每月" };
        return labels[v] || v;
      },
    },
    {
      title: "最大持仓",
      dataIndex: "max_positions",
      key: "max_positions",
    },
    {
      title: "权重方案",
      dataIndex: "weight_scheme",
      key: "weight_scheme",
      render: (v: string) => {
        const labels: Record<string, string> = { equal: "等权", signal_weighted: "信号加权", volatility_weighted: "波动率加权" };
        return labels[v] || v;
      },
    },
  ];

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 16 }}>
        <Typography.Title level={3} style={{ margin: 0 }}>
          策略管理
        </Typography.Title>
        <Button type="primary" icon={<PlusOutlined />} onClick={() => navigate("/strategies/new")}>
          新建策略
        </Button>
      </div>
      <Card>
        <Spin spinning={loading}>
          <Table
            columns={columns}
            dataSource={strategies}
            rowKey="id"
            pagination={false}
          />
        </Spin>
      </Card>
    </div>
  );
}

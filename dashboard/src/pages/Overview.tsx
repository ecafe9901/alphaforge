import { useEffect, useState } from "react";
import { Card, Col, Row, Statistic, Typography } from "antd";
import {
  ExperimentOutlined,
  FundOutlined,
  StockOutlined,
  DatabaseOutlined,
} from "@ant-design/icons";
import client from "@/api/client";
import { useFactorStore } from "@/stores/factorStore";
import { useBacktestStore } from "@/stores/backtestStore";

export default function Overview() {
  const { factors, fetchFactors } = useFactorStore();
  const { strategies, fetchStrategies } = useBacktestStore();
  const [dataStatus, setDataStatus] = useState<{
    tables: Record<string, number>;
  }>({ tables: {} });

  useEffect(() => {
    fetchFactors();
    fetchStrategies();
    client
      .get("/data/status")
      .then((res) => setDataStatus(res.data))
      .catch(() => {});
  }, [fetchFactors, fetchStrategies]);

  const tableCount = Object.keys(dataStatus.tables).length;
  const totalRows = Object.values(dataStatus.tables).reduce((a, b) => a + b, 0);

  const stats = [
    { title: "可用因子", value: factors.length, icon: <ExperimentOutlined />, color: "#1677ff" },
    { title: "策略数量", value: strategies.length, icon: <FundOutlined />, color: "#52c41a" },
    { title: "数据表数", value: tableCount, icon: <DatabaseOutlined />, color: "#fa8c16" },
    { title: "数据记录", value: totalRows, icon: <StockOutlined />, color: "#722ed1" },
  ];

  return (
    <div>
      <Typography.Title level={3}>AlphaForge 概览</Typography.Title>
      <Row gutter={[16, 16]}>
        {stats.map((s) => (
          <Col xs={24} sm={12} lg={6} key={s.title}>
            <Card>
              <Statistic
                title={s.title}
                value={s.value}
                prefix={s.icon}
                valueStyle={{ color: s.color }}
              />
            </Card>
          </Col>
        ))}
      </Row>
      <Card style={{ marginTop: 24 }}>
        <Typography.Text type="secondary">
          AlphaForge 是一个本地优先的 A 股量化策略研究平台，支持数据管理、因子工程、策略回测和绩效分析。
          请先配置数据源并下载数据。
        </Typography.Text>
      </Card>
    </div>
  );
}

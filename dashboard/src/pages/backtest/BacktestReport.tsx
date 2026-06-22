import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Button, Card, Col, Descriptions, Row, Spin, Statistic, Typography, message } from "antd";
import {
  ArrowUpOutlined,
  ArrowDownOutlined,
  FallOutlined,
  ReloadOutlined,
} from "@ant-design/icons";
import client from "@/api/client";
import EquityCurve from "@/charts/EquityCurve";

interface BacktestData {
  metrics: Record<string, number>;
  n_periods: number;
  returns?: Array<{ date: string; value: number }>;
}

export default function BacktestReport() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<BacktestData | null>(null);
  const [loading, setLoading] = useState(true);

  const fetchReport = () => {
    if (!id) return;
    setLoading(true);
    client
      .get(`/backtests/${id}`)
      .then((res) => setData(res.data))
      .catch(() => message.error("无法加载回测结果"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    fetchReport();
  }, [id]);

  const m = data?.metrics ?? {};
  const cumRet = m.cumulative_return ?? 0;
  const annRet = m.annualized_return ?? 0;
  const sharpe = m.sharpe_ratio ?? 0;
  const maxDd = m.max_drawdown ?? 0;

  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <Typography.Title level={3}>回测报告: {id}</Typography.Title>
        <Button icon={<ReloadOutlined />} onClick={fetchReport} loading={loading}>
          刷新
        </Button>
      </div>

      <Spin spinning={loading} tip="加载回测结果...">
        <Row gutter={[16, 16]}>
          <Col xs={12} sm={6}>
            <Card>
              <Statistic
                title="累计收益"
                value={cumRet * 100}
                precision={2}
                suffix="%"
                valueStyle={{ color: cumRet >= 0 ? "#3f8600" : "#cf1322" }}
                prefix={cumRet >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />}
              />
            </Card>
          </Col>
          <Col xs={12} sm={6}>
            <Card>
              <Statistic
                title="年化收益"
                value={annRet * 100}
                precision={2}
                suffix="%"
              />
            </Card>
          </Col>
          <Col xs={12} sm={6}>
            <Card>
              <Statistic
                title="Sharpe 比率"
                value={sharpe}
                precision={2}
                valueStyle={{ color: sharpe > 1 ? "#3f8600" : sharpe > 0 ? "#fa8c16" : "#cf1322" }}
              />
            </Card>
          </Col>
          <Col xs={12} sm={6}>
            <Card>
              <Statistic
                title="最大回撤"
                value={maxDd * 100}
                precision={2}
                suffix="%"
                valueStyle={{ color: "#cf1322" }}
                prefix={<FallOutlined />}
              />
            </Card>
          </Col>
        </Row>

        <Card style={{ marginTop: 16 }}>
          <EquityCurve returns={data?.returns ?? []} />
        </Card>

        <Card style={{ marginTop: 16 }}>
          <Descriptions title="详细指标" column={2} bordered>
            <Descriptions.Item label="夏普比率">{sharpe.toFixed(4)}</Descriptions.Item>
            <Descriptions.Item label="索提诺比率">{(m.sortino_ratio ?? 0).toFixed(4)}</Descriptions.Item>
            <Descriptions.Item label="Alpha">{(m.alpha ?? 0).toFixed(4)}</Descriptions.Item>
            <Descriptions.Item label="Beta">{(m.beta ?? 0).toFixed(4)}</Descriptions.Item>
            <Descriptions.Item label="胜率">{(m.hit_rate ?? 0).toFixed(2)}</Descriptions.Item>
            <Descriptions.Item label="盈亏比">{(m.profit_loss_ratio ?? 0).toFixed(2)}</Descriptions.Item>
            <Descriptions.Item label="年化波动">{(m.annualized_vol ?? 0).toFixed(2)}</Descriptions.Item>
            <Descriptions.Item label="Calmar 比率">{(m.calmar_ratio ?? 0).toFixed(4)}</Descriptions.Item>
          </Descriptions>
        </Card>
      </Spin>
    </div>
  );
}

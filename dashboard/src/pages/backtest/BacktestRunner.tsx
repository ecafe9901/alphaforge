import { useEffect, useState } from "react";
import { Button, Card, DatePicker, Form, Select, Typography, message, Spin } from "antd";
import { PlayCircleOutlined } from "@ant-design/icons";
import { useNavigate } from "react-router-dom";
import { useBacktestStore } from "@/stores/backtestStore";

export default function BacktestRunner() {
  const [form] = Form.useForm();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const { strategies, loading: storeLoading, fetchStrategies, runBacktest } = useBacktestStore();

  useEffect(() => {
    fetchStrategies();
  }, [fetchStrategies]);

  const handleRun = async () => {
    try {
      const values = await form.validateFields();
      setLoading(true);
      const backtestId = await runBacktest(values.strategyId, {
        start: values.dateRange?.[0]?.format("YYYY-MM-DD") ?? "",
        end: values.dateRange?.[1]?.format("YYYY-MM-DD") ?? "",
        mode: values.mode ?? "vectorized",
      });
      if (backtestId) {
        message.success("回测已触发");
        navigate(`/backtest/${backtestId}`);
      } else {
        message.error("无法启动回测");
      }
    } catch {
      message.error("请选择策略并填写回测参数");
    }
    setLoading(false);
  };

  return (
    <div>
      <Typography.Title level={3}>回测运行</Typography.Title>
      <Card>
        <Spin spinning={storeLoading}>
          <Form form={form} layout="vertical" style={{ maxWidth: 600 }}>
            <Form.Item label="策略" name="strategyId" rules={[{ required: true, message: "请选择策略" }]}>
              <Select
                placeholder="选择已有策略"
                options={strategies.map((s) => ({ value: s.id, label: s.name }))}
              />
            </Form.Item>
            <Form.Item label="回测区间" name="dateRange">
              <DatePicker.RangePicker style={{ width: "100%" }} />
            </Form.Item>
            <Form.Item label="回测模式" name="mode" initialValue="vectorized">
              <Select
                options={[
                  { value: "vectorized", label: "向量化回测 (快速)" },
                  { value: "event_driven", label: "事件驱动 (逼真)" },
                ]}
              />
            </Form.Item>
            <Form.Item>
              <Button
                type="primary"
                icon={<PlayCircleOutlined />}
                onClick={handleRun}
                loading={loading}
                size="large"
              >
                运行回测
              </Button>
            </Form.Item>
          </Form>
        </Spin>
      </Card>
    </div>
  );
}

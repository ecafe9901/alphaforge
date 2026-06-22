import { useEffect } from "react";
import { Button, Card, Form, Input, InputNumber, Select, Typography, message } from "antd";
import { useNavigate, useParams } from "react-router-dom";
import { useBacktestStore } from "@/stores/backtestStore";
import client from "@/api/client";

export default function StrategyDesigner() {
  const [form] = Form.useForm();
  const navigate = useNavigate();
  const { id } = useParams<{ id: string }>();
  const { createStrategy } = useBacktestStore();
  const isEdit = Boolean(id);

  useEffect(() => {
    if (!id) return;
    client.get("/strategies").then((res) => {
      const strategies = res.data.strategies ?? [];
      const existing = strategies.find((s: { id: string }) => s.id === id);
      if (existing) {
        form.setFieldsValue({
          name: existing.name,
          freq: existing.rebalance_freq,
          weight_scheme: existing.weight_scheme,
          maxPositions: existing.max_positions,
        });
      }
    }).catch(() => {});
  }, [id, form]);

  const handleSave = async () => {
    try {
      const values = await form.validateFields();
      const newId = await createStrategy({
        name: values.name,
        max_positions: values.maxPositions ?? 20,
        rebalance_freq: values.freq ?? "monthly",
        weight_scheme: values.weight_scheme ?? "equal",
      });
      if (newId) {
        message.success(isEdit ? "策略已更新" : "策略创建成功");
        navigate("/strategies");
      } else {
        message.error(isEdit ? "更新策略失败" : "创建策略失败");
      }
    } catch {
      message.error("请完善表单");
    }
  };

  return (
    <div>
      <Typography.Title level={3}>{isEdit ? "编辑策略" : "策略设计器"}</Typography.Title>
      <Card>
        <Form form={form} layout="vertical" style={{ maxWidth: 600 }}>
          <Form.Item label="策略名称" name="name" rules={[{ required: true, message: "请输入策略名称" }]}>
            <Input placeholder="例如：动量策略" />
          </Form.Item>
          <Form.Item label="调仓频率" name="freq" initialValue="monthly">
            <Select
              options={[
                { value: "daily", label: "每日" },
                { value: "weekly", label: "每周" },
                { value: "monthly", label: "每月" },
              ]}
            />
          </Form.Item>
          <Form.Item label="权重方案" name="weight_scheme" initialValue="equal">
            <Select
              options={[
                { value: "equal", label: "等权" },
                { value: "signal_weighted", label: "信号加权" },
              ]}
            />
          </Form.Item>
          <Form.Item label="最大持仓数" name="maxPositions" initialValue={20}>
            <InputNumber min={1} max={500} style={{ width: "100%" }} />
          </Form.Item>
          <Form.Item>
            <Button type="primary" onClick={handleSave}>
              保存策略
            </Button>
          </Form.Item>
        </Form>
      </Card>
    </div>
  );
}

import { useEffect, useState } from "react";
import { Alert, Card, Select, Table, Tag, Typography } from "antd";
import { useNavigate } from "react-router-dom";
import client from "@/api/client";

interface FactorRecord {
  name: string;
  category: string;
  requires: string[];
}

const CATEGORY_LABELS: Record<string, string> = {
  technical: "技术因子",
  fundamental: "基本面因子",
  alternative: "A股特色",
};

const CATEGORY_COLORS: Record<string, string> = {
  technical: "blue",
  fundamental: "green",
  alternative: "purple",
};

export default function FactorExplorer() {
  const navigate = useNavigate();
  const [factors, setFactors] = useState<FactorRecord[]>([]);
  const [category, setCategory] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchFactors = async (cat?: string) => {
    setLoading(true);
    setError(null);
    try {
      const params = cat ? { category: cat } : {};
      const res = await client.get("/factors", { params });
      setFactors(res.data.factors ?? []);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "加载因子列表失败");
    }
    setLoading(false);
  };

  useEffect(() => {
    fetchFactors(category || undefined);
  }, [category]);

  const columns = [
    { title: "因子名称", dataIndex: "name", key: "name" },
    {
      title: "类别",
      dataIndex: "category",
      key: "category",
      render: (c: string) => (
        <Tag color={CATEGORY_COLORS[c] || "default"}>
          {CATEGORY_LABELS[c] || c}
        </Tag>
      ),
    },
    {
      title: "所需数据",
      dataIndex: "requires",
      key: "requires",
      render: (r: string[]) => (r ?? []).join(", "),
    },
  ];

  return (
    <div>
      <Typography.Title level={3}>因子探索</Typography.Title>
      <Card>
        <Select
          value={category}
          onChange={setCategory}
          style={{ width: 200, marginBottom: 16 }}
          allowClear
          placeholder="全部类别"
          options={[
            { value: "technical", label: "技术因子" },
            { value: "fundamental", label: "基本面因子" },
            { value: "alternative", label: "A股特色" },
          ]}
        />
        {error && <Alert message={error} type="error" showIcon style={{ marginBottom: 16 }} closable onClose={() => setError(null)} />}
        <Table
          columns={columns}
          dataSource={factors}
          loading={loading}
          locale={{ emptyText: loading ? "加载中..." : "暂无因子数据" }}
          rowKey="name"
          onRow={(record) => ({
            onClick: () => navigate(`/factors/${record.name}`),
            style: { cursor: "pointer" },
          })}
          pagination={{ pageSize: 20 }}
        />
      </Card>
    </div>
  );
}

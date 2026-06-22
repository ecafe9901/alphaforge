import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Alert, Card, Descriptions, Spin, Tag, Typography } from "antd";
import client from "@/api/client";

interface FactorDetailData {
  name: string;
  category: string;
  requires: string[];
  params: Record<string, unknown>;
}

const CATEGORY_LABELS: Record<string, string> = {
  technical: "技术因子",
  fundamental: "基本面因子",
  alternative: "A股特色",
};

export default function FactorDetail() {
  const { id } = useParams<{ id: string }>();
  const [detail, setDetail] = useState<FactorDetailData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) {
      setError("缺少因子 ID");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    client
      .get(`/factors/${id}`)
      .then((res) => setDetail(res.data))
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "加载因子详情失败");
      })
      .finally(() => setLoading(false));
  }, [id]);

  if (!id) {
    return (
      <div>
        <Typography.Title level={3}>因子详情</Typography.Title>
        <Card><Typography.Text type="danger">未指定因子 ID</Typography.Text></Card>
      </div>
    );
  }

  if (loading) {
    return (
      <div>
        <Typography.Title level={3}>因子详情: {id}</Typography.Title>
        <Card><Spin tip="加载中..." /></Card>
      </div>
    );
  }

  if (error) {
    return (
      <div>
        <Typography.Title level={3}>因子详情: {id}</Typography.Title>
        <Card><Alert message={error} type="error" /></Card>
      </div>
    );
  }

  if (!detail) {
    return (
      <div>
        <Typography.Title level={3}>因子详情: {id}</Typography.Title>
        <Card><Typography.Text type="danger">未找到该因子</Typography.Text></Card>
      </div>
    );
  }

  return (
    <div>
      <Typography.Title level={3}>因子详情: {detail.name}</Typography.Title>
      <Card>
        <Descriptions column={2} bordered>
          <Descriptions.Item label="名称">{detail.name}</Descriptions.Item>
          <Descriptions.Item label="类别">
            <Tag color={detail.category === "technical" ? "blue" : detail.category === "fundamental" ? "green" : "purple"}>
              {CATEGORY_LABELS[detail.category] || detail.category}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="所需数据列">{(detail.requires ?? []).join(", ")}</Descriptions.Item>
          <Descriptions.Item label="参数">
            {Object.keys(detail.params ?? {}).length > 0
              ? Object.entries(detail.params).map(([k, v]) => `${k}=${v}`).join(", ")
              : "无"}
          </Descriptions.Item>
        </Descriptions>
      </Card>
    </div>
  );
}

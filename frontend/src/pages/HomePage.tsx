import { useNavigate } from "react-router-dom";
import { Row, Col, Card, Typography, Space, Statistic, Tag } from "antd";
import {
  MessageOutlined,
  BarChartOutlined,
  ArrowRightOutlined,
  CheckCircleOutlined,
  ExclamationCircleOutlined,
} from "@ant-design/icons";
import { useEffect, useState } from "react";
import api from "../api/client";

const { Title, Text, Paragraph } = Typography;

export default function HomePage() {
  const navigate = useNavigate();
  const [status, setStatus] = useState<Record<string, string>>({});

  useEffect(() => {
    api
      .get("/health")
      .then((r) => {
        const s: Record<string, string> = {};
        const b = r.data.backends || {};
        for (const [k, v] of Object.entries<any>(b)) {
          s[k] = v?.status || "unknown";
        }
        setStatus(s);
      })
      .catch(() => {});
  }, []);

  const cards = [
    {
      key: "/chat",
      title: "智能问答",
      desc: "基于 RAG 的企业知识库问答系统，支持多轮对话和知识库管理",
      icon: <MessageOutlined style={{ fontSize: 32, color: "#1677ff" }} />,
      bg: "#e6f4ff",
    },
    {
      key: "/analytics",
      title: "数据分析",
      desc: "自然语言生成 SQL 查询，安全模式确认，自带图表可视化",
      icon: <BarChartOutlined style={{ fontSize: 32, color: "#52c41a" }} />,
      bg: "#f6ffed",
    },
  ];

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Title level={3} style={{ marginBottom: 4 }}>
          工作台
        </Title>
        <Text type="secondary">欢迎使用 AI Agents 企业平台</Text>
      </div>

      {/* Status bar */}
      <Card size="small" style={{ marginBottom: 24 }}>
        <Row gutter={16}>
          {Object.entries(status).map(([svc, st]) => (
            <Col key={svc}>
              <Space size={4}>
                {st === "ok" ? (
                  <CheckCircleOutlined style={{ color: "#52c41a" }} />
                ) : (
                  <ExclamationCircleOutlined style={{ color: "#ff4d4f" }} />
                )}
                <Text>{svc}</Text>
                <Tag color={st === "ok" ? "green" : "red"}>
                  {st === "ok" ? "正常" : "离线"}
                </Tag>
              </Space>
            </Col>
          ))}
        </Row>
      </Card>

      {/* Agent cards */}
      <Row gutter={[24, 24]}>
        {cards.map((c) => (
          <Col xs={24} md={8} key={c.key}>
            <Card
              hoverable
              onClick={() => navigate(c.key)}
              style={{ height: "100%" }}
            >
              <Space direction="vertical" size={12} style={{ width: "100%" }}>
                <div
                  style={{
                    width: 56,
                    height: 56,
                    borderRadius: 12,
                    background: c.bg,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {c.icon}
                </div>
                <div>
                  <Title level={4} style={{ marginBottom: 4 }}>
                    {c.title}
                  </Title>
                  <Paragraph type="secondary" style={{ marginBottom: 12 }}>
                    {c.desc}
                  </Paragraph>
                </div>
                <Text style={{ color: "#1677ff" }}>
                  进入 <ArrowRightOutlined />
                </Text>
              </Space>
            </Card>
          </Col>
        ))}
      </Row>

      {/* Stats row */}
      <Row gutter={[24, 24]} style={{ marginTop: 24 }}>
        <Col xs={24} md={12}>
          <Card>
            <Statistic
              title="今日对话"
              value={0}
              prefix={<MessageOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} md={12}>
          <Card>
            <Statistic
              title="今日查询"
              value={0}
              prefix={<BarChartOutlined />}
            />
          </Card>
        </Col>
      </Row>
    </div>
  );
}

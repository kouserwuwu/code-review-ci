import {
  Card,
  Row,
  Col,
  Typography,
  Descriptions,
  Avatar,
  Divider,
} from "antd";
import { UserOutlined } from "@ant-design/icons";

const { Title } = Typography;

export default function ProfilePage() {
  return (
    <div>
      <Title level={3} style={{ marginBottom: 24 }}>
        个人中心
      </Title>

      <Row gutter={[24, 24]}>
        <Col xs={24} md={8}>
          <Card>
            <div
              style={{
                textAlign: "center",
                padding: "24px 0",
              }}
            >
              <Avatar size={80} icon={<UserOutlined />} />
              <Title level={4} style={{ marginTop: 16, marginBottom: 4 }}>
                管理员
              </Title>
              <Typography.Text type="secondary">内部员工</Typography.Text>
            </div>
            <Divider />
            <Descriptions column={1} size="small">
              <Descriptions.Item label="用户 ID">
                <Typography.Text code>
                  {localStorage.getItem("oa_user_id") || "anonymous"}
                </Typography.Text>
              </Descriptions.Item>
              <Descriptions.Item label="角色">
                管理员
              </Descriptions.Item>
            </Descriptions>
          </Card>
        </Col>

        <Col xs={24} md={16}>
          <Card title="使用说明">
            <Typography.Paragraph>
              <strong>智能问答：</strong>
              基于 RAG 的企业内部知识库问答系统。支持多轮对话，知识库热重载。使用左侧「智能问答」菜单进入。
            </Typography.Paragraph>
            <Typography.Paragraph>
              <strong>数据分析：</strong>
              自然语言生成 SQL 查询，安全模式需人工确认后执行。支持图表可视化和 CSV 导出。使用左侧「数据分析」菜单进入。
            </Typography.Paragraph>
          </Card>

          <Card title="快捷入口" style={{ marginTop: 16 }}>
            <Row gutter={16}>
              {[
                { path: "/chat", label: "智能问答", desc: "企业内部知识库对话" },
                { path: "/analytics", label: "数据分析", desc: "自然语言查数据" },
              ].map((item) => (
                <Col xs={24} sm={12} key={item.path}>
                  <Card
                    hoverable
                    size="small"
                    onClick={() => (window.location.href = item.path)}
                  >
                    <Typography.Text strong>{item.label}</Typography.Text>
                    <br />
                    <Typography.Text type="secondary" style={{ fontSize: 12 }}>
                      {item.desc}
                    </Typography.Text>
                  </Card>
                </Col>
              ))}
            </Row>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

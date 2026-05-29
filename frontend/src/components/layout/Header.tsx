import { Layout, Space, Badge, Avatar, Typography } from "antd";
import { UserOutlined, BellOutlined } from "@ant-design/icons";

const { Header: AntHeader } = Layout;
const { Text } = Typography;

export default function Header() {
  return (
    <AntHeader
      style={{
        background: "#fff",
        padding: "0 24px",
        display: "flex",
        alignItems: "center",
        justifyContent: "flex-end",
        borderBottom: "1px solid #f0f0f0",
        height: 64,
      }}
    >
      <Space size={24}>
        <Badge count={0} size="small">
          <BellOutlined style={{ fontSize: 18, cursor: "pointer" }} />
        </Badge>
        <Space size={8}>
          <Avatar size={32} icon={<UserOutlined />} />
          <Text>管理员</Text>
        </Space>
      </Space>
    </AntHeader>
  );
}

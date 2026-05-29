import { useNavigate, useLocation } from "react-router-dom";
import { Layout, Menu } from "antd";
import {
  HomeOutlined,
  MessageOutlined,
  BarChartOutlined,
  UserOutlined,
} from "@ant-design/icons";

const { Sider } = Layout;

const menuItems = [
  { key: "/", icon: <HomeOutlined />, label: "工作台" },
  { key: "/chat", icon: <MessageOutlined />, label: "智能问答" },
  { key: "/analytics", icon: <BarChartOutlined />, label: "数据分析" },
  { key: "/profile", icon: <UserOutlined />, label: "个人中心" },
];

export default function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <Sider
      width={200}
      style={{
        background: "#fff",
        borderRight: "1px solid #f0f0f0",
        height: "100vh",
        position: "fixed",
        left: 0,
        top: 0,
        bottom: 0,
        zIndex: 10,
      }}
    >
      <div
        style={{
          height: 64,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          borderBottom: "1px solid #f0f0f0",
          fontWeight: 700,
          fontSize: 16,
          color: "#1677ff",
        }}
      >
        AI Agents
      </div>
      <Menu
        mode="inline"
        selectedKeys={[location.pathname]}
        items={menuItems}
        onClick={({ key }) => navigate(key)}
        style={{ borderRight: 0, marginTop: 8 }}
      />
    </Sider>
  );
}

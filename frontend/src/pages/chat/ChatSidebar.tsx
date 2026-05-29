import { useState, useEffect, useCallback } from "react";
import { Button, List, Typography, Space, Tag, message, Popconfirm } from "antd";
import {
  PlusOutlined,
  DeleteOutlined,
  MessageOutlined,
  FolderOpenOutlined,
} from "@ant-design/icons";
import {
  listConversations,
  getMessages,
  closeConversation,
  clearMemory,
  Conversation,
} from "../../api/chatbot";
import { useChatStore } from "../../stores/chatStore";
import dayjs from "dayjs";

const { Text } = Typography;

export default function ChatSidebar() {
  const [convs, setConvs] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(false);
  const { clearMessages } = useChatStore();

  const loadConvs = useCallback(async () => {
    try {
      const r = await listConversations();
      setConvs(r.conversations);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    loadConvs();
  }, [loadConvs]);

  const handleNewChat = async () => {
    try {
      await clearMemory();
      clearMessages();
      message.success("已创建新对话");
      await loadConvs();
    } catch {
      message.error("操作失败");
    }
  };

  const handleLoadConv = async (id: string) => {
    setLoading(true);
    try {
      const r = await getMessages(id);
      clearMessages();
      const store = useChatStore.getState();
      r.messages.forEach((m) => {
        store.addMessage({
          role: m.role as "user" | "assistant",
          content: m.content,
        });
      });
      message.success(`已加载 ${r.messages.length} 条消息`);
    } catch {
      message.error("加载失败");
    } finally {
      setLoading(false);
    }
  };

  const handleClose = async (id: string) => {
    try {
      await closeConversation(id);
      await loadConvs();
      message.success("对话已关闭");
    } catch {
      message.error("操作失败");
    }
  };

  return (
    <div
      style={{
        height: "100%",
        display: "flex",
        flexDirection: "column",
        padding: 12,
      }}
    >
      <Button
        type="primary"
        icon={<PlusOutlined />}
        onClick={handleNewChat}
        block
        style={{ marginBottom: 12 }}
      >
        新建对话
      </Button>

      <Button
        icon={<DeleteOutlined />}
        onClick={handleNewChat}
        size="small"
        block
        style={{ marginBottom: 16 }}
      >
        清除记忆
      </Button>

      <div style={{ flex: 1, overflow: "auto" }}>
        <Text
          type="secondary"
          style={{ fontSize: 12, marginBottom: 8, display: "block" }}
        >
          历史对话
        </Text>
        <List
          loading={loading}
          dataSource={convs}
          locale={{ emptyText: "暂无对话记录" }}
          renderItem={(c) => (
            <List.Item
              style={{
                cursor: "pointer",
                padding: "8px 4px",
                borderRadius: 6,
              }}
              onClick={() => handleLoadConv(c.id)}
              actions={[
                <Popconfirm
                  title="确定关闭此对话?"
                  onConfirm={(e) => {
                    e?.stopPropagation();
                    handleClose(c.id);
                  }}
                  onCancel={(e) => e?.stopPropagation()}
                  key="close"
                >
                  <DeleteOutlined
                    style={{ fontSize: 12 }}
                    onClick={(e) => e.stopPropagation()}
                  />
                </Popconfirm>,
              ]}
            >
              <List.Item.Meta
                avatar={
                  <FolderOpenOutlined
                    style={{ color: c.status === "active" ? "#52c41a" : "#999" }}
                  />
                }
                title={
                  <Text style={{ fontSize: 13 }} ellipsis>
                    {c.id.slice(0, 8)}
                  </Text>
                }
                description={
                  <Text type="secondary" style={{ fontSize: 11 }}>
                    {dayjs.unix(c.updated_at).format("MM-DD HH:mm")}
                  </Text>
                }
              />
            </List.Item>
          )}
        />
      </div>
    </div>
  );
}

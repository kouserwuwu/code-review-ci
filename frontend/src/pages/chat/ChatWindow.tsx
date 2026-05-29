import { useState, useRef, useEffect } from "react";
import {
  Input,
  Button,
  Typography,
  Spin,
  Collapse,
  Tag,
  Space,
  Empty,
} from "antd";
import { SendOutlined, BulbOutlined, LinkOutlined } from "@ant-design/icons";
import ReactMarkdown from "react-markdown";
import { sendMessage } from "../../api/chatbot";
import { useChatStore } from "../../stores/chatStore";

const { Text } = Typography;

export default function ChatWindow() {
  const { messages, addMessage, loading, setLoading } = useChatStore();
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async () => {
    const text = input.trim();
    if (!text || loading) return;
    setInput("");
    addMessage({ role: "user", content: text });
    setLoading(true);

    try {
      const r = await sendMessage(text);
      addMessage({
        role: "assistant",
        content: r.answer,
        thoughtProcess: r.thought_process,
        sources: r.sources,
      });
    } catch {
      addMessage({
        role: "assistant",
        content: "抱歉，请求失败，请检查后端服务是否运行。",
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        flex: 1,
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
      }}
    >
      {/* Messages area */}
      <div
        style={{
          flex: 1,
          overflow: "auto",
          padding: "16px 24px",
        }}
      >
        {messages.length === 0 && (
          <div
            style={{
              height: "100%",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <Empty description="开始对话吧" />
          </div>
        )}

        {messages.map((msg, i) => (
          <div
            key={i}
            style={{
              marginBottom: 16,
              display: "flex",
              justifyContent: msg.role === "user" ? "flex-end" : "flex-start",
            }}
          >
            <div
              style={{
                maxWidth: "75%",
                padding: "12px 16px",
                borderRadius: 12,
                background:
                  msg.role === "user" ? "#1677ff" : "#f5f5f5",
                color: msg.role === "user" ? "#fff" : "#333",
              }}
            >
              {msg.role === "assistant" ? (
                <ReactMarkdown>{msg.content}</ReactMarkdown>
              ) : (
                <div>{msg.content}</div>
              )}

              {/* Thought process */}
              {msg.thoughtProcess && msg.thoughtProcess.length > 0 && (
                <Collapse
                  ghost
                  size="small"
                  items={[
                    {
                      key: "thought",
                      label: (
                        <Space size={4}>
                          <BulbOutlined />
                          <span style={{ fontSize: 12 }}>
                            思考过程 ({msg.thoughtProcess.length} 步)
                          </span>
                        </Space>
                      ),
                      children: (
                        <div
                          style={{
                            fontSize: 12,
                            color: "#666",
                            whiteSpace: "pre-wrap",
                          }}
                        >
                          {msg.thoughtProcess.map((s, j) => (
                            <div key={j} style={{ marginBottom: 4 }}>
                              {s}
                            </div>
                          ))}
                        </div>
                      ),
                    },
                  ]}
                  style={{ marginTop: 8, background: "transparent" }}
                />
              )}

              {/* Sources */}
              {msg.sources && msg.sources.length > 0 && (
                <Collapse
                  ghost
                  size="small"
                  items={[
                    {
                      key: "sources",
                      label: (
                        <Space size={4}>
                          <LinkOutlined />
                          <span style={{ fontSize: 12 }}>
                            引用来源 ({msg.sources.length})
                          </span>
                        </Space>
                      ),
                      children: (
                        <div style={{ fontSize: 12 }}>
                          {msg.sources.map((s, j) => (
                            <div
                              key={j}
                              style={{
                                marginBottom: 6,
                                padding: 8,
                                background: "rgba(0,0,0,0.02)",
                                borderRadius: 6,
                              }}
                            >
                              <Tag color="blue" style={{ marginBottom: 4 }}>
                                {s.document}
                              </Tag>
                              {s.score != null && (
                                <Text
                                  type="secondary"
                                  style={{ fontSize: 11, marginLeft: 4 }}
                                >
                                  相关度: {s.score}
                                </Text>
                              )}
                              <div style={{ color: "#666", marginTop: 4 }}>
                                {s.chunk}
                              </div>
                            </div>
                          ))}
                        </div>
                      ),
                    },
                  ]}
                  style={{ marginTop: 8, background: "transparent" }}
                />
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div style={{ textAlign: "center", marginBottom: 16 }}>
            <Spin size="small" />
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div
        style={{
          borderTop: "1px solid #f0f0f0",
          padding: "12px 24px",
          display: "flex",
          gap: 12,
        }}
      >
        <Input.TextArea
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
          placeholder="输入您的问题... (Enter 发送, Shift+Enter 换行)"
          autoSize={{ minRows: 1, maxRows: 4 }}
          style={{ flex: 1 }}
        />
        <Button
          type="primary"
          icon={<SendOutlined />}
          onClick={handleSend}
          loading={loading}
        >
          发送
        </Button>
      </div>
    </div>
  );
}

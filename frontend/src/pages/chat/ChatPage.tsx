import { useState, useEffect } from "react";
import { Row, Col } from "antd";
import ChatSidebar from "./ChatSidebar";
import ChatWindow from "./ChatWindow";
import KnowledgePanel from "./KnowledgePanel";

export default function ChatPage() {
  const [showKnowledge, setShowKnowledge] = useState(false);

  return (
    <Row gutter={0} style={{ height: "calc(100vh - 112px)" }}>
      {/* Left: Conversation history */}
      <Col
        style={{
          width: 260,
          height: "100%",
          background: "#fff",
          borderRight: "1px solid #f0f0f0",
        }}
      >
        <ChatSidebar />
      </Col>

      {/* Center: Chat */}
      <Col
        style={{
          flex: 1,
          height: "100%",
          display: "flex",
          flexDirection: "column",
          background: "#fff",
        }}
      >
        <ChatWindow />
      </Col>

      {/* Right: Knowledge panel toggle */}
      {showKnowledge && (
        <Col
          style={{
            width: 320,
            height: "100%",
            background: "#fff",
            borderLeft: "1px solid #f0f0f0",
            overflow: "auto",
          }}
        >
          <KnowledgePanel onClose={() => setShowKnowledge(false)} />
        </Col>
      )}
    </Row>
  );
}

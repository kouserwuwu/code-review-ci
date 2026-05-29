import { useState, useEffect } from "react";
import {
  Button,
  List,
  Typography,
  message,
  Modal,
  Input,
  Popconfirm,
  Space,
} from "antd";
import {
  ReloadOutlined,
  PlusOutlined,
  DeleteOutlined,
  FileTextOutlined,
  CloseOutlined,
} from "@ant-design/icons";
import {
  listKnowledge,
  reloadKnowledge,
  addKnowledge,
  deleteKnowledge,
} from "../../api/chatbot";

const { Text, Title } = Typography;
const { TextArea } = Input;

export default function KnowledgePanel({ onClose }: { onClose: () => void }) {
  const [docs, setDocs] = useState<Array<{ name: string; size: number }>>([]);
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newContent, setNewContent] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const r = await listKnowledge();
      setDocs(r.documents);
    } catch {
      message.error("加载知识库失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleReload = async () => {
    try {
      await reloadKnowledge();
      message.success("知识库已重载");
      await load();
    } catch {
      message.error("重载失败");
    }
  };

  const handleAdd = async () => {
    if (!newName.trim() || !newContent.trim()) return;
    setSubmitting(true);
    try {
      await addKnowledge(newName.trim(), newContent);
      message.success("文档已添加");
      setModalOpen(false);
      setNewName("");
      setNewContent("");
      await load();
    } catch {
      message.error("添加失败");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (name: string) => {
    try {
      await deleteKnowledge(name);
      message.success("已删除");
      await load();
    } catch {
      message.error("删除失败");
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 16,
        }}
      >
        <Title level={5} style={{ margin: 0 }}>
          知识库管理
        </Title>
        <Button
          type="text"
          icon={<CloseOutlined />}
          onClick={onClose}
          size="small"
        />
      </div>

      <Space style={{ marginBottom: 12 }}>
        <Button
          size="small"
          icon={<ReloadOutlined />}
          onClick={handleReload}
          loading={loading}
        >
          重载
        </Button>
        <Button
          size="small"
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setModalOpen(true)}
        >
          添加
        </Button>
      </Space>

      <List
        loading={loading}
        dataSource={docs}
        locale={{ emptyText: "暂无文档" }}
        renderItem={(doc) => (
          <List.Item
            actions={[
              <Popconfirm
                title="确定删除?"
                onConfirm={() => handleDelete(doc.name)}
                key="del"
              >
                <Button type="text" danger size="small" icon={<DeleteOutlined />} />
              </Popconfirm>,
            ]}
          >
            <List.Item.Meta
              avatar={<FileTextOutlined style={{ fontSize: 18 }} />}
              title={<Text style={{ fontSize: 13 }}>{doc.name}</Text>}
              description={
                <Text type="secondary" style={{ fontSize: 11 }}>
                  {(doc.size / 1024).toFixed(1)} KB
                </Text>
              }
            />
          </List.Item>
        )}
      />

      <Modal
        title="添加知识库文档"
        open={modalOpen}
        onCancel={() => setModalOpen(false)}
        onOk={handleAdd}
        confirmLoading={submitting}
        okText="上传"
        cancelText="取消"
      >
        <div style={{ marginBottom: 12 }}>
          <Text>文档名称</Text>
          <Input
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="example.txt"
            style={{ marginTop: 4 }}
          />
        </div>
        <div>
          <Text>文档内容</Text>
          <TextArea
            value={newContent}
            onChange={(e) => setNewContent(e.target.value)}
            placeholder="输入文档内容..."
            rows={6}
            style={{ marginTop: 4 }}
          />
        </div>
      </Modal>
    </div>
  );
}

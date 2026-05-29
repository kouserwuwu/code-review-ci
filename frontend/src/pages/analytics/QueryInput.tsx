import { useState, useRef, useEffect } from "react";
import {
  Input,
  Button,
  Switch,
  Typography,
  Card,
  Space,
  Tag,
  Spin,
  Alert,
  Steps,
  Table,
} from "antd";
import {
  SendOutlined,
  SafetyOutlined,
  CheckOutlined,
  CloseOutlined,
  CodeOutlined,
  TableOutlined,
} from "@ant-design/icons";
import ReactMarkdown from "react-markdown";
import { queryData, confirmQuery } from "../../api/nl2sql";
import { TableInfo } from "./AnalyticsPage";

const { Text, Title } = Typography;
const { TextArea } = Input;

/** Parse Markdown table from text, return columns + dataSource for Ant Table */
function parseMarkdownTable(text: string): { columns: any[]; data: any[] } | null {
  const lines = text.split("\n");
  let headerIdx = -1, sepIdx = -1;
  for (let i = 0; i < lines.length; i++) {
    const trimmed = lines[i].trim();
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      if (headerIdx === -1) { headerIdx = i; }
      else if (sepIdx === -1 && /^\|[\s\-:|]+\|$/.test(trimmed)) { sepIdx = i; break; }
      else { headerIdx = i; } // reset if separator not immediately after
    }
  }
  if (headerIdx === -1 || sepIdx !== headerIdx + 1) return null;

  const headers = lines[headerIdx].split("|").filter(s => s.trim()).map(s => s.trim());
  const dataRows: any[] = [];
  for (let i = sepIdx + 1; i < lines.length; i++) {
    const trimmed = lines[i].trim();
    if (!trimmed.startsWith("|")) break;
    const cells = trimmed.split("|").filter(s => s.trim()).map(s => s.trim());
    if (cells.length === 0) continue;
    const row: any = { key: i - sepIdx - 1 };
    headers.forEach((h, idx) => { row[h] = cells[idx] || ""; });
    dataRows.push(row);
  }
  if (dataRows.length === 0) return null;

  return {
    columns: headers.map(h => ({ title: h, dataIndex: h, key: h, ellipsis: true })),
    data: dataRows,
  };
}

export default function QueryInput({
  selectedTable,
}: {
  selectedTable: TableInfo | null;
}) {
  const [input, setInput] = useState("");
  const [safeMode, setSafeMode] = useState(true);
  const [loading, setLoading] = useState(false);
  const [pendingPlan, setPendingPlan] = useState<any[] | null>(null);
  const [result, setResult] = useState<{
    answer: string;
    sql_queries: string[];
  } | null>(null);
  const [error, setError] = useState("");

  const handleQuery = async () => {
    const text = input.trim();
    if (!text) return;
    setError("");
    setResult(null);
    setPendingPlan(null);
    setLoading(true);

    try {
      const r = await queryData(text, safeMode);
      if (r.plan_steps && r.plan_steps.length > 0) {
        setPendingPlan(r.plan_steps);
      } else {
        setResult({ answer: r.answer, sql_queries: r.sql_queries });
      }
    } catch {
      setError("查询失败，请检查后端服务");
    } finally {
      setLoading(false);
    }
  };

  const handleConfirm = async () => {
    setLoading(true);
    setError("");
    try {
      const r = await confirmQuery(input.trim());
      setPendingPlan(null);
      setResult({ answer: r.answer, sql_queries: r.sql_queries });
    } catch {
      setError("执行失败");
    } finally {
      setLoading(false);
    }
  };

  const handleCancel = () => {
    setPendingPlan(null);
    setLoading(false);
  };

  // Split result into table parts and text parts
  let tableSection: any = null;
  let textBefore = "";
  let textAfter = "";
  if (result) {
    const tableData = parseMarkdownTable(result.answer);
    if (tableData) {
      const lines = result.answer.split("\n");
      const headerIdx = lines.findIndex(l => l.trim().startsWith("|") && l.trim().endsWith("|"));
      const sepIdx = headerIdx + 1;
      let endIdx = sepIdx + 1;
      while (endIdx < lines.length && lines[endIdx].trim().startsWith("|")) endIdx++;
      textBefore = lines.slice(0, headerIdx).join("\n");
      textAfter = lines.slice(endIdx).join("\n");
      tableSection = tableData;
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", padding: 24 }}>
      {selectedTable && (
        <div style={{ marginBottom: 16 }}>
          <Space>
            <DatabaseOutlined style={{ color: "#1677ff" }} />
            <Text strong>{selectedTable.name}</Text>
            <Text type="secondary" style={{ fontSize: 12 }}>
              {selectedTable.columns.length} 列
            </Text>
          </Space>
        </div>
      )}

      <div style={{ flex: 1, overflow: "auto" }}>
        {!result && !pendingPlan && !loading && (
          <div style={{ height: "60%", display: "flex", alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 16 }}>
            <DatabaseOutlined style={{ fontSize: 48, color: "#d9d9d9" }} />
            <Text type="secondary">输入自然语言问题，AI 将自动生成 SQL 并查询</Text>
            <Text type="secondary" style={{ fontSize: 12 }}>
              示例: "查询所有员工"、"各部门销售额汇总"、"各品类销售排名"
            </Text>
          </div>
        )}

        {loading && (
          <div style={{ textAlign: "center", padding: 60 }}>
            <Spin size="large" />
            <div style={{ marginTop: 12 }}><Text type="secondary">AI 正在分析您的问题...</Text></div>
          </div>
        )}

        {pendingPlan && (
          <div>
            <Alert message="安全模式 — 请确认以下执行计划" type="warning" showIcon icon={<SafetyOutlined />} style={{ marginBottom: 16 }} />
            <Card size="small" style={{ marginBottom: 16 }}>
              <Title level={5} style={{ marginBottom: 12 }}>执行计划</Title>
              <Steps direction="vertical" current={-1}
                items={pendingPlan.map((step) => ({
                  title: step.description,
                  description: (
                    <div>
                      <Tag>{step.tool_name}</Tag>
                      {step.sql && (
                        <pre style={{ fontSize: 12, background: "#f5f5f5", padding: 8, borderRadius: 4, marginTop: 4 }}>
                          <code>{step.sql}</code>
                        </pre>
                      )}
                    </div>
                  ),
                }))}
              />
            </Card>
            <Space>
              <Button type="primary" icon={<CheckOutlined />} onClick={handleConfirm} loading={loading}>确认执行</Button>
              <Button icon={<CloseOutlined />} onClick={handleCancel}>取消</Button>
            </Space>
          </div>
        )}

        {error && <Alert message={error} type="error" style={{ marginBottom: 16 }} closable onClose={() => setError("")} />}

        {result && (
          <div>
            {result.sql_queries && result.sql_queries.length > 0 && (
              <Card size="small" title={<Space><CodeOutlined /><Text>执行的 SQL ({result.sql_queries.length})</Text></Space>} style={{ marginBottom: 16 }}>
                {result.sql_queries.map((sql, i) => (
                  <pre key={i} style={{ fontSize: 12, background: "#f5f5f5", padding: 8, borderRadius: 4, marginBottom: 8 }}>
                    <code>{sql}</code>
                  </pre>
                ))}
              </Card>
            )}

            {/* Render table if detected */}
            {tableSection ? (
              <>
                {textBefore.trim() && (
                  <Card size="small" style={{ marginBottom: 16 }}>
                    <ReactMarkdown>{textBefore}</ReactMarkdown>
                  </Card>
                )}
                <Card size="small" title={<Space><TableOutlined /><Text>查询结果 ({tableSection.data.length} 行)</Text></Space>} style={{ marginBottom: 16 }}>
                  <Table
                    columns={tableSection.columns}
                    dataSource={tableSection.data}
                    size="small"
                    pagination={tableSection.data.length > 20 ? { pageSize: 20 } : false}
                    scroll={{ x: "max-content" }}
                    bordered
                  />
                </Card>
                {textAfter.trim() && (
                  <Card size="small">
                    <ReactMarkdown>{textAfter}</ReactMarkdown>
                  </Card>
                )}
              </>
            ) : (
              <Card size="small" title="分析结果">
                <ReactMarkdown>{result.answer}</ReactMarkdown>
              </Card>
            )}
          </div>
        )}
      </div>

      <div style={{ borderTop: "1px solid #f0f0f0", paddingTop: 16, marginTop: 16 }}>
        <div style={{ display: "flex", alignItems: "center", marginBottom: 8 }}>
          <Space size={8}>
            <SafetyOutlined style={{ color: safeMode ? "#52c41a" : "#999" }} />
            <Text style={{ fontSize: 13 }}>安全模式</Text>
            <Switch checked={safeMode} onChange={setSafeMode} size="small" />
            <Text type="secondary" style={{ fontSize: 11 }}>{safeMode ? "SQL 需人工确认后执行" : "自动执行"}</Text>
          </Space>
        </div>
        <div style={{ display: "flex", gap: 12 }}>
          <TextArea value={input} onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleQuery(); }}}
            placeholder="输入数据分析问题..." autoSize={{ minRows: 1, maxRows: 3 }} style={{ flex: 1 }} />
          <Button type="primary" icon={<SendOutlined />} onClick={handleQuery} loading={loading}>分析</Button>
        </div>
      </div>
    </div>
  );
}

import { DatabaseOutlined } from "@ant-design/icons";

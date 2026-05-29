import { useState, useEffect } from "react";
import {
  List,
  Typography,
  Button,
  Spin,
  Table,
  Tag,
  message,
  Space,
} from "antd";
import {
  ReloadOutlined,
  TableOutlined,
  DatabaseOutlined,
} from "@ant-design/icons";
import { listTables, describeTable } from "../../api/nl2sql";
import { TableInfo } from "./AnalyticsPage";

const { Text, Title } = Typography;

export default function TableExplorer({
  onSelectTable,
  selected,
}: {
  onSelectTable: (t: TableInfo | null) => void;
  selected: TableInfo | null;
}) {
  const [tables, setTables] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);

  const load = async () => {
    setLoading(true);
    try {
      const r = await listTables();
      setTables(r.result || []);
    } catch {
      message.error("加载表列表失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleSelect = async (name: string) => {
    setDetailLoading(true);
    try {
      const r = await describeTable(name);
      const cols = (r.result || []).map(
        ([cid, colName, colType, notnull, dflt, pk]) => ({
          cid,
          name: colName,
          type: colType,
          notnull,
          pk,
        })
      );
      onSelectTable({ name, columns: cols });
    } catch {
      message.error("获取表结构失败");
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <div style={{ padding: 12 }}>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 12,
        }}
      >
        <Space>
          <DatabaseOutlined style={{ color: "#1677ff" }} />
          <Title level={5} style={{ margin: 0 }}>
            数据表
          </Title>
        </Space>
        <Button
          size="small"
          icon={<ReloadOutlined />}
          onClick={load}
          loading={loading}
        />
      </div>

      {loading ? (
        <div style={{ textAlign: "center", padding: 40 }}>
          <Spin />
        </div>
      ) : (
        <List
          dataSource={tables}
          locale={{ emptyText: "暂无数据表" }}
          renderItem={(t) => (
            <List.Item
              style={{
                cursor: "pointer",
                padding: "8px 12px",
                borderRadius: 6,
                background:
                  selected?.name === t ? "#e6f4ff" : "transparent",
              }}
              onClick={() => handleSelect(t)}
            >
              <Space>
                <TableOutlined
                  style={{
                    color: selected?.name === t ? "#1677ff" : "#999",
                  }}
                />
                <Text
                  style={{
                    fontSize: 13,
                    color: selected?.name === t ? "#1677ff" : "#333",
                  }}
                >
                  {t}
                </Text>
              </Space>
            </List.Item>
          )}
        />
      )}

      {/* Table detail below list */}
      {selected && (
        <div style={{ marginTop: 16 }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 8,
              marginBottom: 8,
            }}
          >
            <Tag color="blue">{selected.name}</Tag>
            <Text type="secondary" style={{ fontSize: 12 }}>
              {selected.columns.length} 列
            </Text>
          </div>
          {detailLoading ? (
            <Spin size="small" />
          ) : (
            <Table
              dataSource={selected.columns}
              rowKey="cid"
              size="small"
              pagination={false}
              columns={[
                { title: "#", dataIndex: "cid", width: 40 },
                { title: "列名", dataIndex: "name", width: 100, ellipsis: true },
                { title: "类型", dataIndex: "type", width: 80, ellipsis: true },
                {
                  title: "PK",
                  dataIndex: "pk",
                  width: 40,
                  render: (v: number) =>
                    v ? <Tag color="green" style={{ margin: 0 }}>PK</Tag> : "",
                },
                {
                  title: "NN",
                  dataIndex: "notnull",
                  width: 40,
                  render: (v: number) =>
                    v ? <Tag style={{ margin: 0 }}>NOT NULL</Tag> : "",
                },
              ]}
              scroll={{ x: 300 }}
            />
          )}
        </div>
      )}
    </div>
  );
}

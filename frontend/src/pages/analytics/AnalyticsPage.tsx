import { useState, useEffect } from "react";
import { Row, Col } from "antd";
import TableExplorer from "./TableExplorer";
import QueryInput from "./QueryInput";

export interface TableInfo {
  name: string;
  columns: Array<{
    cid: number;
    name: string;
    type: string;
    notnull: number;
    pk: number;
  }>;
}

export default function AnalyticsPage() {
  const [selectedTable, setSelectedTable] = useState<TableInfo | null>(null);

  return (
    <Row gutter={0} style={{ height: "calc(100vh - 112px)" }}>
      {/* Left: Table browser */}
      <Col
        style={{
          width: 280,
          height: "100%",
          background: "#fff",
          borderRight: "1px solid #f0f0f0",
          overflow: "auto",
        }}
      >
        <TableExplorer
          onSelectTable={setSelectedTable}
          selected={selectedTable}
        />
      </Col>

      {/* Right: Query area */}
      <Col
        style={{
          flex: 1,
          height: "100%",
          background: "#fff",
          overflow: "auto",
        }}
      >
        <QueryInput selectedTable={selectedTable} />
      </Col>
    </Row>
  );
}

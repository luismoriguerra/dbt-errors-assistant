"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
} from "recharts";
import type { RunDetail } from "@/types/dbt";

interface BreakdownChartsProps {
  summary: RunDetail["summary"];
}

const COLORS = [
  "hsl(var(--primary))",
  "hsl(var(--destructive))",
  "hsl(210, 40%, 60%)",
  "hsl(150, 40%, 50%)",
  "hsl(45, 70%, 50%)",
  "hsl(280, 40%, 60%)",
  "hsl(0, 0%, 50%)",
];

export function BreakdownCharts({ summary }: BreakdownChartsProps) {
  const byTypeData = summary.by_type.map((item) => ({
    name: item.test_type || "unknown",
    count: item.count,
    rows: item.total_failing_rows,
  }));

  const byLayerData = summary.by_layer.map((item) => ({
    name: item.data_layer || "unknown",
    count: item.count,
    rows: item.total_failing_rows,
  }));

  const byDomainData = summary.by_domain
    .sort((a, b) => b.count - a.count)
    .slice(0, 10)
    .map((item) => ({
      name: item.domain || "unknown",
      count: item.count,
      rows: item.total_failing_rows,
    }));

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
      <div>
        <h3 className="text-sm font-medium mb-4 text-center">By Test Type</h3>
        <ResponsiveContainer width="100%" height={200}>
          <PieChart>
            <Pie
              data={byTypeData}
              dataKey="count"
              nameKey="name"
              cx="50%"
              cy="50%"
              outerRadius={60}
              label={({ name, count }) => `${name}: ${count}`}
              labelLine={false}
            >
              {byTypeData.map((_, index) => (
                <Cell
                  key={`cell-${index}`}
                  fill={COLORS[index % COLORS.length]}
                />
              ))}
            </Pie>
            <Tooltip
              formatter={(value, _, props) => [
                `${value} tests (${props.payload.rows} rows)`,
                props.payload.name,
              ]}
            />
          </PieChart>
        </ResponsiveContainer>
      </div>

      <div>
        <h3 className="text-sm font-medium mb-4 text-center">By Data Layer</h3>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={byLayerData} layout="vertical">
            <XAxis type="number" />
            <YAxis dataKey="name" type="category" width={80} tick={{ fontSize: 12 }} />
            <Tooltip
              formatter={(value, _, props) => [
                `${value} tests (${props.payload.rows} rows)`,
              ]}
            />
            <Bar dataKey="count" fill="hsl(var(--primary))" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div>
        <h3 className="text-sm font-medium mb-4 text-center">Top Domains</h3>
        <ResponsiveContainer width="100%" height={200}>
          <BarChart data={byDomainData} layout="vertical">
            <XAxis type="number" />
            <YAxis dataKey="name" type="category" width={100} tick={{ fontSize: 11 }} />
            <Tooltip
              formatter={(value, _, props) => [
                `${value} tests (${props.payload.rows} rows)`,
              ]}
            />
            <Bar dataKey="count" fill="hsl(var(--destructive))" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

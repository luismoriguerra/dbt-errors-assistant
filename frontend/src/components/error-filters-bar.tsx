"use client";

import { Filter } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { MAX_DOMAIN_OPTIONS } from "@/lib/constants";
import type { ErrorFilters, RunDetail } from "@/types/dbt";

interface ErrorFiltersBarProps {
  summary: RunDetail["summary"];
  filters: ErrorFilters;
  onFilterChange: (filters: ErrorFilters) => void;
  errorCount: number;
}

export function ErrorFiltersBar({
  summary,
  filters,
  onFilterChange,
  errorCount,
}: ErrorFiltersBarProps) {
  const testTypes = [...new Set(summary.by_type.map((t) => t.test_type))];
  const dataLayers = [...new Set(summary.by_layer.map((l) => l.data_layer))];
  const domains = [...new Set(summary.by_domain.map((d) => d.domain))];

  const handleFilterChange = (key: keyof ErrorFilters, value: string) => {
    onFilterChange({
      ...filters,
      [key]: value === "all" ? undefined : value,
    });
  };

  const hasActiveFilters = Object.values(filters).some(Boolean);

  return (
    <div className="space-y-4" role="search" aria-label="Error filters">
      <div className="flex flex-wrap gap-4 items-center">
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-muted-foreground" aria-hidden="true" />
          <span className="text-sm font-medium">Filters:</span>
        </div>

        <Select
          value={filters.status || "all"}
          onValueChange={(v) => handleFilterChange("status", v)}
        >
          <SelectTrigger className="w-[140px]" aria-label="Filter by status">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Status</SelectItem>
            <SelectItem value="FAIL">FAIL</SelectItem>
            <SelectItem value="ERROR">ERROR</SelectItem>
            <SelectItem value="WARN">WARN</SelectItem>
          </SelectContent>
        </Select>

        <Select
          value={filters.test_type || "all"}
          onValueChange={(v) => handleFilterChange("test_type", v)}
        >
          <SelectTrigger className="w-[180px]" aria-label="Filter by test type">
            <SelectValue placeholder="Test Type" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Types</SelectItem>
            {testTypes.map((type) => (
              <SelectItem key={type} value={type}>
                {type}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={filters.data_layer || "all"}
          onValueChange={(v) => handleFilterChange("data_layer", v)}
        >
          <SelectTrigger className="w-[140px]" aria-label="Filter by data layer">
            <SelectValue placeholder="Layer" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Layers</SelectItem>
            {dataLayers.map((layer) => (
              <SelectItem key={layer} value={layer}>
                {layer}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select
          value={filters.domain || "all"}
          onValueChange={(v) => handleFilterChange("domain", v)}
        >
          <SelectTrigger className="w-[180px]" aria-label="Filter by domain">
            <SelectValue placeholder="Domain" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="all">All Domains</SelectItem>
            {domains.slice(0, MAX_DOMAIN_OPTIONS).map((domain) => (
              <SelectItem key={domain} value={domain}>
                {domain}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        {hasActiveFilters && (
          <Button
            variant="ghost"
            size="sm"
            onClick={() => onFilterChange({})}
            className="text-muted-foreground"
          >
            Clear All
          </Button>
        )}
      </div>

      <div className="text-sm text-muted-foreground" aria-live="polite">
        Showing {errorCount} error{errorCount !== 1 ? "s" : ""}
      </div>
    </div>
  );
}

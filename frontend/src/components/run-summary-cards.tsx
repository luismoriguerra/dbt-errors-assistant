"use client";

import { CheckCircle2, XCircle, AlertTriangle, AlertCircle, SkipForward } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import type { RunSummary } from "@/types/dbt";

interface RunSummaryCardsProps {
  summary: RunSummary;
}

export function RunSummaryCards({ summary }: RunSummaryCardsProps) {
  const cards = [
    {
      label: "Total Tests",
      value: summary.total_tests,
      icon: null,
      color: "text-foreground",
      bgColor: "bg-muted",
    },
    {
      label: "Passed",
      value: summary.total_pass,
      icon: CheckCircle2,
      color: "text-green-600",
      bgColor: "bg-green-50 dark:bg-green-950",
    },
    {
      label: "Failed",
      value: summary.total_fail,
      icon: XCircle,
      color: "text-red-600",
      bgColor: "bg-red-50 dark:bg-red-950",
    },
    {
      label: "Warnings",
      value: summary.total_warn,
      icon: AlertTriangle,
      color: "text-yellow-600",
      bgColor: "bg-yellow-50 dark:bg-yellow-950",
    },
    {
      label: "Errors",
      value: summary.total_error,
      icon: AlertCircle,
      color: "text-red-600",
      bgColor: "bg-red-50 dark:bg-red-950",
    },
    {
      label: "Skipped",
      value: summary.total_skip,
      icon: SkipForward,
      color: "text-muted-foreground",
      bgColor: "bg-muted",
    },
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
      {cards.map((card) => (
        <Card key={card.label} className={card.bgColor}>
          <CardContent className="p-4">
            <div className="flex items-center gap-2">
              {card.icon && <card.icon className={`h-5 w-5 ${card.color}`} />}
              <span className="text-sm font-medium text-muted-foreground">
                {card.label}
              </span>
            </div>
            <p className={`text-2xl font-bold mt-1 ${card.color}`}>
              {card.value}
            </p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

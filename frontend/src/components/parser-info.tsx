"use client";

import { useState } from "react";
import { ChevronRight, Info, FileCode } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import {
  Collapsible,
  CollapsibleTrigger,
  CollapsibleContent,
} from "@/components/ui/collapsible";

function CollapsibleSection({
  title,
  icon: Icon,
  children,
}: {
  title: string;
  icon: React.ComponentType<{ className?: string }>;
  children: React.ReactNode;
}) {
  const [open, setOpen] = useState(false);

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger className="flex w-full items-center gap-2 py-2 text-sm font-medium text-muted-foreground hover:text-foreground transition-colors cursor-pointer">
        <ChevronRight
          className={`h-4 w-4 shrink-0 transition-transform duration-200 ${
            open ? "rotate-90" : ""
          }`}
        />
        <Icon className="h-4 w-4 shrink-0" />
        <span>{title}</span>
      </CollapsibleTrigger>
      <CollapsibleContent className="pl-10 pb-2">
        {children}
      </CollapsibleContent>
    </Collapsible>
  );
}

const EXAMPLE_LOG = `12:48:14  1 of 5522 PASS not_null_stg_members_member_id .......... [PASS in 0.82s]
12:48:15  2 of 5522 FAIL 164 accepted_values_fct_events_status__active__inactive [FAIL 164 in 1.23s]
12:48:16  3 of 5522 WARN 2 dbt_utils_unique_combination_of_columns_dim_users__id__email [WARN 2 in 0.45s]
...

Failure in test accepted_values_fct_events_status__active__inactive (models/gold/events/schema.yml)
  Got 164 results, configured to fail if != 0
  compiled code at target/compiled/project/models/gold/events/accepted_values_fct_events.sql

Done. PASS=5475 WARN=7 ERROR=44 SKIP=0 TOTAL=5526
Finished running 5522 data tests, 4 unit tests in 0 hours 33 minutes and 0.64 seconds (1980.64s).`;

export function ParserInfo() {
  return (
    <Card className="w-full max-w-2xl mx-auto mt-4">
      <CardContent className="px-6 py-4">
        <CollapsibleSection title="How the Parser Works" icon={Info}>
          <div className="space-y-3 text-sm text-muted-foreground">
            <p>
              The parser processes your dbt build log in three phases:
            </p>
            <ol className="list-decimal list-inside space-y-1.5 ml-1">
              <li>
                <span className="font-medium text-foreground">Clean</span> --
                Strips ANSI color codes and splits the file into individual
                lines.
              </li>
              <li>
                <span className="font-medium text-foreground">Extract</span> --
                Uses regex patterns to pull out test execution results (PASS /
                FAIL / WARN / ERROR), error detail blocks (failure counts,
                compiled SQL paths, error messages), and run-level metadata
                (totals, execution time, dbt target).
              </li>
              <li>
                <span className="font-medium text-foreground">Classify</span> --
                Enriches each test result with a test type (e.g.{" "}
                <code className="rounded bg-muted px-1 py-0.5">not_null</code>,{" "}
                <code className="rounded bg-muted px-1 py-0.5">unique</code>,{" "}
                <code className="rounded bg-muted px-1 py-0.5">
                  unit_test
                </code>
                ), data layer (bronze / silver / gold / platinum), domain, and
                model name.
              </li>
            </ol>
            <p>
              Accepted file formats:{" "}
              <code className="rounded bg-muted px-1 py-0.5">.log</code>,{" "}
              <code className="rounded bg-muted px-1 py-0.5">.txt</code>,{" "}
              <code className="rounded bg-muted px-1 py-0.5">.json</code>.
            </p>
          </div>
        </CollapsibleSection>

        <CollapsibleSection title="Example Log Data" icon={FileCode}>
          <pre className="mt-1 overflow-x-auto rounded-md bg-muted p-3 text-xs leading-relaxed">
            {EXAMPLE_LOG}
          </pre>
        </CollapsibleSection>
      </CardContent>
    </Card>
  );
}

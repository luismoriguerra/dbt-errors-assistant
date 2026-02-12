/**
 * TypeScript interfaces for DBT Debug Agent API
 */

export interface Run {
  run_id: number;
  log_file: string;
  run_timestamp: string | null;
  dbt_target: string | null;
  total_models: number | null;
  total_tests: number | null;
  total_pass: number | null;
  total_fail: number | null;
  total_warn: number | null;
  total_error: number | null;
  total_skip: number | null;
  execution_secs: number | null;
  imported_at: string | null;
}

export interface RunSummary {
  run_id: number;
  log_file: string;
  total_tests: number;
  total_pass: number;
  total_fail: number;
  total_warn: number;
  total_error: number;
  total_skip: number;
  execution_secs: number;
  test_results_count: number;
  error_details_count: number;
}

export interface BreakdownItem {
  count: number;
  total_failing_rows: number;
}

export interface TypeBreakdown extends BreakdownItem {
  test_type: string;
}

export interface LayerBreakdown extends BreakdownItem {
  data_layer: string;
}

export interface DomainBreakdown extends BreakdownItem {
  domain: string;
}

export interface RunDetail extends Run {
  summary: {
    by_type: TypeBreakdown[];
    by_layer: LayerBreakdown[];
    by_domain: DomainBreakdown[];
  };
}

export interface ErrorDetail {
  source_file: string | null;
  failure_config: string | null;
  compiled_sql: string | null;
  error_message: string | null;
}

export interface ErrorRow {
  result_id: number;
  test_name: string;
  status: string;
  failure_count: number | null;
  duration_secs: number | null;
  test_type: string | null;
  data_layer: string | null;
  domain: string | null;
  model_name: string | null;
  sequence_num: number | null;
  timestamp: string | null;
  error_detail: ErrorDetail | null;
}

export interface ErrorFilters {
  status?: string;
  test_type?: string;
  data_layer?: string;
  domain?: string;
}

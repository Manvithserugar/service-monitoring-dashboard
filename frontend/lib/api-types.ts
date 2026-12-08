export type ServiceStatus = "healthy" | "warning" | "critical";

export type InsightRule =
  | "sustained_latency_increase"
  | "rising_error_rate"
  | "request_volume_anomaly"
  | "missing_telemetry";

export type InsightSeverity = "warning" | "critical";

export type UsageFilters = {
  service: string | null;
  start_date: string | null;
  end_date: string | null;
};

export type UsageMetadata = {
  all_services: string[];
  data_start_date: string | null;
  data_end_date: string | null;
};

export type UsageKpis = {
  total_requests: number;
  error_rate_percent: number | null;
  total_cost_usd: number;
};

export type ServiceBreakdownRow = {
  service: string;
  total_requests: number;
  error_rate_percent: number | null;
  avg_daily_p95_ms: number | null;
  total_cost_usd: number;
  days_with_data: number;
  status: ServiceStatus;
};

export type TimeSeriesPoint = {
  date: string;
  requests: number;
  error_rate_percent: number | null;
  p95_ms: number | null;
};

export type OperationalInsight = {
  id: string;
  rule: InsightRule;
  service: string;
  metric: string;
  severity: InsightSeverity;
  observed_change: string;
  baseline_description: string;
  current_value: number | string | null;
  baseline_value: number | string | null;
  window_start: string;
  window_end: string;
  why_it_matters: string;
};

export type QualityIssue = {
  type: string;
  service: string | null;
  date: string | null;
  action_taken: "removed" | "flagged" | "excluded" | "corrected";
  reason: string;
  source_index: number | null;
};

export type QualityCorrection = {
  type: "correction";
  source_index: number;
  date: string;
  original_value: string;
  corrected_value: string;
  evidence: Record<string, unknown>;
  reason: string;
};

export type MissingCombination = {
  service: string;
  date: string;
};

export type DataQualitySummary = {
  raw_record_count: number;
  cleaned_record_count: number;
  issue_counts: Record<string, number>;
  corrections: QualityCorrection[];
  missing_combinations: MissingCombination[];
  issues: QualityIssue[];
};

export type UsageResponse = {
  filters: UsageFilters;
  meta: UsageMetadata;
  kpis: UsageKpis;
  service_breakdown: ServiceBreakdownRow[];
  time_series: TimeSeriesPoint[];
  insights: OperationalInsight[];
  data_quality: DataQualitySummary;
};

export type ApiErrorDetail = {
  parameter: string;
  message: string;
};

export type ApiErrorResponse = {
  error: {
    code: "invalid_request" | string;
    message: string;
    details: ApiErrorDetail[];
  };
};

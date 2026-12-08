import type { ApiErrorResponse, UsageResponse } from "@/lib/api-types";

export type UsageQuery = {
  service?: string | null;
  start_date?: string | null;
  end_date?: string | null;
};

export class ApiClientError extends Error {
  readonly status: number;
  readonly response: ApiErrorResponse | null;

  constructor(message: string, status: number, response: ApiErrorResponse | null) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.response = response;
  }
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isApiErrorResponse(value: unknown): value is ApiErrorResponse {
  if (!isObject(value) || !isObject(value.error)) return false;

  const error = value.error;
  return (
    typeof error.code === "string" &&
    typeof error.message === "string" &&
    Array.isArray(error.details) &&
    error.details.every(
      (detail: unknown) =>
        isObject(detail) &&
        typeof detail.parameter === "string" &&
        typeof detail.message === "string",
    )
  );
}

function apiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
  return configured.replace(/\/+$/, "");
}

export async function getUsage(
  query: UsageQuery,
  signal?: AbortSignal,
): Promise<UsageResponse> {
  const params = new URLSearchParams();
  if (query.service) params.set("service", query.service);
  if (query.start_date) params.set("start_date", query.start_date);
  if (query.end_date) params.set("end_date", query.end_date);

  const queryString = params.toString();
  const url = `${apiBaseUrl()}/api/usage${queryString ? `?${queryString}` : ""}`;
  const response = await fetch(url, { signal, cache: "no-store" });

  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }

    const apiError = isApiErrorResponse(body) ? body : null;
    const detailMessage = apiError?.error.details.map((detail) => detail.message).join(" ");
    const message = apiError
      ? [apiError.error.message, detailMessage].filter(Boolean).join(": ")
      : `Request failed (${response.status}).`;
    throw new ApiClientError(message, response.status, apiError);
  }

  return (await response.json()) as UsageResponse;
}

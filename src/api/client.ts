import { z } from "zod";
import { ENV } from "@/config/env";
import { ApiErrorBodySchema } from "./schemas";

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details?: unknown;
  public readonly idempotent: boolean;

  constructor(options: {
    status: number;
    code: string;
    message: string;
    details?: unknown;
    idempotent?: boolean;
  }) {
    super(options.message);
    this.name = "ApiClientError";
    this.status = options.status;
    this.code = options.code;
    this.details = options.details;
    this.idempotent = options.idempotent ?? false;
  }
}

export function normalizeApiError(
  err: unknown,
  idempotent = false
): ApiClientError {
  if (err instanceof ApiClientError) {
    return err;
  }
  if (err instanceof Error && err.name === "AbortError") {
    return new ApiClientError({
      status: 0,
      code: "REQUEST_ABORTED",
      message: "Request was cancelled.",
      idempotent,
    });
  }
  if (err instanceof z.ZodError) {
    return new ApiClientError({
      status: 500,
      code: "SCHEMA_VALIDATION_ERROR",
      message: "API response failed contract validation.",
      details: err.issues,
      idempotent,
    });
  }
  if (err instanceof Error) {
    return new ApiClientError({
      status: 0,
      code: "NETWORK_ERROR",
      message: err.message || "Network request failed.",
      idempotent,
    });
  }
  return new ApiClientError({
    status: 0,
    code: "UNKNOWN_ERROR",
    message: "An unexpected error occurred.",
    idempotent,
  });
}

function buildUrl(path: string, query?: Record<string, string | number | undefined>) {
  const base = ENV.API_BASE_URL.replace(/\/+$/, "");
  const cleanPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${base}${cleanPath}`);
  if (query) {
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }
  return url.toString();
}

export async function requestJson<T>(
  path: string,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  options?: {
    method?: "GET" | "POST" | "PUT" | "DELETE";
    query?: Record<string, string | number | undefined>;
    body?: unknown;
    signal?: AbortSignal;
  }
): Promise<T> {
  const method = options?.method ?? "GET";
  const idempotent = method === "GET" || method === "PUT";
  const url = buildUrl(path, options?.query);

  let response: Response;
  try {
    response = await fetch(url, {
      method,
      headers: options?.body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: options?.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options?.signal,
    });
  } catch (err) {
    throw normalizeApiError(err, idempotent);
  }

  let jsonBody: unknown = null;
  const contentType = response.headers.get("content-type") ?? "";
  if (contentType.includes("application/json")) {
    try {
      jsonBody = await response.json();
    } catch {
      jsonBody = null;
    }
  } else {
    const text = await response.text().catch(() => "");
    if (text) {
      try {
        jsonBody = JSON.parse(text);
      } catch {
        jsonBody = { raw: text };
      }
    }
  }

  if (!response.ok) {
    const parsedErr = ApiErrorBodySchema.safeParse(jsonBody);
    if (parsedErr.success) {
      throw new ApiClientError({
        status: response.status,
        code: parsedErr.data.error.code,
        message: parsedErr.data.error.message,
        details: parsedErr.data.error.details,
        idempotent,
      });
    }
    throw new ApiClientError({
      status: response.status,
      code: `HTTP_${response.status}`,
      message: `Request failed with status ${response.status}`,
      details: jsonBody,
      idempotent,
    });
  }

  try {
    return schema.parse(jsonBody);
  } catch (err) {
    throw normalizeApiError(err, idempotent);
  }
}

export function uploadMultipart<T>(
  path: string,
  formData: FormData,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  onProgress?: (percent: number) => void
): Promise<T> {
  return new Promise((resolve, reject) => {
    const url = buildUrl(path);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", url);

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      let jsonBody: unknown = null;
      try {
        jsonBody = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch {
        jsonBody = null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(schema.parse(jsonBody));
        } catch (err) {
          reject(normalizeApiError(err, false));
        }
        return;
      }

      const parsedErr = ApiErrorBodySchema.safeParse(jsonBody);
      if (parsedErr.success) {
        reject(
          new ApiClientError({
            status: xhr.status,
            code: parsedErr.data.error.code,
            message: parsedErr.data.error.message,
            details: parsedErr.data.error.details,
            idempotent: false,
          })
        );
        return;
      }

      reject(
        new ApiClientError({
          status: xhr.status,
          code: `HTTP_${xhr.status}`,
          message: `Upload failed with status ${xhr.status}`,
          details: jsonBody,
          idempotent: false,
        })
      );
    };

    xhr.onerror = () => {
      reject(
        new ApiClientError({
          status: 0,
          code: "NETWORK_ERROR",
          message: "Network error during dataset upload.",
          idempotent: false,
        })
      );
    };

    xhr.send(formData);
  });
}


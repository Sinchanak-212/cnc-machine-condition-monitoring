export const ENV = {
  USE_MOCK: import.meta.env.VITE_USE_MOCK !== "false",
  API_BASE_URL:
    (import.meta.env.VITE_API_BASE_URL as string | undefined) ||
    "http://localhost:8000/api/v1",
  APP_NAME:
    (import.meta.env.VITE_APP_NAME as string | undefined) ||
    "CNC Condition Monitor",
} as const;


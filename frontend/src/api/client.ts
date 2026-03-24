import axios, { AxiosError } from "axios";

export const api = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
  timeout: 30_000, // 30s — prevents Create/Save buttons from hanging indefinitely
});

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError<{ error?: string; detail?: string | Array<{ msg?: string; loc?: unknown[] }> }>) => {
    const data = error.response?.data;
    const detail = data?.detail;
    let msg: string;
    if (typeof detail === "string") {
      msg = detail;
    } else if (Array.isArray(detail) && detail.length > 0) {
      msg = detail.map((e) => (typeof e === "object" && e?.msg ? e.msg : String(e))).join("; ");
    } else {
      msg = data?.error || error.message || "Request failed";
    }
    return Promise.reject(new Error(msg));
  }
);

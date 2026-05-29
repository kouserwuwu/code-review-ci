import axios from "axios";

const api = axios.create({
  baseURL: "/api",
  timeout: 120000,
  headers: { "Content-Type": "application/json" },
});

// ── Auth interceptor: attach user ID ──
api.interceptors.request.use((config) => {
  let userId = localStorage.getItem("oa_user_id");
  if (!userId) {
    userId = crypto.randomUUID().slice(0, 8);
    localStorage.setItem("oa_user_id", userId);
  }
  if (config.url?.startsWith("/chatbot")) {
    config.headers["X-User-Id"] = userId;
  }
  return config;
});

// ── Response error handler ──
api.interceptors.response.use(
  (r) => r,
  (error) => {
    const msg =
      error.response?.data?.error?.message ||
      error.response?.data?.detail ||
      error.message;
    console.error("API Error:", msg);
    return Promise.reject(error);
  }
);

export default api;

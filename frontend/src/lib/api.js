import axios from "axios";

const BACKEND = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND}/api`;

export const api = axios.create({ baseURL: API });

api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem("ros_token");
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (e) => {
    if (e?.response?.status === 401) {
      localStorage.removeItem("ros_token");
      localStorage.removeItem("ros_user");
      if (!window.location.pathname.startsWith("/login")) {
        window.location.href = "/login";
      }
    }
    return Promise.reject(e);
  }
);

export const auth = {
  login: (email, password) => api.post("/auth/login", { email, password }).then((r) => r.data),
  me: () => api.get("/auth/me").then((r) => r.data),
  demoAccounts: () => api.get("/auth/demo-accounts").then((r) => r.data),
};

export const getUser = () => {
  try { return JSON.parse(localStorage.getItem("ros_user")); } catch { return null; }
};
export const setSession = (token, user) => {
  localStorage.setItem("ros_token", token);
  localStorage.setItem("ros_user", JSON.stringify(user));
};
export const clearSession = () => {
  localStorage.removeItem("ros_token");
  localStorage.removeItem("ros_user");
};

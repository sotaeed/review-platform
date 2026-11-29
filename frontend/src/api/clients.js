import axios from "axios";

export const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000/api";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem("accessToken");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const refreshToken = localStorage.getItem("refreshToken");

    if (
      error.response?.status === 401 &&
      refreshToken &&
      !originalRequest._retry &&
      !originalRequest.url?.includes("/accounts/login/") &&
      !originalRequest.url?.includes("/accounts/token/refresh/")
    ) {
      originalRequest._retry = true;
      try {
        const { data } = await axios.post(
          `${API_BASE_URL}/accounts/token/refresh/`,
          { refresh: refreshToken }
        );
        localStorage.setItem("accessToken", data.access);
        originalRequest.headers.Authorization = `Bearer ${data.access}`;
        return apiClient(originalRequest);
      } catch {
        localStorage.removeItem("accessToken");
        localStorage.removeItem("refreshToken");
      }
    }
    return Promise.reject(error);
  }
);

export const healthApi = {
  check: () => apiClient.get("/health").then((res) => res.data),
};

export const authApi = {
  register: (payload) =>
    apiClient.post("/accounts/register/", payload).then((res) => res.data),
  login: (payload) =>
    apiClient.post("/accounts/login/", payload).then((res) => res.data),
  me: () => apiClient.get("/accounts/me/").then((res) => res.data),
};

export const catalogApi = {
  getCategories: () =>
    apiClient.get("/catalog/categories/").then((res) => res.data),
  getObjects: (params = {}) =>
    apiClient.get("/catalog/objects/", { params }).then((res) => res.data),
  getObject: (id) =>
    apiClient.get(`/catalog/objects/${id}/`).then((res) => res.data),
  createObject: (payload) =>
    apiClient.post("/catalog/objects/", payload).then((res) => res.data),
};

export const reviewsApi = {
  listByObject: (objectId) =>
    apiClient.get(`/reviews/object/${objectId}/`).then((res) => res.data),
  create: (objectId, payload) =>
    apiClient
      .post(`/reviews/object/${objectId}/`, payload)
      .then((res) => res.data),
  update: (reviewId, payload) =>
    apiClient.patch(`/reviews/${reviewId}/`, payload).then((res) => res.data),
  remove: (reviewId) =>
    apiClient.delete(`/reviews/${reviewId}/`).then((res) => res.data),
};

export const moderationApi = {
  createComplaint: (payload) =>
    apiClient.post("/moderation/complaints/", payload).then((res) => res.data),
  listComplaints: (status) =>
    apiClient
      .get("/moderation/complaints/", { params: status ? { status } : {} })
      .then((res) => res.data),
  resolveComplaint: (complaintId, action) =>
    apiClient
      .post(`/moderation/complaints/${complaintId}/resolve/`, { action })
      .then((res) => res.data),
  setUserBlocked: (userId, is_blocked) =>
    apiClient
      .post(`/moderation/users/${userId}/block/`, { is_blocked })
      .then((res) => res.data),
};

export function extractErrorMessage(err, fallback = "Сталася помилка запиту.") {
  const data = err?.response?.data;
  if (!data) return fallback;
  if (typeof data.detail === "string") return data.detail;
  const firstKey = Object.keys(data)[0];
  if (firstKey && Array.isArray(data[firstKey])) {
    return `${firstKey}: ${data[firstKey][0]}`;
  }
  return fallback;
}

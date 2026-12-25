// api.js — Single clean helper to talk to Anvay's Python FastAPI backend.
// Change API_BASE to your laptop's LAN IP (e.g. http://192.168.1.10:8000)
// when testing on a real phone via Expo Go.
import { Platform } from "react-native";

export const DEFAULT_API_BASE =
  Platform.OS === "android" ? "http://10.0.2.2:8000" : "http://localhost:8000";

let apiBase = DEFAULT_API_BASE;
let authToken = null;

export function setApiBase(url) {
  apiBase = (url || DEFAULT_API_BASE).replace(/\/+$/, "");
}

export function getApiBase() {
  return apiBase;
}

export function setAuthToken(token) {
  authToken = token;
}

export async function apiRequest(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  // Do NOT set Content-Type for FormData (let fetch set the multipart boundary!)
  const isFormData = options.body && typeof FormData !== "undefined" && options.body instanceof FormData;
  if (!isFormData && options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(`${apiBase}${path}`, {
    ...options,
    headers,
  });

  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  if (!response.ok) {
    const msg = (data && data.detail) || `Request failed (${response.status})`;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data;
}

export function getProtectedFileUrl(documentId) {
  return `${apiBase}/documents/${documentId}/file`;
}

export async function openProtectedFile(documentId) {
  const headers = {};
  if (authToken) {
    headers.Authorization = `Bearer ${authToken}`;
  }
  const response = await fetch(`${apiBase}/documents/${documentId}/file`, { headers });
  if (!response.ok) {
    let detail = `Could not open file (${response.status})`;
    try {
      const err = await response.json();
      if (err && err.detail) detail = err.detail;
    } catch {}
    throw new Error(detail);
  }
  const blob = await response.blob();
  if (typeof window !== "undefined" && window.URL && window.URL.createObjectURL) {
    const objectUrl = window.URL.createObjectURL(blob);
    window.open(objectUrl, "_blank", "noopener,noreferrer");
    setTimeout(() => window.URL.revokeObjectURL(objectUrl), 60000);
    return objectUrl;
  }
  return null;
}

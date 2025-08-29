import axios from "axios";

const api = axios.create({
  baseURL: "/api", // Vite will proxy this to FastAPI
});

export async function health() {
  const { data } = await api.get("/health");
  return data; // { status: "ok" }
}

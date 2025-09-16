import { useState } from "react";
import { health } from "./api.js";
import './App.css'

export default function App() {
  const [status, setStatus] = useState("unknown");

  async function checkHealth() {
    try {
      const res = await health();
      setStatus(res.status);
    } catch (e) {
      setStatus("error");
    }
  }

  return (
    <div style={{ fontFamily: "sans-serif", padding: "2rem" }}>
      <h1>Digital Wallet Frontend</h1>
      <button onClick={checkHealth}>Ping API</button>
      <p>API status: {status}</p>
    </div>
  );
}

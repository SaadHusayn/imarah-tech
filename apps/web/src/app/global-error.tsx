"use client";

/** Last-resort boundary (root layout failed): plain HTML, no providers or theme. */
export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <html lang="en">
      <body style={{ fontFamily: "system-ui, sans-serif", display: "grid", placeItems: "center", minHeight: "100vh", margin: 0 }}>
        <div style={{ textAlign: "center", padding: 24 }}>
          <h1 style={{ fontSize: 20 }}>Imarah.Tech could not load</h1>
          <p style={{ color: "#64748b" }}>Please check your connection and try again.</p>
          <button onClick={reset} style={{ padding: "8px 16px", borderRadius: 8, border: "1px solid #cbd5e1", cursor: "pointer" }}>
            Try again
          </button>
        </div>
      </body>
    </html>
  );
}

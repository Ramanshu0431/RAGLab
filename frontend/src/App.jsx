import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import "./App.css";

const API = "http://127.0.0.1:8000";

function MathText({ children }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>
      {children}
    </ReactMarkdown>
  );
}

export default function App() {
  const [tab, setTab] = useState("chat");
  const [query, setQuery] = useState("");
  const [strategy, setStrategy] = useState("question");
  const [topK, setTopK] = useState(3);
  const [full, setFull] = useState(false);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [fallbackAnswer, setFallbackAnswer] = useState(null);
  const [fallbackLoading, setFallbackLoading] = useState(false);
  const [bench, setBench] = useState(null);
  const [benchLoading, setBenchLoading] = useState(false);

  // In-solution doubt explainer (Study Chat)
  const [doubt, setDoubt] = useState("");
  const [explanation, setExplanation] = useState(null);
  const [explainLoading, setExplainLoading] = useState(false);

  // Step-by-step Tutor tab
  const [topic, setTopic] = useState("");
  const [roadmap, setRoadmap] = useState([]);
  const [stepIdx, setStepIdx] = useState(0);
  const [roadmapLoading, setRoadmapLoading] = useState(false);

  async function handleAsk(e) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setResult(null);
    setFallbackAnswer(null);
    setExplanation(null);
    try {
      const res = await fetch(`${API}/api/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, strategy, top_k: Number(topK), full }),
      });
      setResult(await res.json());
    } catch (err) {
      setResult({
        answer: `Error connecting to API: ${err.message}`,
        sources: [],
        not_found: false,
      });
    } finally {
      setLoading(false);
    }
  }

  async function handleFallback() {
    setFallbackLoading(true);
    try {
      const res = await fetch(`${API}/api/fallback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, full }),
      });
      const data = await res.json();
      setFallbackAnswer(data.answer);
    } catch (err) {
      setFallbackAnswer(`Error: ${err.message}`);
    } finally {
      setFallbackLoading(false);
    }
  }

  async function runBench() {
    setBenchLoading(true);
    try {
      const res = await fetch(`${API}/api/bench?top_k=${topK}`);
      setBench(await res.json());
    } finally {
      setBenchLoading(false);
    }
  }

  async function handleExplain(solutionText, questionText, mode) {
    if (!questionText.trim()) return;
    setExplainLoading(true);
    setExplanation(null);
    try {
      const res = await fetch(`${API}/api/explain`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          solution: solutionText,
          question: questionText,
          mode,
          strategy,
          top_k: Number(topK),
        }),
      });
      setExplanation(await res.json());
    } finally {
      setExplainLoading(false);
    }
  }

  async function handleRoadmap(e) {
    e.preventDefault();
    if (!topic.trim()) return;
    setRoadmapLoading(true);
    setRoadmap([]);
    setStepIdx(0);
    setExplanation(null);
    setDoubt("");
    try {
      const res = await fetch(`${API}/api/roadmap`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic, strategy: "heading", top_k: 4 }),
      });
      const data = await res.json();
      setRoadmap(data.steps || []);
    } finally {
      setRoadmapLoading(false);
    }
  }

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>RAGLab</h1>
          <p className="subtitle">Grounded IITM BS Notes & Retrieval Evaluation Harness</p>
        </div>
        <div className="tabs">
          <button className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>
            Study Chat
          </button>
          <button className={tab === "tutor" ? "active" : ""} onClick={() => setTab("tutor")}>
            Learn Step-by-Step
          </button>
          <button className={tab === "bench" ? "active" : ""} onClick={() => setTab("bench")}>
            Benchmarks
          </button>
        </div>
      </header>

      {tab === "chat" ? (
        <main>
          <form className="controls" onSubmit={handleAsk}>
            <div className="options">
              <label>
                Strategy
                <select value={strategy} onChange={(e) => setStrategy(e.target.value)}>
                  <option value="question">question</option>
                  <option value="heading">heading</option>
                  <option value="fixed">fixed</option>
                  <option value="page">page</option>
                </select>
              </label>

              <label>
                Top-K
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={topK}
                  onChange={(e) => setTopK(e.target.value)}
                />
              </label>

              <label className="toggle">
                <input
                  type="checkbox"
                  checked={full}
                  onChange={(e) => setFull(e.target.checked)}
                />
                Full step-by-step
              </label>
            </div>

            <div className="query-row">
              <input
                className="query-input"
                type="text"
                placeholder="Ask a question from your notes (e.g. eigenvalues of 3A - 5I)..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button type="submit" className="btn-primary" disabled={loading}>
                {loading ? "Thinking..." : "Ask"}
              </button>
            </div>
          </form>

          {result && (
            <section className="card answer-card">
              <div className="card-label">
                Answer {full ? "(Full)" : "(Short)"}
              </div>
              <div className="markdown-body">
                <MathText>{result.answer}</MathText>
              </div>

              {result.not_found && !fallbackAnswer && (
                <div className="fallback-prompt">
                  <span>Not in your notes. Answer using general knowledge?</span>
                  <button
                    onClick={handleFallback}
                    className="btn-secondary"
                    disabled={fallbackLoading}
                  >
                    {fallbackLoading ? "Fetching..." : "Yes, search general knowledge"}
                  </button>
                </div>
              )}

              {fallbackAnswer && (
                <div className="fallback-box">
                  <div className="card-label">General Knowledge (not from your notes)</div>
                  <div className="markdown-body">
                    <MathText>{fallbackAnswer}</MathText>
                  </div>
                </div>
              )}

              <div className="fallback-box">
                <div className="card-label">Didn't understand a part?</div>
                <div className="query-row">
                  <input
                    className="query-input"
                    type="text"
                    placeholder="e.g. Why did we multiply by u in step 2?"
                    value={doubt}
                    onChange={(e) => setDoubt(e.target.value)}
                  />
                  <button
                    type="button"
                    className="btn-secondary"
                    disabled={explainLoading}
                    onClick={() => handleExplain(result.answer, doubt, "pdf")}
                  >
                    From PDFs
                  </button>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={explainLoading}
                    onClick={() => handleExplain(result.answer, doubt, "general")}
                  >
                    General AI
                  </button>
                </div>
                {explanation && (
                  <div className="markdown-body" style={{ marginTop: "0.75rem" }}>
                    <div className="card-label">
                      Explanation ({explanation.mode === "pdf" ? "From PDFs" : "General AI"})
                    </div>
                    <MathText>{explanation.explanation}</MathText>
                  </div>
                )}
              </div>
            </section>
          )}

          {result?.sources?.length > 0 && (
            <section className="sources">
              <h3>Retrieved Sources ({result.sources.length})</h3>
              <div className="source-grid">
                {result.sources.map((s) => (
                  <div key={s.rank} className="source-card">
                    <div className="source-meta">
                      <span className="badge">#{s.rank}</span>
                      <strong>{s.source_pdf}</strong>
                      <span>p.{s.page}</span>
                      <span className="score">score {s.score}</span>
                      <span className="ocr">{s.ocr_method}</span>
                    </div>
                    <p className="snippet">{s.snippet}...</p>
                  </div>
                ))}
              </div>
            </section>
          )}
        </main>
      ) : tab === "tutor" ? (
        <main>
          <form className="controls" onSubmit={handleRoadmap}>
            <div className="query-row">
              <input
                className="query-input"
                type="text"
                placeholder="Enter a topic to learn step-by-step (e.g. Machine Learning Foundations)..."
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
              />
              <button type="submit" className="btn-primary" disabled={roadmapLoading}>
                {roadmapLoading ? "Building..." : "Start Lesson"}
              </button>
            </div>
          </form>

          {roadmap.length > 0 && (
            <section className="card">
              <div className="card-label">
                Step {stepIdx + 1} of {roadmap.length}
              </div>
              <h2 style={{ marginTop: 0 }}>{roadmap[stepIdx].title}</h2>
              <div className="markdown-body">
                <MathText>{roadmap[stepIdx].summary}</MathText>
              </div>

              <div className="options" style={{ marginTop: "1rem", justifyContent: "space-between" }}>
                <button
                  className="btn-secondary"
                  disabled={stepIdx === 0}
                  onClick={() => {
                    setStepIdx((i) => i - 1);
                    setExplanation(null);
                  }}
                >
                  Previous Step
                </button>
                <button
                  className="btn-primary"
                  disabled={stepIdx === roadmap.length - 1}
                  onClick={() => {
                    setStepIdx((i) => i + 1);
                    setExplanation(null);
                  }}
                >
                  Next Step
                </button>
              </div>

              <div className="fallback-box">
                <div className="card-label">Ask about this step</div>
                <div className="query-row">
                  <input
                    className="query-input"
                    type="text"
                    placeholder="Ask a doubt about this step..."
                    value={doubt}
                    onChange={(e) => setDoubt(e.target.value)}
                  />
                  <button
                    type="button"
                    className="btn-secondary"
                    disabled={explainLoading}
                    onClick={() => handleExplain(roadmap[stepIdx].summary, doubt, "pdf")}
                  >
                    From PDFs
                  </button>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={explainLoading}
                    onClick={() => handleExplain(roadmap[stepIdx].summary, doubt, "general")}
                  >
                    General AI
                  </button>
                </div>
                {explanation && (
                  <div className="markdown-body" style={{ marginTop: "0.75rem" }}>
                    <div className="card-label">
                      Explanation ({explanation.mode === "pdf" ? "From PDFs" : "General AI"})
                    </div>
                    <MathText>{explanation.explanation}</MathText>
                  </div>
                )}
              </div>
            </section>
          )}
        </main>
      ) : (
        <main className="card">
          <div className="bench-header">
            <h2>Retrieval Benchmark (Hit@1, Hit@{topK}, MRR)</h2>
            <button onClick={runBench} className="btn-primary" disabled={benchLoading}>
              {benchLoading ? "Running..." : "Run Benchmark"}
            </button>
          </div>
          {bench && (
            <table>
              <thead>
                <tr>
                  <th>Strategy</th>
                  <th>Hit@1</th>
                  <th>Hit@{bench.top_k}</th>
                  <th>MRR</th>
                  <th>Queries</th>
                </tr>
              </thead>
              <tbody>
                {bench.results.map((r) => (
                  <tr key={r.strategy}>
                    <td>
                      <code>{r.strategy}</code>
                    </td>
                    <td>{(r.hit1 * 100).toFixed(1)}%</td>
                    <td>{(r.hitk * 100).toFixed(1)}%</td>
                    <td>{r.mrr.toFixed(3)}</td>
                    <td>{r.n}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </main>
      )}
    </div>
  );
}
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";
import "./App.css";

const API = "http://127.0.0.1:8000";

const STRATEGIES = [
  { value: "question", label: "question-based" },
  { value: "heading", label: "heading-based" },
  { value: "fixed", label: "fixed-size" },
  { value: "page", label: "page-level" },
];

const SAMPLE_QUERIES = [
  "Find the eigenvalues of 3A - 5I",
  "What is the condition for a convex function?",
  "Explain gradient descent update rule",
];

const SAMPLE_TOPICS = [
  "Eigenvalues and Eigenvectors",
  "Machine Learning Foundations",
  "Convex Optimization",
];

function MathText({ children }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkMath]} rehypePlugins={[rehypeKatex]}>
      {children}
    </ReactMarkdown>
  );
}

function BenchBarGroup({ title, rows, getValue, formatValue }) {
  return (
    <div className="bench-bars">
      <div className="sub-box-title">{title}</div>
      {rows.map((r) => {
        const val = getValue(r);
        const pct = Math.max(0, Math.min(100, val * 100));
        return (
          <div key={r.strategy} className="bar-row">
            <span className="bar-label">{r.strategy}</span>
            <div className="bar-track" aria-hidden="true">
              <div className="bar-fill" style={{ width: `${pct.toFixed(1)}%` }} />
            </div>
            <span className="bar-value">{formatValue(val)}</span>
          </div>
        );
      })}
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState("chat");
  const [apiHealth, setApiHealth] = useState({ status: "checking", model: "" });

  const [query, setQuery] = useState("");
  const [strategy, setStrategy] = useState("question");
  const [topK, setTopK] = useState(3);
  const [full, setFull] = useState(false);

  const [loading, setLoading] = useState(false);
  const [askError, setAskError] = useState(null);
  const [result, setResult] = useState(null);

  const [fallbackAnswer, setFallbackAnswer] = useState(null);
  const [fallbackLoading, setFallbackLoading] = useState(false);

  const [bench, setBench] = useState(null);
  const [benchLoading, setBenchLoading] = useState(false);
  const [benchError, setBenchError] = useState(null);

  const [doubt, setDoubt] = useState("");
  const [explanation, setExplanation] = useState(null);
  const [explainLoading, setExplainLoading] = useState(false);
  const [explainError, setExplainError] = useState(null);

  const [topic, setTopic] = useState("");
  const [roadmap, setRoadmap] = useState([]);
  const [stepIdx, setStepIdx] = useState(0);
  const [roadmapLoading, setRoadmapLoading] = useState(false);
  const [roadmapError, setRoadmapError] = useState(null);

  useEffect(() => {
    let active = true;
    fetch(`${API}/health`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data) => {
        if (active) {
          setApiHealth({ status: data.status === "ok" ? "ok" : "err", model: data.model || "" });
        }
      })
      .catch(() => {
        if (active) setApiHealth({ status: "err", model: "" });
      });
    return () => {
      active = false;
    };
  }, []);

  async function postJson(path, payload) {
    const res = await fetch(`${API}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      throw new Error(`API returned HTTP ${res.status}`);
    }
    return res.json();
  }

  async function handleAsk(e) {
    e.preventDefault();
    if (!query.trim()) return;
    setLoading(true);
    setAskError(null);
    setResult(null);
    setFallbackAnswer(null);
    setExplanation(null);
    setExplainError(null);
    try {
      const data = await postJson("/api/ask", {
        query,
        strategy,
        top_k: Number(topK),
        full,
      });
      setResult(data);
    } catch (err) {
      setAskError(`Request failed: ${err.message}. Check that the FastAPI server is running on ${API}.`);
    } finally {
      setLoading(false);
    }
  }

  async function handleFallback() {
    setFallbackLoading(true);
    setAskError(null);
    try {
      const data = await postJson("/api/fallback", {
        query,
        full,
        pdf_context: result?.sources?.[0]?.snippet || "",
      });
      setFallbackAnswer(data.answer);
    } catch (err) {
      setAskError(`General knowledge lookup failed: ${err.message}`);
    } finally {
      setFallbackLoading(false);
    }
  }

  async function runBench() {
    setBenchLoading(true);
    setBenchError(null);
    try {
      const res = await fetch(`${API}/api/bench?top_k=${Number(topK)}`);
      if (!res.ok) throw new Error(`API returned HTTP ${res.status}`);
      setBench(await res.json());
    } catch (err) {
      setBenchError(`Benchmark failed: ${err.message}`);
    } finally {
      setBenchLoading(false);
    }
  }

  async function handleExplain(solutionText, questionText, mode) {
    if (!questionText.trim()) return;
    setExplainLoading(true);
    setExplainError(null);
    setExplanation(null);
    try {
      const data = await postJson("/api/explain", {
        solution: solutionText,
        question: questionText,
        mode,
        strategy,
        top_k: Number(topK),
      });
      setExplanation(data);
    } catch (err) {
      setExplainError(`Explanation failed: ${err.message}`);
    } finally {
      setExplainLoading(false);
    }
  }

  async function handleRoadmap(e) {
    e.preventDefault();
    if (!topic.trim()) return;
    setRoadmapLoading(true);
    setRoadmapError(null);
    setRoadmap([]);
    setStepIdx(0);
    setExplanation(null);
    setExplainError(null);
    setDoubt("");
    try {
      const data = await postJson("/api/roadmap", {
        topic,
        strategy: "heading",
        top_k: 4,
      });
      setRoadmap(data.steps || []);
    } catch (err) {
      setRoadmapError(`Could not build study plan: ${err.message}`);
    } finally {
      setRoadmapLoading(false);
    }
  }

  return (
    <div className="shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand-block">
            <div className="brand-row">
              <h1 className="brand-title">RAGLab</h1>
              <div className="status-pills">
                <span className="status-pill">embed: bge-small-en-v1.5</span>
                <span className="status-pill">store: ChromaDB</span>
                <span className="status-pill">
                  <span
                    className={`status-dot ${
                      apiHealth.status === "ok"
                        ? "ok"
                        : apiHealth.status === "err"
                        ? "err"
                        : ""
                    }`}
                  />
                  {apiHealth.status === "ok"
                    ? `api: ${apiHealth.model || "connected"}`
                    : apiHealth.status === "err"
                    ? "api: offline"
                    : "api: checking"}
                </span>
              </div>
            </div>
            <p className="subtitle">Compare OCR &amp; PDF chunking strategies on academic notes</p>
          </div>

          <nav className="tabs" aria-label="Workspace views">
            <button
              type="button"
              className={tab === "chat" ? "active" : ""}
              onClick={() => setTab("chat")}
            >
              Study Chat
            </button>
            <button
              type="button"
              className={tab === "tutor" ? "active" : ""}
              onClick={() => setTab("tutor")}
            >
              Learn Step-by-Step
            </button>
            <button
              type="button"
              className={tab === "bench" ? "active" : ""}
              onClick={() => setTab("bench")}
            >
              Benchmarks
            </button>
          </nav>
        </div>
      </header>

      <div className="workbench">
        <aside className="sidebar" aria-label="Retrieval configuration">
          <div className="sidebar-section">
            <span className="section-label">Ingestion Source</span>
            <div className="ocr-tags">
              <span className="mono-tag">PyMuPDF</span>
              <span className="mono-tag">Chandra OCR</span>
            </div>
            <p className="sidebar-note">
              Each retrieved chunk reports the OCR extractor stored in its ChromaDB metadata.
            </p>
          </div>

          <div className="sidebar-section">
            <span className="section-label">Chunking Strategy</span>
            <div className="strategy-list" role="radiogroup" aria-label="Chunking strategy">
              {STRATEGIES.map((item) => (
                <button
                  key={item.value}
                  type="button"
                  role="radio"
                  aria-checked={strategy === item.value}
                  className={`strategy-btn ${strategy === item.value ? "selected" : ""}`}
                  onClick={() => setStrategy(item.value)}
                >
                  <span>{item.label}</span>
                  <span className="strategy-key">{item.value}</span>
                </button>
              ))}
            </div>
            <div className="collection-line">collection: raglab__{strategy}</div>
          </div>

          <div className="sidebar-section">
            <span className="section-label">Query Settings</span>
            <label className="field-row">
              <span>Top-K chunks</span>
              <input
                className="number-input"
                type="number"
                min={1}
                max={10}
                value={topK}
                onChange={(e) => setTopK(e.target.value)}
              />
            </label>

            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={full}
                onChange={(e) => setFull(e.target.checked)}
              />
              <span>Full step-by-step derivations</span>
            </label>
          </div>
        </aside>

        {tab === "chat" ? (
          <main className="workspace">
            <section className="panel">
              <form className="query-form" onSubmit={handleAsk}>
                <div className="query-row">
                  <input
                    className="query-input"
                    type="text"
                    placeholder="Ask a question from your indexed PDFs..."
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                  <button
                    type="submit"
                    className="btn-primary"
                    disabled={loading || !query.trim()}
                  >
                    {loading ? "Retrieving..." : "Ask"}
                  </button>
                </div>
                <div className="sample-row">
                  <span className="sample-label">Examples:</span>
                  {SAMPLE_QUERIES.map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      className="chip-btn"
                      onClick={() => setQuery(sample)}
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </form>
            </section>

            {loading && (
              <div className="loading-banner" role="status">
                <span className="spinner" aria-hidden="true" />
                <span>
                  Querying <code>raglab__{strategy}</code> (top {topK}) and generating grounded response...
                </span>
              </div>
            )}

            {askError && (
              <div className="error-banner" role="alert">
                <span>{askError}</span>
              </div>
            )}

            {!loading && !askError && !result && (
              <div className="empty-state">
                <p className="empty-title">No retrieval run yet</p>
                <p className="empty-desc">
                  Choose a chunking strategy on the left and enter a question above to inspect retrieved excerpts and grounded answers.
                </p>
              </div>
            )}

            {result && (
              <section className="panel">
                <div className="panel-header">
                  <h2 className="panel-title">Answer · {full ? "Full" : "Short"}</h2>
                  <span className="mono-tag">strategy: {strategy}</span>
                </div>

                <div className="markdown-body">
                  <MathText>{result.answer}</MathText>
                </div>

                {result.not_found && !fallbackAnswer && (
                  <div className="notice-warn">
                    <span>Not found in your indexed notes. Answer using general knowledge?</span>
                    <button
                      type="button"
                      onClick={handleFallback}
                      className="btn-secondary"
                      disabled={fallbackLoading}
                    >
                      {fallbackLoading ? "Fetching..." : "Search general knowledge"}
                    </button>
                  </div>
                )}

                {fallbackAnswer && (
                  <div className="sub-box">
                    <div className="sub-box-title">General Knowledge (ungrounded fallback)</div>
                    <div className="markdown-body">
                      <MathText>{fallbackAnswer}</MathText>
                    </div>
                  </div>
                )}

                <div className="sub-box">
                  <div className="sub-box-title">Clarify a step or formula</div>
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
                      disabled={explainLoading || !doubt.trim()}
                      onClick={() => handleExplain(result.answer, doubt, "pdf")}
                    >
                      From PDFs
                    </button>
                    <button
                      type="button"
                      className="btn-primary"
                      disabled={explainLoading || !doubt.trim()}
                      onClick={() => handleExplain(result.answer, doubt, "general")}
                    >
                      General AI
                    </button>
                  </div>
                  {explainLoading && (
                    <div className="loading-banner" style={{ marginTop: "0.75rem" }}>
                      <span className="spinner" aria-hidden="true" />
                      <span>Generating explanation...</span>
                    </div>
                  )}
                  {explainError && (
                    <div className="error-banner" style={{ marginTop: "0.75rem" }}>
                      <span>{explainError}</span>
                    </div>
                  )}
                  {explanation && (
                    <div style={{ marginTop: "0.85rem" }}>
                      <div className="sub-box-title">
                        Explanation · {explanation.mode === "pdf" ? "From PDFs" : "General AI"}
                      </div>
                      <div className="markdown-body">
                        <MathText>{explanation.explanation}</MathText>
                      </div>
                    </div>
                  )}
                </div>
              </section>
            )}

            {result?.sources?.length > 0 && (
              <section aria-label="Retrieved chunks">
                <div className="sources-header">
                  <h3 className="sources-title">
                    Retrieved Chunks ({result.sources.length})
                  </h3>
                </div>
                <div className="source-list">
                  {result.sources.map((s) => (
                    <article key={s.rank} className="source-card">
                      <div className="source-meta">
                        <span className="pill pill-rank">#{s.rank}</span>
                        <span className="pill">{s.source_pdf}</span>
                        <span className="pill">p.{s.page}</span>
                        <span className="pill">strategy: {strategy}</span>
                        <span className="pill">ocr: {s.ocr_method}</span>
                        <span className="pill pill-score">score {s.score}</span>
                      </div>
                      <pre className="snippet-pre">{s.snippet}...</pre>
                    </article>
                  ))}
                </div>
              </section>
            )}
          </main>
        ) : tab === "tutor" ? (
          <main className="workspace">
            <section className="panel">
              <form className="query-form" onSubmit={handleRoadmap}>
                <div className="query-row">
                  <input
                    className="query-input"
                    type="text"
                    placeholder="Enter a topic to generate a 4-step study plan..."
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                  />
                  <button
                    type="submit"
                    className="btn-primary"
                    disabled={roadmapLoading || !topic.trim()}
                  >
                    {roadmapLoading ? "Building..." : "Start Lesson"}
                  </button>
                </div>
                <div className="sample-row">
                  <span className="sample-label">Topics:</span>
                  {SAMPLE_TOPICS.map((sample) => (
                    <button
                      key={sample}
                      type="button"
                      className="chip-btn"
                      onClick={() => setTopic(sample)}
                    >
                      {sample}
                    </button>
                  ))}
                </div>
              </form>
            </section>

            {roadmapLoading && (
              <div className="loading-banner" role="status">
                <span className="spinner" aria-hidden="true" />
                <span>Building 4-step study plan from heading chunks...</span>
              </div>
            )}

            {roadmapError && (
              <div className="error-banner" role="alert">
                <span>{roadmapError}</span>
              </div>
            )}

            {!roadmapLoading && !roadmapError && roadmap.length === 0 && (
              <div className="empty-state">
                <p className="empty-title">No study plan generated</p>
                <p className="empty-desc">
                  Enter a topic from your notes above to build a structured 4-step lesson with inline Q&amp;A.
                </p>
              </div>
            )}

            {roadmap.length > 0 && (
              <section className="panel">
                <div className="panel-header">
                  <h2 className="panel-title">
                    Step {stepIdx + 1} of {roadmap.length}
                  </h2>
                  <span className="mono-tag">collection: raglab__heading</span>
                </div>

                <div className="step-nav">
                  {roadmap.map((item, idx) => (
                    <button
                      key={item.step ?? idx}
                      type="button"
                      className={`step-pill ${idx === stepIdx ? "active" : ""}`}
                      onClick={() => {
                        setStepIdx(idx);
                        setExplanation(null);
                        setExplainError(null);
                      }}
                    >
                      {idx + 1}. {item.title}
                    </button>
                  ))}
                </div>

                <h3 className="lesson-title">{roadmap[stepIdx].title}</h3>
                <div className="markdown-body">
                  <MathText>{roadmap[stepIdx].summary}</MathText>
                </div>

                <div className="step-actions">
                  <button
                    type="button"
                    className="btn-secondary"
                    disabled={stepIdx === 0}
                    onClick={() => {
                      setStepIdx((i) => i - 1);
                      setExplanation(null);
                      setExplainError(null);
                    }}
                  >
                    Previous Step
                  </button>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={stepIdx === roadmap.length - 1}
                    onClick={() => {
                      setStepIdx((i) => i + 1);
                      setExplanation(null);
                      setExplainError(null);
                    }}
                  >
                    Next Step
                  </button>
                </div>

                <div className="sub-box">
                  <div className="sub-box-title">Ask about this step</div>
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
                      disabled={explainLoading || !doubt.trim()}
                      onClick={() => handleExplain(roadmap[stepIdx].summary, doubt, "pdf")}
                    >
                      From PDFs
                    </button>
                    <button
                      type="button"
                      className="btn-primary"
                      disabled={explainLoading || !doubt.trim()}
                      onClick={() => handleExplain(roadmap[stepIdx].summary, doubt, "general")}
                    >
                      General AI
                    </button>
                  </div>
                  {explainLoading && (
                    <div className="loading-banner" style={{ marginTop: "0.75rem" }}>
                      <span className="spinner" aria-hidden="true" />
                      <span>Generating explanation...</span>
                    </div>
                  )}
                  {explainError && (
                    <div className="error-banner" style={{ marginTop: "0.75rem" }}>
                      <span>{explainError}</span>
                    </div>
                  )}
                  {explanation && (
                    <div style={{ marginTop: "0.85rem" }}>
                      <div className="sub-box-title">
                        Explanation · {explanation.mode === "pdf" ? "From PDFs" : "General AI"}
                      </div>
                      <div className="markdown-body">
                        <MathText>{explanation.explanation}</MathText>
                      </div>
                    </div>
                  )}
                </div>
              </section>
            )}
          </main>
        ) : (
          <main className="workspace">
            <section className="panel">
              <div className="panel-header" style={{ marginBottom: 0 }}>
                <div>
                  <h2 className="panel-title">Retrieval Evaluation</h2>
                  <p className="subtitle" style={{ marginTop: "0.2rem" }}>
                    Compare Hit@1, Hit@{topK}, and MRR across all four chunking strategies.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={runBench}
                  className="btn-primary"
                  disabled={benchLoading}
                >
                  {benchLoading ? "Running..." : "Run Benchmark"}
                </button>
              </div>
            </section>

            {benchLoading && (
              <div className="loading-banner" role="status">
                <span className="spinner" aria-hidden="true" />
                <span>Evaluating page, fixed, heading, and question collections at top_k={topK}...</span>
              </div>
            )}

            {benchError && (
              <div className="error-banner" role="alert">
                <span>{benchError}</span>
              </div>
            )}

            {!benchLoading && !benchError && !bench && (
              <div className="empty-state">
                <p className="empty-title">No benchmark results yet</p>
                <p className="empty-desc">
                  Click Run Benchmark to evaluate retrieval accuracy across all four ChromaDB collections on the test query set.
                </p>
              </div>
            )}

            {bench && (
              <section className="panel">
                <div className="panel-header">
                  <h3 className="panel-title">Metrics Summary</h3>
                  <span className="mono-tag">top_k: {bench.top_k}</span>
                </div>

                <table className="bench-table">
                  <thead>
                    <tr>
                      <th>Strategy</th>
                      <th className="num">Hit@1</th>
                      <th className="num">Hit@{bench.top_k}</th>
                      <th className="num">MRR</th>
                      <th className="num">Queries</th>
                    </tr>
                  </thead>
                  <tbody>
                    {bench.results.map((r) => (
                      <tr key={r.strategy}>
                        <td>
                          <code>{r.strategy}</code>
                        </td>
                        <td className="num">{(r.hit1 * 100).toFixed(1)}%</td>
                        <td className="num">{(r.hitk * 100).toFixed(1)}%</td>
                        <td className="num">{r.mrr.toFixed(3)}</td>
                        <td className="num">{r.n}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                <BenchBarGroup
                  title={`Hit@${bench.top_k} Comparison`}
                  rows={bench.results}
                  getValue={(r) => r.hitk}
                  formatValue={(v) => `${(v * 100).toFixed(1)}%`}
                />

                <BenchBarGroup
                  title="MRR Comparison"
                  rows={bench.results}
                  getValue={(r) => r.mrr}
                  formatValue={(v) => v.toFixed(3)}
                />
              </section>
            )}
          </main>
        )}
      </div>
    </div>
  );
}

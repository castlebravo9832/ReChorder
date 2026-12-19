import React, { useState } from "react";
import ReactDOM from "react-dom/client";
import { api } from "./api";
import Generator from "./components/Generator";
import SongEditor from "./components/SongEditor";
import { FileIcon } from "./components/Icons";
import { defaultConfig, type Song } from "./types";
import "./style.css";
import "./web.css";

function Converter() {
  const [song, setSong] = useState<Song | null>(null);
  const [text, setText] = useState("");
  const [present, setPresent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(work: () => Promise<void>) {
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      await work();
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Conversion failed. Please try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  function upload(file: File) {
    if (file.size > 20 * 1024 * 1024) {
      setError("Choose a file up to 20 MiB.");
      return;
    }
    void run(async () => {
      const draft = await api<Song>("/extract", {
        method: "POST",
        body: file,
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Filename": encodeURIComponent(file.name),
        },
      });
      setText("");
      setSong(draft);
    });
  }

  function startOver() {
    if (
      !window.confirm(
        "Clear this draft and its slides? Downloaded files will stay on your device.",
      )
    )
      return;
    setSong(null);
    setText("");
    setPresent(false);
    setError("");
  }

  return (
    <div className="converter">
      <header className="converter-bar">
        <strong>ReChorder</strong>
        <span>Web converter</span>
        {song && (
          <button disabled={busy} className="danger" onClick={startOver}>
            Start over
          </button>
        )}
      </header>
      <main className="content">
        <div className="converter-steps">
          <span aria-current={!song ? "step" : undefined}>1 · Import</span>
          <button
            disabled={!song || busy}
            aria-current={song && !present ? "step" : undefined}
            onClick={() => {
              setPresent(false);
              setError("");
            }}
          >
            2 · Edit
          </button>
          <button
            disabled={!song || busy}
            aria-current={present ? "step" : undefined}
            onClick={() => {
              setPresent(true);
              setError("");
            }}
          >
            3 · Present
          </button>
        </div>
        <p className="converter-info">
          The server processes your input for each conversion. Your draft lives
          in this tab. Refreshing or closing it clears your work. Download your
          slides before leaving.{" "}
          <a href="/privacy/web/" target="_blank" rel="noopener noreferrer">
            Web privacy policy ↗
          </a>
        </p>
        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}
        {busy && (
          <p className="working" role="status">
            Converting…
          </p>
        )}
        <fieldset className="workspace-content" disabled={busy}>
          {!song ? (
            <section className="panel import-source">
              <header className="panel-head">
                <h1>Bring your lyrics</h1>
                <span>One file · 20 MiB max</span>
              </header>
              <div className="import-grid">
                <label
                  className="drop-zone"
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault();
                    if (e.dataTransfer.files.length === 1)
                      upload(e.dataTransfer.files[0]);
                    else setError("Drop one document at a time.");
                  }}
                >
                  <div className="file-set">
                    {["pdf", "docx", "cho", "txt"].map((f) => (
                      <FileIcon key={f} file={f} size={29} />
                    ))}
                  </div>
                  <strong>Choose a lyric file</strong>
                  <span>Click to browse or drop a document here.</span>
                  <small>Chord charts, lyric sheets and ChordPro</small>
                  <input
                    type="file"
                    aria-label="Choose a lyric file"
                    accept=".pdf,.docx,.rtf,.txt,.chordpro,.cho,.chopro,.crd,.pro"
                    onChange={(e) => {
                      const file = e.currentTarget.files?.[0];
                      if (file) upload(file);
                      e.currentTarget.value = "";
                    }}
                  />
                </label>
                <div className="paste">
                  <textarea
                    autoComplete="off"
                    spellCheck={false}
                    aria-label="Paste lyrics"
                    placeholder={"Song title\n\nVerse 1\nPaste lyrics here…"}
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                  />
                  <button
                    className="primary"
                    disabled={!text.trim()}
                    onClick={() => upload(new File([text], "lyrics.txt"))}
                  >
                    Transcribe →
                  </button>
                </div>
              </div>
            </section>
          ) : (
            <>
              <div className="panel review" hidden={present}>
                <header className="panel-head">
                  <h1>Review and edit</h1>
                  <button className="primary" onClick={() => setPresent(true)}>
                    Arrange slides →
                  </button>
                </header>
                <div className="review-body">
                  <SongEditor song={song} setSong={setSong} reviewing />
                  <div className="actions">
                    <button
                      className="primary"
                      onClick={() => setPresent(true)}
                    >
                      Arrange slides →
                    </button>
                  </div>
                </div>
              </div>
              <div hidden={!present}>
                <Generator
                  web
                  key={JSON.stringify([song.id, song.arrangement])}
                  dirty={!present}
                  song={song}
                  settings={{
                    default_format: "txt",
                    generation: defaultConfig,
                  }}
                  run={run}
                  presentation={null}
                />
              </div>
            </>
          )}
        </fieldset>
      </main>
    </div>
  );
}
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <Converter />
  </React.StrictMode>,
);

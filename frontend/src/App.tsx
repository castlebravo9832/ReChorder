import { useEffect, useState } from "react";
import { api } from "./api";
import {
  defaultConfig,
  type History,
  type Presentation,
  type Settings,
  type Song,
  type SongSummary,
} from "./types";
import { Empty, type Run } from "./components/shared";
import SongEditor from "./components/SongEditor";
import ImportView from "./components/ImportView";
import Generator from "./components/Generator";
import SettingsView from "./components/SettingsView";
type View =
  "Dashboard" | "Import" | "Song editor" | "Presentation" | "Settings";
const date = (value: string) =>
  new Date(value.endsWith("Z") ? value : value + "Z").toLocaleString();
export default function App() {
  const [view, setView] = useState<View>("Dashboard");
  const [songs, setSongs] = useState<SongSummary[]>([]);
  const [song, setSong] = useState<Song | null>(null);
  const [dirty, setDirty] = useState(false);
  const [presentation, setPresentation] = useState<Presentation | null>(null);
  const [settings, setSettings] = useState<Settings>({
    default_format: "txt",
    generation: defaultConfig,
  });
  const [history, setHistory] = useState<History>({ imports: [], exports: [] });
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [search, setSearch] = useState("");
  const [savedPresentations, setSavedPresentations] = useState<
    { id: string; title: string; slides: number; created_at: string }[]
  >([]);
  const [revisions, setRevisions] = useState<
    { id: string; number: number; created_at: string }[]
  >([]);
  const [draftOrder, setDraftOrder] = useState<string[]>();
  const run: Run = async (work) => {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      await work();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };
  async function refresh() {
    const [s, h] = await Promise.all([
      api<SongSummary[]>("/songs"),
      api<History>("/history"),
    ]);
    setSongs(s);
    setHistory(h);
  }
  useEffect(() => {
    void run(async () => {
      await refresh();
      setSettings(await api<Settings>("/settings"));
    });
  }, []);
  const loadSong = async (
    id: string,
    presentationId?: string,
    expectedRevision?: string,
  ) => {
    const [s, p, r] = await Promise.all([
      api<Song>(`/songs/${id}`),
      api<typeof savedPresentations>(`/songs/${id}/presentations`),
      api<typeof revisions>(`/songs/${id}/revisions`),
    ]);
    if (expectedRevision && s.revision_id !== expectedRevision) {
      throw new Error(
        "Song revision changed. Reopen the latest song before arranging.",
      );
    }
    setSong(s);
    setDirty(false);
    setDraftOrder(undefined);
    setPresentation(
      presentationId
        ? await api<Presentation>(`/presentations/${presentationId}`)
        : null,
    );
    setSavedPresentations(p);
    setRevisions(r);
    setView(presentationId ? "Presentation" : "Song editor");
  };
  const openSong = (id: string) => void run(() => loadSong(id));
  const titles: Record<View, string> = {
    Dashboard: "A little preparation. A clear message.",
    Import: "From source to song.",
    "Song editor": "Make every line count.",
    Presentation: "Give the words room.",
    Settings: "Set up your workspace.",
  };
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a
          className="brand"
          href="#"
          onClick={(e) => {
            e.preventDefault();
            setView("Dashboard");
            void run(refresh);
          }}
        >
          <span className="brand-mark">
            R<span>≋</span>
          </span>
          <span>
            ReChorder<small>WORSHIP PREPARATION</small>
          </span>
        </a>
        <div className="workspace-label">YOUR WORKSPACE</div>
        <nav>
          {(
            [
              "Dashboard",
              "Import",
              "Song editor",
              "Presentation",
              "Settings",
            ] as View[]
          ).map((item, i) => (
            <button
              className={view === item ? "active" : ""}
              key={item}
              disabled={busy}
              onClick={() => {
                setView(item);
                if (item === "Dashboard") void run(refresh);
              }}
            >
              <span className="nav-icon">{["▦", "↥", "≡", "▣", "⚙"][i]}</span>
              {item}
              {item === "Import" && <span className="nav-plus">+</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-footer">
          <span className="status-dot" /> Local workspace
          <span className="version">RECHORDER / MVP 0.1</span>
        </div>
      </aside>
      <main>
        <header className="topbar">
          <div>
            <span className="muted">Workspace</span>
            <span className="breadcrumb">/</span>
            {view}
          </div>
        </header>
        <div className="content">
          <div className="page-heading">
            <div>
              <div className="eyebrow">
                {view === "Dashboard"
                  ? "READY FOR SUNDAY"
                  : "RECHORDER / " + view.toUpperCase()}
              </div>
              <h1>{titles[view]}</h1>
              <p className="muted">
                {view === "Dashboard"
                  ? "Your songs, arrangements, and slides. One local workspace."
                  : song && ["Song editor", "Presentation"].includes(view)
                    ? song.title
                    : "A thoughtful workflow for the people behind the screens."}
              </p>
            </div>
            {view === "Dashboard" && (
              <button className="primary" onClick={() => setView("Import")}>
                + Import lyrics
              </button>
            )}
          </div>
          {error && (
            <div className="error" role="alert">
              <strong>Couldn’t complete that action.</strong>
              <div>{error}</div>
              <button onClick={() => setError("")}>Dismiss</button>
            </div>
          )}
          {message && (
            <div className="success" role="status">
              {message}
            </div>
          )}
          {busy && (
            <div className="working" role="status">
              Working…
            </div>
          )}
          <fieldset disabled={busy} className="workspace-content">
            {view === "Dashboard" && (
              <>
                <div className="stats">
                  <div>
                    <span>SONG LIBRARY</span>
                    <strong>{String(songs.length).padStart(2, "0")}</strong>
                    <small>Ready to arrange</small>
                  </div>
                  <div>
                    <span>RECENT IMPORTS</span>
                    <strong>
                      {String(history.imports.length).padStart(2, "0")}
                    </strong>
                    <small>Reviewed and saved</small>
                  </div>
                  <div>
                    <span>STAGED EXPORTS</span>
                    <strong>
                      {String(history.exports.length).padStart(2, "0")}
                    </strong>
                    <small>Portable presentations</small>
                  </div>
                </div>
                <div className="dashboard-grid">
                  <section className="panel">
                    <div className="section-heading">
                      <h2>
                        Your song library{" "}
                        <span className="count">{songs.length}</span>
                      </h2>
                      <input
                        aria-label="Search song library"
                        placeholder="Search title or CCLI…"
                        value={search}
                        onChange={(e) => setSearch(e.target.value)}
                      />
                    </div>
                    {songs
                      .filter((s) =>
                        `${s.title} ${s.ccli_number ?? ""}`
                          .toLowerCase()
                          .includes(search.toLowerCase()),
                      )
                      .map((s) => (
                        <button
                          className="song-row"
                          key={s.id}
                          onClick={() => openSong(s.id)}
                        >
                          <span className="song-icon">♫</span>
                          <span>
                            <strong>{s.title}</strong>
                            <small>
                              {s.authors.filter(Boolean).join(", ") ||
                                "No author entered"}{" "}
                              {s.ccli_number && `· CCLI ${s.ccli_number}`}
                            </small>
                          </span>
                          <span className="revision">
                            REV {s.revision_number}
                          </span>
                          <span>↗</span>
                        </button>
                      ))}
                    {!songs.length && (
                      <Empty>
                        <span className="empty-symbol">♫</span>
                        <h3>Start with a song.</h3>
                        <p>Import a lyric document or paste your own text.</p>
                        <button onClick={() => setView("Import")}>
                          Import your first song →
                        </button>
                      </Empty>
                    )}
                  </section>
                  <section className="panel workflow">
                    <div className="eyebrow">YOUR NEXT SERVICE</div>
                    <h2>
                      Words first.
                      <br />
                      Slides follow.
                    </h2>
                    <p>
                      Bring in lyrics, make them yours, and prepare a
                      presentation your team can trust.
                    </p>
                    <ol>
                      <li>
                        <span>01</span>Import and review
                      </li>
                      <li>
                        <span>02</span>Edit and arrange
                      </li>
                      <li>
                        <span>03</span>Preview and export
                      </li>
                    </ol>
                    <small>TXT, PPTX, PDF and experimental PRO · 16:9</small>
                  </section>
                </div>
                <div className="import-grid">
                  <section className="panel">
                    <div className="section-heading">
                      <h3>Recent imports</h3>
                      <button onClick={() => void run(refresh)}>
                        Refresh ↻
                      </button>
                    </div>
                    {history.imports.slice(0, 8).map((i) => (
                      <div className="list-row" key={i.id}>
                        <button onClick={() => openSong(i.song_id)}>
                          {i.source}
                        </button>
                        <small>
                          {i.duplicate
                            ? "Duplicate reused"
                            : date(i.created_at)}
                        </small>
                      </div>
                    ))}
                    {!history.imports.length && (
                      <p className="muted">
                        Your reviewed imports will appear here.
                      </p>
                    )}
                  </section>
                  <section className="panel">
                    <h3>Recent exports</h3>
                    {history.exports.slice(0, 8).map((e) => (
                      <div className="list-row" key={e.id}>
                        <a href={`/api/exports/${e.id}/download`} download>
                          {e.format.toUpperCase()} ↓
                        </a>
                        <small>{date(e.created_at)}</small>
                      </div>
                    ))}
                    {!history.exports.length && (
                      <p className="muted">
                        Exported presentations will appear here.
                      </p>
                    )}
                  </section>
                </div>
              </>
            )}
            {view === "Import" && (
              <ImportView
                run={run}
                onReuse={loadSong}
                onArrange={async (songId, arrangement, expectedRevision) => {
                  await loadSong(songId, undefined, expectedRevision);
                  setDraftOrder(arrangement ?? []);
                  if (!arrangement) {
                    setMessage(
                      "Some imported sections differ. Build an order from the saved sections below.",
                    );
                  }
                  setView("Presentation");
                }}
                onSaved={async (s) => {
                  await loadSong(s.id);
                  setMessage(
                    "Song saved. Review metadata, then generate slides.",
                  );
                  await refresh();
                }}
              />
            )}
            {view === "Song editor" &&
              (song ? (
                <section className="panel">
                  <div className="section-heading">
                    <span className="pill">
                      REVISION {song.revision_number}
                    </span>
                    <button onClick={() => setView("Presentation")}>
                      Arrange slides →
                    </button>
                  </div>
                  {dirty && (
                    <p className="notice">
                      Unsaved changes. Save this revision before generating
                      slides.
                    </p>
                  )}
                  <SongEditor
                    song={song}
                    setSong={(next) => {
                      setSong(next);
                      setDirty(true);
                    }}
                  />
                  <div className="actions">
                    <span className="muted small">
                      Each save creates an immutable revision when content
                      changes.
                    </span>
                    <button
                      className="primary"
                      onClick={() =>
                        void run(async () => {
                          const s = await api<Song>(`/songs/${song.id}`, {
                            method: "PUT",
                            body: JSON.stringify({
                              song,
                              expected_revision: song.revision_id,
                            }),
                          });
                          setSong(s);
                          setDirty(false);
                          setPresentation(null);
                          setRevisions(await api(`/songs/${s.id}/revisions`));
                          await refresh();
                          setMessage(`Saved revision ${s.revision_number}.`);
                        })
                      }
                    >
                      Save song revision
                    </button>
                  </div>
                  <details>
                    <summary>
                      Saved arrangements ({savedPresentations.length})
                    </summary>
                    {savedPresentations.map((p) => (
                      <div className="list-row" key={p.id}>
                        <span>
                          {p.title} · {p.slides} slides · {date(p.created_at)}
                        </span>
                        <button
                          onClick={() =>
                            void run(async () => {
                              setPresentation(
                                await api(`/presentations/${p.id}`),
                              );
                              setView("Presentation");
                            })
                          }
                        >
                          Open preview
                        </button>
                        <button
                          onClick={() => {
                            if (
                              !window.confirm("Delete this saved arrangement?")
                            )
                              return;
                            void run(async () => {
                              await api<void>(`/presentations/${p.id}`, {
                                method: "DELETE",
                              });
                              setSavedPresentations((items) =>
                                items.filter((item) => item.id !== p.id),
                              );
                              if (presentation?.id === p.id)
                                setPresentation(null);
                            });
                          }}
                        >
                          Delete arrangement
                        </button>
                      </div>
                    ))}
                  </details>
                  <details>
                    <summary>Revision history ({revisions.length})</summary>
                    {revisions.map((r) => (
                      <div className="list-row" key={r.id}>
                        <span>
                          Revision {r.number} · {date(r.created_at)}
                        </span>
                        <button
                          onClick={() =>
                            void run(async () => {
                              const old = await api<Song>(
                                `/songs/${song.id}?revision=${r.id}`,
                              );
                              setSong({
                                ...old,
                                revision_id: song.revision_id,
                                revision_number: song.revision_number,
                                original_text: song.original_text,
                                source_blob_hash: song.source_blob_hash,
                                provenance: song.provenance,
                              });
                              setDirty(true);
                              setMessage(
                                "Historical content loaded for review. Save to create a new revision.",
                              );
                            })
                          }
                        >
                          Review content
                        </button>
                      </div>
                    ))}
                  </details>
                </section>
              ) : (
                <Empty>
                  Select a song from the dashboard or import lyrics to begin.
                </Empty>
              ))}
            {view === "Presentation" &&
              (song ? (
                <Generator
                  dirty={dirty}
                  key={`${song.id}:${presentation?.id ?? "new"}`}
                  song={song}
                  settings={settings}
                  run={run}
                  presentation={presentation}
                  draftOrder={draftOrder}
                  setPresentation={async (value) => {
                    setPresentation(value);
                    setSavedPresentations(
                      await api<typeof savedPresentations>(
                        `/songs/${value.song_id}/presentations`,
                      ),
                    );
                  }}
                />
              ) : (
                <Empty>Select a saved song to generate a presentation.</Empty>
              ))}
            {view === "Settings" && (
              <SettingsView
                settings={settings}
                setSettings={setSettings}
                run={run}
              />
            )}
          </fieldset>
          <footer className="page-footer">
            <span>Prepared with care. Stored on your computer.</span>
            <span>RECHORDER / LOCAL FIRST</span>
          </footer>
        </div>
      </main>
    </div>
  );
}

import { Fragment, useEffect, useState } from "react";
import { api, ApiError } from "./api";
import {
  defaultConfig,
  type History,
  type LibraryLayout,
  type Presentation,
  type Settings,
  type Song,
  type SongSummary,
} from "./types";
import Library from "./components/Library";
import { Icon, FileIcon } from "./components/Icons";
import { Empty, type Run } from "./components/shared";
import SongEditor from "./components/SongEditor";
import ImportView from "./components/ImportView";
import Generator from "./components/Generator";
import SettingsView from "./components/SettingsView";
type View = "Import" | "Song editor" | "Presentation" | "Settings";
const date = (value: string) =>
  new Date(value.endsWith("Z") ? value : value + "Z").toLocaleString();
export default function App() {
  const [view, setView] = useState<View>("Import");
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
  const [drawer, setDrawer] = useState(false);
  const [importType, setImportType] = useState("");
  const [layout, setLayout] = useState<LibraryLayout>({
    version: 0,
    folders: [],
    assignments: {},
    hide_reimport_tip: false,
  });
  const [ready, setReady] = useState(false);
  const [studio, setStudio] = useState(false);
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
      const [preferences, library] = await Promise.all([
        api<Settings>("/settings"),
        api<LibraryLayout>("/library-layout"),
        refresh(),
      ]);
      setSettings(preferences);
      setLayout(library);
      setReady(true);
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
    const saved = presentationId
      ? await api<Presentation>(`/presentations/${presentationId}`)
      : null;
    setSong(s);
    setDirty(false);
    setDraftOrder(undefined);
    setPresentation(saved);
    setStudio(!!saved);
    setSavedPresentations(p);
    setRevisions(r);
    navigate(presentationId ? "Presentation" : "Song editor");
  };

  function navigate(next: View) {
    setView(next);
    setDrawer(false);
    setMessage("");
    setError("");
    if (next === "Presentation" && song) setStudio(true);
    window.scrollTo(0, 0);
  }
  useEffect(() => {
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawer(false);
    };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, []);
  useEffect(() => {
    if (!dirty) return;
    function warn(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = true;
    }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  const allowReplace = () =>
    !dirty || window.confirm("Discard unsaved song edits?");
  function openSong(id: string) {
    if (id === song?.id) navigate("Song editor");
    else if (allowReplace()) void run(() => loadSong(id));
  }
  function saveLayout(next: LibraryLayout) {
    setLayout(next);
    void run(async () => {
      try {
        setLayout(
          await api<LibraryLayout>("/library-layout", {
            method: "PUT",
            body: JSON.stringify(next),
          }),
        );
      } catch (e) {
        setLayout(layout);
        if (e instanceof ApiError && e.status === 409)
          setLayout(await api<LibraryLayout>("/library-layout"));
        throw e;
      }
    });
  }
  const inSong = view === "Song editor" || view === "Presentation";
  return (
    <div className="app-shell">
      {drawer && (
        <button
          aria-label="Dismiss library"
          className="scrim"
          onClick={() => setDrawer(false)}
        />
      )}
      <aside className={drawer ? "sidebar open" : "sidebar"} id="sidebar">
        <Library
          songs={songs}
          history={history}
          layout={layout}
          active={song?.id}
          busy={busy || !ready}
          saveLayout={saveLayout}
          openSong={openSong}
          navigate={navigate}
          settings={view === "Settings"}
          close={() => setDrawer(false)}
        />
      </aside>
      <main>
        <header className="topbar">
          <button
            className="mobile-only icon-button"
            aria-expanded={drawer}
            aria-controls="sidebar"
            aria-label="Open library"
            onClick={() => setDrawer(true)}
          >
            <Icon name="menu" size={20} />
          </button>
          <div className="breadcrumb">
            <span>Workspace</span>
            <span>/</span>
            {view}
            {inSong && song && <strong title={song.title}>{song.title}</strong>}
          </div>
          <nav aria-label="Workflow timeline">
            {(["Import", "Song editor", "Presentation"] as const).map(
              (step, i) => (
                <Fragment key={step}>
                  {i > 0 && <Icon name="right" size={14} />}
                  <button
                    disabled={busy}
                    aria-current={view === step ? "step" : undefined}
                    onClick={() => navigate(step)}
                  >
                    <span>{i + 1}.</span> {["Import", "Edit", "Present"][i]}
                  </button>
                </Fragment>
              ),
            )}
          </nav>
          <div className="top-status" aria-live="polite">
            {view === "Settings" ? (
              "ReChorder"
            ) : view === "Import" ? (
              importType ? (
                <>
                  <FileIcon file={importType} />
                  {importType} import
                </>
              ) : (
                "No file selected"
              )
            ) : !song ? (
              "No song selected"
            ) : view === "Presentation" ? (
              `REV ${presentation ? (revisions.find((r) => r.id === presentation.revision_id)?.number ?? song.revision_number) : song.revision_number} · 16:9`
            ) : (
              `CCLI ${song.ccli_number || "—"}`
            )}
          </div>
        </header>
        <div className="content">
          {error && (
            <div className="error" role="alert">
              <span>{error}</span>
              <button
                onClick={() => (ready ? setError("") : location.reload())}
              >
                {ready ? "Dismiss" : "Reload"}
              </button>
            </div>
          )}
          {message && (
            <div className="success" role="status">
              <Icon name="check" />
              {message}
              <button
                className="icon-button"
                aria-label="Dismiss message"
                onClick={() => setMessage("")}
              >
                <Icon name="close" />
              </button>
            </div>
          )}
          {busy && (
            <div className="working" role="status">
              Working…
            </div>
          )}
          <fieldset className="workspace-content" disabled={busy || !ready}>
            <div hidden={view !== "Import"}>
              <ImportView
                run={run}
                allowReplace={allowReplace}
                setImportType={setImportType}
                hideTip={layout.hide_reimport_tip}
                setHideTip={(hide_reimport_tip) =>
                  saveLayout({ ...layout, hide_reimport_tip })
                }
                onReuse={loadSong}
                onArrange={async (songId, arrangement, expectedRevision) => {
                  await loadSong(songId, undefined, expectedRevision);
                  setDraftOrder(arrangement ?? []);
                  setStudio(true);
                  setView("Presentation");
                  if (!arrangement)
                    setMessage(
                      "Some sections differ. Choose the saved sections to build the order.",
                    );
                }}
                onSaved={async (s) => {
                  await loadSong(s.id);
                  setMessage(
                    "Song saved. Review the sections before arranging slides.",
                  );
                  await refresh();
                }}
              />
            </div>
            {inSong && !song && (
              <Empty>
                <Icon name="pages" size={30} />
                <h2>Select a song</h2>
                <p>
                  Choose a saved song from the library or import lyrics to
                  begin.
                </p>
                <button className="primary" onClick={() => navigate("Import")}>
                  Import lyrics
                </button>
              </Empty>
            )}
            {view === "Song editor" && song && (
              <>
                <section className="panel editor-intro">
                  <div className="section-heading">
                    <div className="row">
                      <span className="pill">
                        Revision {song.revision_number}
                      </span>
                      <span className="muted small">
                        {dirty
                          ? "Unsaved changes. Save this revision before arranging slides."
                          : "Saving changes creates a new revision."}
                      </span>
                    </div>
                    <button
                      className="primary"
                      disabled={dirty}
                      onClick={() => navigate("Presentation")}
                    >
                      Arrange slides →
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
                              navigate("Presentation");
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
                              if (!allowReplace()) return;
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
                <SongEditor
                  key={song.id}
                  song={song}
                  setSong={(next) => {
                    setSong(next);
                    setDirty(true);
                  }}
                  footer={
                    <div className="actions">
                      <span className="muted small">
                        {dirty
                          ? "Unsaved edits"
                          : "Revision " + song.revision_number}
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
                            setStudio(false);
                            setDraftOrder(undefined);
                            setRevisions(await api(`/songs/${s.id}/revisions`));
                            await refresh();
                            setMessage(`Saved revision ${s.revision_number}.`);
                          })
                        }
                      >
                        Save song revision
                      </button>
                    </div>
                  }
                />
              </>
            )}
            {song && studio && (
              <div hidden={view !== "Presentation"}>
                <Generator
                  onExport={refresh}
                  dirty={dirty}
                  key={`${song.id}:${song.revision_id}:${presentation?.id ?? "new"}`}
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
              </div>
            )}
            {view === "Settings" && (
              <SettingsView
                settings={settings}
                setSettings={(s) => {
                  setSettings(s);
                  setMessage("Settings saved.");
                }}
                run={run}
              />
            )}
          </fieldset>
        </div>
      </main>
    </div>
  );
}

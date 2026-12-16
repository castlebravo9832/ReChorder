import { contactEmail, feedbackFormUrl } from "../support";
import { useState } from "react";
import { Icon, FileIcon } from "./Icons";
import Modal from "./Modal";
import type { LibraryLayout, SongSummary, History } from "../types";
type Props = {
  songs: SongSummary[];
  history: History;
  active?: string;
  layout: LibraryLayout;
  saveLayout: (next: LibraryLayout) => void;
  openSong: (id: string) => void;
  settings: boolean;
  navigate: (view: "Settings" | "Import") => void;
  close: () => void;
  busy: boolean;
};
const unfiled = "Unfiled";
function filename(path: string) {
  return path.split(/[\\/]/).pop() || "Pasted text";
}
export default function Library({
  songs,
  history,
  active,
  layout,
  saveLayout,
  openSong,
  settings,
  navigate,
  close,
  busy,
}: Props) {
  const [search, setSearch] = useState("");
  const [closed, setClosed] = useState<string[]>([]);
  const [editing, setEditing] = useState<string>();
  const [name, setName] = useState("");
  const [moving, setMoving] = useState<SongSummary>();
  const [support, setSupport] = useState(false);
  const [drag, setDrag] = useState("");
  const [over, setOver] = useState("");
  const query = search.trim().toLowerCase();
  const visible = songs.filter(
    (s) =>
      s.title.toLowerCase().includes(query) ||
      !!s.ccli_number?.includes(query.replace(/^ccli\s*#?\s*/, "")) ||
      !query,
  );
  const folders = [unfiled, ...layout.folders];
  function move(id: string, folder: string) {
    if (busy || !songs.some((s) => s.id === id)) return;
    const assignments = { ...layout.assignments };
    if (folder === unfiled) delete assignments[id];
    else assignments[id] = folder;
    saveLayout({ ...layout, assignments });
    setClosed(closed.filter((f) => f !== folder));
    setMoving(undefined);
  }
  function edit(folder = "") {
    setName(folder);
    setEditing(folder);
  }
  function changeFolder(next: string) {
    if (editing === undefined || busy) return;
    const assignments = { ...layout.assignments };
    for (const [id, folder] of Object.entries(assignments)) {
      if (folder === editing) {
        if (next) assignments[id] = next;
        else delete assignments[id];
      }
    }
    const folders = editing
      ? layout.folders.map((f) => (f === editing ? next : f)).filter(Boolean)
      : [...layout.folders, next];
    saveLayout({ ...layout, folders, assignments });
    setClosed(closed.filter((f) => f !== editing && f !== next));
    setEditing(undefined);
  }
  const collision = folders.some(
    (f) => f !== editing && f.toLowerCase() === name.trim().toLowerCase(),
  );
  return (
    <>
      <div className="brand-row">
        <button
          className="brand"
          disabled={busy}
          onClick={() => navigate("Import")}
        >
          <span className="brand-mark">R</span>ReChorder
        </button>
        <button
          className="icon-button mobile-only"
          onClick={close}
          aria-label="Close library"
        >
          <Icon name="close" />
        </button>
      </div>
      <div className="recent-list">
        <details>
          <summary>
            Recent imports ({Math.min(3, history.imports.length)})
          </summary>
          {history.imports.slice(0, 3).map((item) => (
            <button
              disabled={busy}
              className="recent"
              key={item.id}
              title={item.source}
              onClick={() => openSong(item.song_id)}
            >
              <FileIcon file={item.source} />
              <span>{filename(item.source)}</span>
            </button>
          ))}
          {!history.imports.length && <p>No saved imports yet.</p>}
        </details>
        <details>
          <summary>
            Recent exports ({Math.min(3, history.exports.length)})
          </summary>
          {history.exports.slice(0, 3).map((item) => (
            <a
              className="recent"
              download
              key={item.id}
              href={`/api/exports/${item.id}/download`}
              title={filename(item.output_path)}
            >
              <FileIcon file={item.format} />
              <span>{filename(item.output_path)}</span>
              <Icon name="download" size={14} />
            </a>
          ))}
          {!history.exports.length && <p>No slide exports yet.</p>}
        </details>
      </div>
      <section className="library">
        <div className="library-heading">
          <h2>Song library</h2>
          <span className="count">{visible.length}</span>
          <button
            className="icon-button"
            title="New folder"
            aria-label="New folder"
            disabled={busy}
            onClick={() => edit()}
          >
            <Icon name="plus" />
          </button>
        </div>
        <label className="search">
          <Icon name="search" />
          <input
            type="search"
            aria-label="Search song library"
            placeholder="Search title or CCLI…"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setClosed([]);
            }}
          />
        </label>
        <div className="folders">
          {query && !visible.length && (
            <p className="small muted">No songs found.</p>
          )}
          {folders.map((folder) => {
            const items = visible.filter(
              (s) => (layout.assignments[s.id] ?? unfiled) === folder,
            );
            const expanded = !closed.includes(folder);
            return (
              <div
                key={folder}
                className={over === folder ? "folder over" : "folder"}
                onDragOver={(e) => {
                  if (!drag) return;
                  e.preventDefault();
                  e.dataTransfer.dropEffect = "move";
                  setOver(folder);
                }}
                onDragLeave={(e) => {
                  if (!e.currentTarget.contains(e.relatedTarget as Node | null))
                    setOver("");
                }}
                onDrop={(e) => {
                  if (!drag) return;
                  e.preventDefault();
                  move(drag, folder);
                  setDrag("");
                  setOver("");
                }}
              >
                <div className="folder-head">
                  <button
                    className="folder-toggle"
                    aria-expanded={expanded}
                    onClick={() =>
                      setClosed(
                        expanded
                          ? [...closed, folder]
                          : closed.filter((f) => f !== folder),
                      )
                    }
                  >
                    <Icon name="folder" />
                    <span>{folder}</span>
                    <Icon name="chevron" size={14} />
                  </button>
                  {folder !== unfiled && (
                    <button
                      className="icon-button"
                      aria-label={`Edit folder ${folder}`}
                      title="Rename or remove folder"
                      disabled={busy}
                      onClick={() => edit(folder)}
                    >
                      <Icon name="edit" size={13} />
                    </button>
                  )}
                </div>
                {expanded && (
                  <div className="folder-body">
                    {items.map((song) => (
                      <div
                        key={song.id}
                        className={`song-card ${song.id === active ? "selected" : ""}`}
                        draggable={!busy}
                        onDragStart={(e) => {
                          e.dataTransfer.effectAllowed = "move";
                          e.dataTransfer.setData(
                            "application/x-rechorder-song",
                            song.id,
                          );
                          setDrag(song.id);
                        }}
                        onDragEnd={() => {
                          setDrag("");
                          setOver("");
                        }}
                      >
                        <button
                          disabled={busy}
                          className="song-row"
                          title={song.title}
                          onClick={() => openSong(song.id)}
                        >
                          <Icon name="grip" size={14} />
                          <span>
                            <strong>{song.title}</strong>
                            <small>CCLI {song.ccli_number || "—"}</small>
                          </span>
                        </button>
                        <button
                          className="icon-button move-song"
                          disabled={busy}
                          aria-label={`Move ${song.title} to folder`}
                          title="Move to folder"
                          onClick={() => setMoving(song)}
                        >
                          <Icon name="move" size={14} />
                        </button>
                      </div>
                    ))}
                    {!items.length && (
                      <div className="folder-empty">
                        {folder === unfiled && !songs.length
                          ? "Saved songs appear here."
                          : "Drop songs here"}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>
      <footer className="sidebar-footer">
        <button
          className={settings ? "selected" : ""}
          disabled={busy}
          onClick={() => navigate("Settings")}
        >
          <Icon name="settings" />
          Settings
        </button>
        <a
          href="#feedback-support"
          onClick={(e) => {
            e.preventDefault();
            setSupport(true);
          }}
        >
          <Icon name="help" />
          Feedback &amp; Support
        </a>
        <div className="local">
          <span />
          Local
        </div>
      </footer>
      {editing !== undefined && (
        <Modal
          title={editing ? "Edit folder" : "New folder"}
          onClose={() => setEditing(undefined)}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (!collision && name.trim()) changeFolder(name.trim());
            }}
          >
            <label className="field">
              Folder name
              <input
                autoFocus
                maxLength={80}
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </label>
            {collision && (
              <p role="alert">A folder with that name already exists.</p>
            )}
            <div className="actions">
              {editing && (
                <button
                  type="button"
                  className="danger"
                  onClick={() => {
                    if (
                      window.confirm(
                        "Remove this folder and return its songs to Unfiled?",
                      )
                    )
                      changeFolder("");
                  }}
                >
                  Remove folder
                </button>
              )}
              <button
                className="primary"
                disabled={!name.trim() || collision || busy}
              >
                {editing ? "Save changes" : "Create folder"}
              </button>
            </div>
          </form>
        </Modal>
      )}
      {moving && (
        <Modal
          title={`Move ${moving.title}`}
          onClose={() => setMoving(undefined)}
        >
          <div className="row">
            {folders.map((f) => (
              <button
                key={f}
                disabled={(layout.assignments[moving.id] ?? unfiled) === f}
                onClick={() => move(moving.id, f)}
              >
                <Icon name="folder" />
                {f}
              </button>
            ))}
          </div>
        </Modal>
      )}
      {support && <Support onClose={() => setSupport(false)} />}
    </>
  );
}
function Support({ onClose }: { onClose: () => void }) {
  const [copied, setCopied] = useState(false);
  const [feedback, setFeedback] = useState(
    "What I tried\n\nWhat I expected\n\nWhat happened\n\nDevice and browser\n",
  );
  return (
    <Modal title="Feedback & Support" onClose={onClose}>
      <p>
        Save a reviewed song to edit its sections. Save your latest revision
        before arranging slides. On Present, save the slides to enable export.
      </p>
      <div className="row">
        {feedbackFormUrl && (
          <a
            href={feedbackFormUrl}
            className="download"
            target="_blank"
            rel="noopener noreferrer"
          >
            Open feedback form ↗
          </a>
        )}
        {contactEmail && (
          <a className="download" href={`mailto:${contactEmail}`}>
            {contactEmail}
          </a>
        )}
      </div>
      <p>
        For help, share this note with the person who provided ReChorder. Leave
        out lyrics and private information.
      </p>
      <textarea
        aria-label="Feedback"
        rows={9}
        value={feedback}
        onChange={(e) => {
          setFeedback(e.target.value);
          setCopied(false);
        }}
      />
      <button
        onClick={async (e) => {
          const area = e.currentTarget
            .previousElementSibling as HTMLTextAreaElement;
          try {
            await navigator.clipboard.writeText(feedback);
            setCopied(true);
          } catch {
            area.select();
          }
        }}
      >
        {copied ? "Copied" : "Copy feedback"}
      </button>
    </Modal>
  );
}

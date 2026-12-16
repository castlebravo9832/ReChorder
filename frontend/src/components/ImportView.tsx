import { useEffect, useRef, useState } from "react";
import { api, post } from "../api";
import { Icon, FileIcon, fileType } from "./Icons";
import { type Run } from "./shared";
import type { Preview, Song } from "../types";
import SongEditor from "./SongEditor";
import ExistingConversion, {
  type ConversionMatch,
  type MatchChoice,
} from "./ExistingConversion";

type ImportResult = Preview | { decision: "match"; matches: ConversionMatch[] };
type ImportRequest = (processNew: boolean) => Promise<ImportResult>;
type ReviewedImport = Preview & {
  destination?: Extract<MatchChoice, { action: "arrange" | "override" }>;
};
export default function ImportView({
  run,
  allowReplace,
  hideTip,
  setHideTip,
  setImportType,
  onSaved,
  onReuse,
  onArrange,
}: {
  run: Run;
  allowReplace: () => boolean;
  hideTip: boolean;
  setHideTip: (hide: boolean) => void;
  setImportType: (type: string) => void;
  onSaved: (song: Song) => Promise<void>;
  onReuse: (songId: string, presentationId?: string) => Promise<void>;
  onArrange: (
    songId: string,
    arrangement: string[] | null,
    expectedRevision: string,
  ) => Promise<void>;
}) {
  const [matchDialog, setMatchDialog] = useState<{
    matches: ConversionMatch[];
    resolve: (choice: MatchChoice) => void;
  } | null>(null);
  const [reused, setReused] = useState<ConversionMatch[]>([]);
  const [previews, setPreviews] = useState<ReviewedImport[]>([]);
  const [selected, setSelected] = useState(0);
  const [text, setText] = useState("");

  const [expanded, setExpanded] = useState(true);
  const [tip, setTip] = useState(false);
  const [over, setOver] = useState(false);
  const preview = previews[selected];
  const type = preview
    ? fileType(preview.song.processing?.document.filename || "pasted.txt")
    : "";
  useEffect(() => setImportType(type), [type, setImportType]);
  const pending = useRef(new Set<string>());
  function discard(id: string) {
    void api("/import/preview/" + id, {
      method: "DELETE",
      keepalive: true,
    }).catch(() => {
      // The server also bounds unsaved uploads and drops them on exit.
    });
  }
  useEffect(() => {
    const active = new Set(
      previews.filter((p) => p.song.source_blob_hash).map((p) => p.song.id),
    );
    for (const id of pending.current) if (!active.has(id)) discard(id);
    pending.current = active;
  }, [previews]);
  useEffect(() => () => pending.current.forEach(discard), []);
  function clear() {
    setPreviews([]);
    setSelected(0);
    setText("");
    setTip(false);
    setExpanded(true);
    setReused([]);
  }
  function reviewed() {
    const remaining = previews.filter((_, i) => i !== selected);
    if (!remaining.length) clear();
    else {
      setPreviews(remaining);
      setSelected(0);
      setTip(false);
    }
  }
  async function importOne(
    request: ImportRequest,
  ): Promise<
    ReviewedImport | { reuse: Extract<MatchChoice, { action: "reuse" }> } | null
  > {
    let result = await request(false);
    let destination: ReviewedImport["destination"];
    if ("decision" in result) {
      const matches = result.matches;
      const choice = await new Promise<MatchChoice>((resolve) =>
        setMatchDialog({ matches, resolve }),
      );
      setMatchDialog(null);
      if (choice.action === "cancel") return null;
      if (choice.action === "reuse") {
        return { reuse: choice };
      }
      if (choice.action === "arrange" || choice.action === "override") {
        destination = choice;
      }
      result = await request(true);
    }
    if ("decision" in result)
      throw new Error("Unexpected repeated match decision");
    return { ...result, destination };
  }

  function importSources(sources: { name: string; request: ImportRequest }[]) {
    if (!sources.length) return;
    setOver(false);
    setExpanded(false);
    setTip(false);
    void run(async () => {
      const loaded: ReviewedImport[] = [];
      const errors: string[] = [];
      const matches: ConversionMatch[] = [];
      for (const source of sources) {
        try {
          const result = await importOne(source.request);
          if (result && "reuse" in result) {
            const { match, presentationId } = result.reuse;
            if (sources.length === 1) {
              if (allowReplace()) {
                await onReuse(match.song_id, presentationId);
                clear();
                return;
              }
            } else matches.push(match);
          } else if (result) loaded.push(result);
        } catch (error) {
          errors.push(
            source.name +
              " · " +
              (error instanceof Error ? error.message : String(error)),
          );
        }
      }
      if (loaded.length || matches.length) {
        setReused(matches);
        setPreviews(loaded);
        setSelected(0);
        setTip(!hideTip && !!loaded.length);
      }
      if (!loaded.length) setExpanded(true);
      if (errors.length) throw new Error(errors.join("\n"));
    });
  }
  function files(list: FileList | null) {
    importSources(
      Array.from(list ?? []).map((file) => ({
        name: file.name,
        request: async (processNew) => {
          const form = new FormData();
          form.append("file", file);
          form.append("process_new", String(processNew));
          return api<ImportResult>("/import/preview", {
            method: "POST",
            body: form,
          });
        },
      })),
    );
  }
  return (
    <>
      {matchDialog && (
        <ExistingConversion
          matches={matchDialog.matches}
          choose={matchDialog.resolve}
        />
      )}
      <section className="panel import-source">
        <header className="panel-head">
          <h1>Bring your lyrics</h1>
          <button
            aria-expanded={expanded}
            aria-controls="import-body"
            onClick={() => {
              setExpanded(!expanded);
              setTip(false);
            }}
          >
            {expanded ? "Collapse" : "Expand"}
            <Icon name="chevron" size={14} />
          </button>
        </header>
        <div className="import-grid" id="import-body" hidden={!expanded}>
          <label
            className={over ? "drop-zone over" : "drop-zone"}
            onDragOver={(e) => {
              if (e.dataTransfer.types.includes("Files")) {
                e.preventDefault();
                setOver(true);
              }
            }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setOver(false);
              if (!e.currentTarget.querySelector("input")?.matches(":disabled"))
                files(e.dataTransfer.files);
            }}
          >
            <div className="file-set">
              {["pdf", "docx", "cho", "txt"].map((f) => (
                <FileIcon file={f} size={29} key={f} />
              ))}
            </div>
            <strong>Choose lyric files</strong>
            <span>Click to browse or drop files here.</span>
            <small>Chord charts, lyric sheets and ChordPro</small>
            <input
              type="file"
              accept=".pdf,.docx,.rtf,.txt,.csv,.chordpro,.cho,.chopro,.crd,.pro"
              multiple
              aria-label="Choose lyric files"
              onChange={(e) => {
                files(e.target.files);
                e.target.value = "";
              }}
            />
          </label>
          <div className="paste">
            <textarea
              rows={7}
              aria-label="Paste lyrics"
              placeholder={
                "Song title\n\nVerse 1\nType or paste your lyrics here…"
              }
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            <button
              className="primary"
              disabled={!text.trim()}
              onClick={() =>
                importSources([
                  {
                    name: "Pasted lyrics",
                    request: (processNew) =>
                      api<ImportResult>(
                        "/import/text",
                        post({ text, process_new: processNew }),
                      ),
                  },
                ])
              }
            >
              Transcribe
            </button>
          </div>
        </div>
      </section>
      {!expanded && tip && (
        <aside className="tip">
          <div className="row">
            <strong>You can re-import above if you messed up.</strong>
            <button
              className="icon-button"
              aria-label="Dismiss tip"
              onClick={() => setTip(false)}
            >
              <Icon name="close" />
            </button>
          </div>
          <label>
            <input
              type="checkbox"
              checked={hideTip}
              onChange={(e) => setHideTip(e.target.checked)}
            />
            Don't show this again
          </label>
        </aside>
      )}
      {reused.map((item, i) => (
        <p className="notice" key={i}>
          Reused {item.title}.{" "}
          <button
            onClick={() => {
              if (allowReplace())
                void run(() =>
                  onReuse(item.song_id, item.presentations[0]?.id),
                );
            }}
          >
            Open saved conversion
          </button>
        </p>
      ))}
      {preview && (
        <section className="panel review">
          <header className="panel-head">
            <h2>Extraction review</h2>
            <div className="file-choice">
              <FileIcon file={type} />
              {previews.length > 1 ? (
                <select
                  aria-label="Choose extracted file"
                  value={selected}
                  onChange={(e) => setSelected(Number(e.target.value))}
                >
                  {previews.map((item, i) => (
                    <option key={i} value={i}>
                      {i + 1}.{" "}
                      {item.song.processing?.document.filename ||
                        item.song.title}
                    </option>
                  ))}
                </select>
              ) : (
                <span>
                  {preview.song.processing?.document.filename || "Pasted text"}
                </span>
              )}
            </div>
          </header>
          <div className="review-body">
            {preview.extraction.warnings.map((warning, i) => (
              <p className="notice" key={i}>
                {warning}
              </p>
            ))}
            {preview.song.processing?.engine === "songselect" && (
              <p className="notice">
                SongSelect parsed locally. Review the extracted sections before
                saving.
              </p>
            )}
            <SongEditor
              key={preview.song.id}
              reviewing
              song={preview.song}
              setSong={(song) =>
                setPreviews(
                  previews.map((p, i) => (i === selected ? { ...p, song } : p)),
                )
              }
            />
            {preview.destination && (
              <p className="muted">
                {preview.destination.action === "override"
                  ? "Save a new revision of"
                  : "Arrange the saved sections from"}{" "}
                {preview.destination.match.title}.
              </p>
            )}
            <div className="actions">
              <button className="danger" onClick={clear}>
                Clear import
              </button>
              <button
                className="primary"
                onClick={() =>
                  void run(async () => {
                    if (!allowReplace()) return;
                    const destination = preview.destination;
                    const match = destination?.match;
                    const body = match
                      ? {
                          song: preview.song,
                          expected_revision: match.revision_id,
                        }
                      : preview.song;
                    if (destination?.action === "arrange") {
                      const { arrangement } = await api<{
                        arrangement: string[] | null;
                      }>(
                        `/songs/${destination.match.song_id}/arrangement-preview`,
                        post(body),
                      );
                      await onArrange(
                        destination.match.song_id,
                        arrangement,
                        destination.match.revision_id,
                      );
                      reviewed();
                      return;
                    }
                    const result = await api<{
                      song: Song;
                      duplicate: boolean;
                    }>(
                      destination?.action === "override"
                        ? `/songs/${destination.match.song_id}/import-replacement`
                        : "/songs",
                      post(body),
                    );
                    await onSaved(result.song);
                    reviewed();
                  })
                }
              >
                {preview.destination?.action === "arrange"
                  ? "Review new arrangement →"
                  : preview.destination?.action === "override"
                    ? "Save replacement as new revision"
                    : "Save reviewed song →"}
              </button>
            </div>
          </div>
        </section>
      )}
    </>
  );
}

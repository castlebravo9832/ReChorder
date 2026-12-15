import { useState } from "react";
import { api, post } from "../api";
import { Field, type Run } from "./shared";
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
  onSaved,
  onReuse,
  onArrange,
}: {
  run: Run;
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
  const [mapping, setMapping] = useState({
    title: "title",
    section: "section",
    lyrics: "lyrics",
  });
  const [number, setNumber] = useState("");
  const [query, setQuery] = useState("");
  const [provider, setProvider] = useState("hymnary");
  const [discovery, setDiscovery] = useState<{
    url: string;
    reason?: string;
    message?: string;
  } | null>(null);
  const preview = previews[selected];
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
        setReused((items) => [...items, choice.match]);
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
  async function importSingle(request: ImportRequest) {
    const result = await importOne(request);
    if (!result) return;
    if ("reuse" in result)
      await onReuse(result.reuse.match.song_id, result.reuse.presentationId);
    else {
      setPreviews([result]);
      setSelected(0);
    }
  }
  return (
    <>
      {matchDialog && (
        <ExistingConversion
          matches={matchDialog.matches}
          choose={(choice) => matchDialog.resolve(choice)}
        />
      )}
      {reused.map((item, i) => (
        <p className="notice" key={`${item.song_id}-${i}`}>
          Reused {item.title} from your library.{" "}
          <button
            onClick={() =>
              void run(() => onReuse(item.song_id, item.presentations[0]?.id))
            }
          >
            Open saved conversion
          </button>
        </p>
      ))}
      <div className="import-grid">
        <section className="panel">
          <div className="eyebrow">01 / ACQUIRE</div>
          <h2>Bring your lyrics.</h2>
          <p className="muted">
            Select one or more lyric documents. Review extraction before
            anything enters your song library.
          </p>
          <label className="drop-zone">
            <span className="upload-icon">↥</span>
            <strong>Choose lyric files</strong>
            <span>PDF, ChordPro, DOCX, RTF, TXT or CSV · up to 20 MB each</span>
            <input
              type="file"
              accept=".pdf,.docx,.rtf,.txt,.csv,.chordpro,.cho,.chopro,.crd,.pro"
              multiple
              aria-label="Choose lyric files"
              onChange={(e) => {
                const files = Array.from(e.target.files ?? []);
                void run(async () => {
                  const loaded: ReviewedImport[] = [];
                  const errors: string[] = [];
                  for (const file of files) {
                    try {
                      const result = await importOne(async (processNew) => {
                        const form = new FormData();
                        form.append("file", file);
                        form.append("mapping", JSON.stringify(mapping));
                        form.append("process_new", String(processNew));
                        return api<ImportResult>("/import/preview", {
                          method: "POST",
                          body: form,
                        });
                      });
                      if (result && "reuse" in result) {
                        if (files.length === 1)
                          await onReuse(
                            result.reuse.match.song_id,
                            result.reuse.presentationId,
                          );
                      } else if (result) loaded.push(result);
                    } catch (error) {
                      errors.push(`${file.name}: ${error}`);
                    }
                  }
                  setPreviews(loaded);
                  setSelected(0);
                  if (errors.length) throw new Error(errors.join("\n"));
                });
                e.target.value = "";
              }}
            />
          </label>
          <details>
            <summary>CSV column mappings</summary>
            <div className="form-grid">
              {Object.entries(mapping).map(([key, value]) => (
                <Field key={key} label={key}>
                  <input
                    value={value}
                    onChange={(e) =>
                      setMapping({ ...mapping, [key]: e.target.value })
                    }
                  />
                </Field>
              ))}
            </div>
          </details>
          <details>
            <summary>Paste lyrics instead</summary>
            <textarea
              aria-label="Paste lyrics"
              rows={8}
              placeholder={
                "Morning Light\n\nVerse 1\nYour original lyrics here…"
              }
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
            <button
              disabled={!text.trim()}
              onClick={() =>
                void run(async () => {
                  const submittedText = text;
                  await importSingle((processNew) =>
                    api<ImportResult>(
                      "/import/text",
                      post({
                        text: submittedText,
                        process_new: processNew,
                      }),
                    ),
                  );
                })
              }
            >
              Parse and review text
            </button>
          </details>
        </section>
        <section className="panel">
          <div className="eyebrow">OPTIONAL SOURCES</div>
          <h3>Find your source</h3>
          <Field label="CCLI song number">
            <input value={number} onChange={(e) => setNumber(e.target.value)} />
          </Field>
          <button
            onClick={() =>
              void run(async () =>
                setDiscovery(
                  await api(`/songselect/${encodeURIComponent(number)}`),
                ),
              )
            }
          >
            Look up SongSelect
          </button>
          <div className="divider" />
          <Field label="Web source">
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
            >
              {["hymnary", "genius", "elevation", "hillsong", "spotify"].map(
                (p) => (
                  <option key={p}>{p}</option>
                ),
              )}
            </select>
          </Field>
          <Field label="Song or author">
            <input value={query} onChange={(e) => setQuery(e.target.value)} />
          </Field>
          <button
            onClick={() =>
              void run(async () =>
                setDiscovery(
                  await api(
                    `/discover/${provider}?query=${encodeURIComponent(query)}`,
                  ),
                ),
              )
            }
          >
            Find source link ↗
          </button>
          {discovery && (
            <div className="notice">
              <p>{discovery.reason ?? discovery.message}</p>
              <a href={discovery.url} target="_blank" rel="noreferrer">
                Open provider ↗
              </a>
            </div>
          )}
          <p className="muted small">
            Provider links are manual discovery. Lyrics require your own
            authorized text or export.
          </p>
        </section>
      </div>
      {previews.length > 0 && (
        <section className="panel">
          <div className="section-heading">
            <div>
              <div className="eyebrow">02 / REVIEW</div>
              <h2>Extraction review</h2>
            </div>
            <select
              aria-label="Choose extracted file"
              value={selected}
              onChange={(e) => setSelected(Number(e.target.value))}
            >
              {previews.map((p, i) => (
                <option value={i} key={i}>
                  {i + 1}. {p.song.title}
                </option>
              ))}
            </select>
          </div>
          {preview.extraction.warnings.map((warning, i) => (
            <p className="notice" key={i}>
              {warning}
            </p>
          ))}
          {preview.song.processing?.engine === "songselect" && (
            <p className="notice">
              SongSelect parsed locally. Review the result below.
            </p>
          )}
          <SongEditor
            key={preview.song.id}
            song={preview.song}
            setSong={(song) =>
              setPreviews(
                previews.map((p, i) => (i === selected ? { ...p, song } : p)),
              )
            }
          />
          <div className="actions">
            <span className="muted small">
              {preview.destination?.action === "override"
                ? `Save a new revision of ${preview.destination.match.title}. Earlier revisions remain available.`
                : preview.destination?.action === "arrange"
                  ? `Use the saved sections from ${preview.destination.match.title} to build another arrangement.`
                  : "Saving checks for matching CCLI, title/authors and content."}
            </span>
            <button
              className="primary"
              onClick={() =>
                void run(async () => {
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
                    return;
                  }
                  const result = await api<{ song: Song; duplicate: boolean }>(
                    destination?.action === "override"
                      ? `/songs/${destination.match.song_id}/import-replacement`
                      : "/songs",
                    post(body),
                  );
                  await onSaved(result.song);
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
        </section>
      )}
    </>
  );
}

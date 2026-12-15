import {
  useEffect,
  useRef,
  useState,
  type InputHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import type { LyricLine, Song } from "../types";
import { Field } from "./shared";
import ProcessingReview from "./ProcessingReview";
export default function SongEditor({
  song,
  setSong,
}: {
  song: Song;
  setSong: (song: Song) => void;
}) {
  const [advanced, setAdvanced] = useState(false);
  const update = (key: keyof Song, value: unknown) =>
    setSong({ ...song, [key]: value });
  return (
    <>
      <ProcessingReview
        key={`${song.id}:${song.processing?.version ?? "legacy"}`}
        song={song}
        setSong={setSong}
      />
      <div className="form-grid">
        <Field label="Song title">
          <input
            value={song.title}
            onChange={(e) => update("title", e.target.value)}
          />
        </Field>
        <Field label="CCLI song number">
          <input
            value={song.ccli_number ?? ""}
            onChange={(e) => update("ccli_number", e.target.value || null)}
            inputMode="numeric"
          />
        </Field>
        <Field label="Authors (comma separated)">
          <ListInput
            values={song.authors}
            onValues={(values) => update("authors", values)}
          />
        </Field>
        <Field label="Publishers (comma separated)">
          <ListInput
            values={song.publishers}
            onValues={(values) => update("publishers", values)}
          />
        </Field>
        <Field label="Copyright and attribution">
          <textarea
            rows={2}
            value={song.copyright}
            onChange={(e) => update("copyright", e.target.value)}
          />
        </Field>
        <div className="form-grid">
          <Field label="Key">
            <input
              value={song.key ?? ""}
              onChange={(e) => update("key", e.target.value || null)}
            />
          </Field>
          <Field label="BPM">
            <input
              type="number"
              min="1"
              max="400"
              value={song.bpm ?? ""}
              onChange={(e) =>
                update("bpm", e.target.value ? Number(e.target.value) : null)
              }
            />
          </Field>
        </div>
      </div>
      <div className="section-heading">
        <h3>
          Song sections <span className="count">{song.sections.length}</span>
        </h3>
        <button
          onClick={() => {
            let n = 1;
            while (song.sections.some((s) => s.id === `section${n}`)) n++;
            const id = `section${n}`;
            setSong({
              ...song,
              sections: [
                ...song.sections,
                { id, kind: "custom", label: "New section", lines: [] },
              ],
              arrangement: [...song.arrangement, id],
            });
          }}
        >
          + Add section
        </button>
      </div>
      <p className="muted small">
        Each row is a lyric line. Blank rows are compacted. Use structured
        editing for chord positions and stanza boundaries.
      </p>
      <div className="sections">
        {song.sections.map((section, index) => (
          <div className="section-card" key={section.id}>
            <div className="row">
              <span className="section-index">
                {String(index + 1).padStart(2, "0")}
              </span>
              <input
                aria-label={`Label for ${section.id}`}
                value={section.label}
                onChange={(e) =>
                  update(
                    "sections",
                    song.sections.map((s, i) =>
                      i === index ? { ...s, label: e.target.value } : s,
                    ),
                  )
                }
              />
              <code>{section.id}</code>
              <button
                aria-label={`Move ${section.id} up`}
                disabled={!index}
                onClick={() => {
                  const copy = [...song.sections];
                  [copy[index - 1], copy[index]] = [
                    copy[index],
                    copy[index - 1],
                  ];
                  update("sections", copy);
                }}
              >
                ↑
              </button>
              <button
                aria-label={`Remove ${section.id}`}
                onClick={() =>
                  setSong({
                    ...song,
                    sections: song.sections.filter((_, i) => i !== index),
                    arrangement: song.arrangement.filter(
                      (id) => id !== section.id,
                    ),
                  })
                }
              >
                ×
              </button>
            </div>
            <div className="form-grid section-options">
              <Field label={`Role for ${section.id}`}>
                <select
                  value={section.kind}
                  onChange={(e) =>
                    update(
                      "sections",
                      song.sections.map((s, i) =>
                        i === index ? { ...s, kind: e.target.value } : s,
                      ),
                    )
                  }
                >
                  {Array.from(
                    new Set([
                      section.kind,
                      "verse",
                      "chorus",
                      "bridge",
                      "intro",
                      "outro",
                      "turnaround",
                      "instrumental",
                      "interlude",
                      "solo",
                      "tag",
                      "custom",
                    ]),
                  ).map((kind) => (
                    <option key={kind}>{kind}</option>
                  ))}
                </select>
              </Field>
              <Field label={`Content type for ${section.id}`}>
                <select
                  value={section.content_type ?? "lyrical"}
                  onChange={(e) =>
                    update(
                      "sections",
                      song.sections.map((s, i) =>
                        i === index
                          ? { ...s, content_type: e.target.value }
                          : s,
                      ),
                    )
                  }
                >
                  {["lyrical", "instrumental", "mixed", "unknown"].map(
                    (type) => (
                      <option key={type}>{type}</option>
                    ),
                  )}
                </select>
              </Field>
            </div>
            <LyricEditor
              aria-label={`Lyrics for ${section.id}`}
              lines={section.lines}
              onLines={(lines) => {
                update(
                  "sections",
                  song.sections.map((s, i) =>
                    i === index ? { ...s, lines } : s,
                  ),
                );
              }}
            />
            <details className="section-options">
              <summary>
                Musical passages ({section.musical_blocks?.length ?? 0})
              </summary>
              {(section.musical_blocks ?? []).map((block, blockIndex) => (
                <div className="review-line" key={block.id}>
                  <Field label="Musical content">
                    <textarea
                      value={block.text}
                      onChange={(e) =>
                        update(
                          "sections",
                          song.sections.map((s, i) =>
                            i === index
                              ? {
                                  ...s,
                                  musical_blocks: (s.musical_blocks ?? []).map(
                                    (b, j) =>
                                      j === blockIndex
                                        ? { ...b, text: e.target.value }
                                        : b,
                                  ),
                                }
                              : s,
                          ),
                        )
                      }
                    />
                  </Field>
                  <div className="row">
                    <Field label="Passage type">
                      <select
                        value={block.kind}
                        onChange={(e) =>
                          update(
                            "sections",
                            song.sections.map((s, i) =>
                              i === index
                                ? {
                                    ...s,
                                    musical_blocks: (
                                      s.musical_blocks ?? []
                                    ).map((b, j) =>
                                      j === blockIndex
                                        ? { ...b, kind: e.target.value }
                                        : b,
                                    ),
                                  }
                                : s,
                            ),
                          )
                        }
                      >
                        <option>chord_grid</option>
                        <option>direction</option>
                        <option>annotation</option>
                      </select>
                    </Field>
                    <Field label="Before lyric line (0-based)">
                      <input
                        type="number"
                        min="0"
                        max={section.lines.length}
                        value={block.before_line}
                        onChange={(e) =>
                          update(
                            "sections",
                            song.sections.map((s, i) =>
                              i === index
                                ? {
                                    ...s,
                                    musical_blocks: (
                                      s.musical_blocks ?? []
                                    ).map((b, j) =>
                                      j === blockIndex
                                        ? {
                                            ...b,
                                            before_line: Number(e.target.value),
                                          }
                                        : b,
                                    ),
                                  }
                                : s,
                            ),
                          )
                        }
                      />
                    </Field>
                    <button
                      onClick={() =>
                        update(
                          "sections",
                          song.sections.map((s, i) =>
                            i === index
                              ? {
                                  ...s,
                                  musical_blocks: (
                                    s.musical_blocks ?? []
                                  ).filter((_, j) => j !== blockIndex),
                                }
                              : s,
                          ),
                        )
                      }
                    >
                      Remove passage
                    </button>
                  </div>
                </div>
              ))}
              <button
                onClick={() =>
                  update(
                    "sections",
                    song.sections.map((s, i) =>
                      i === index
                        ? {
                            ...s,
                            musical_blocks: [
                              ...(s.musical_blocks ?? []),
                              {
                                id: crypto.randomUUID(),
                                kind: "direction",
                                text: "Instrumental",
                                before_line: s.lines.length,
                                source_ids: [],
                              },
                            ],
                          }
                        : s,
                    ),
                  )
                }
              >
                Add musical passage
              </button>
            </details>
          </div>
        ))}
      </div>
      <Field label="Default arrangement (section IDs separated by commas)">
        <ListInput
          values={song.arrangement}
          onValues={(values) => update("arrangement", values)}
        />
      </Field>
      {song.revision_number > 0 && (
        <ChartDownload song={song} key={song.revision_id} />
      )}
      <details>
        <summary>Original source · preserved</summary>
        <pre className="source">{song.original_text}</pre>
        {song.source_blob_hash && song.revision_number > 0 && (
          <a
            href={`/api/songs/${song.id}/source?revision=${song.revision_id}`}
            download
          >
            Download original document
          </a>
        )}
        <p className="muted small">
          {song.provenance.length} provenance records, including page and
          paragraph locations where available.
        </p>
      </details>
      <details
        open={advanced}
        onToggle={(e) => setAdvanced(e.currentTarget.open)}
      >
        <summary>Structured section editing · chords and identifiers</summary>
        <p className="muted small">
          Apply validated section JSON below, then update the arrangement if
          identifiers changed.
        </p>
        <JsonEditor
          value={song.sections}
          onApply={(value) => update("sections", value)}
        />
      </details>
    </>
  );
}

function ChartDownload({ song }: { song: Song }) {
  const [error, setError] = useState("");
  async function download() {
    setError("");
    try {
      const response = await fetch(
        `/api/songs/${song.id}/chordpro?revision=${song.revision_id}`,
      );
      if (!response.ok) {
        const body = await response.json();
        throw new Error(body.detail ?? "Chart download failed");
      }
      const blob = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = blob;
      const filename = response.headers
        .get("Content-Disposition")
        ?.split("filename*=UTF-8''")[1];
      link.download = filename ? decodeURIComponent(filename) : "song.chordpro";
      link.click();
      window.setTimeout(() => URL.revokeObjectURL(blob), 1000);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    }
  }
  return (
    <div>
      <button onClick={() => void download()}>
        Download saved arrangement as ChordPro
      </button>
      <small> · revision {song.revision_number} · expanded repeats</small>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

function JsonEditor({
  value,
  onApply,
}: {
  value: unknown;
  onApply: (value: unknown) => void;
}) {
  const [text, setText] = useState(JSON.stringify(value, null, 2));
  const [error, setError] = useState("");
  return (
    <>
      <textarea
        aria-label="Section JSON"
        rows={12}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <button
        onClick={() => {
          setText(JSON.stringify(value, null, 2));
          setError("");
        }}
      >
        Reload current sections
      </button>
      <button
        onClick={() => {
          try {
            const v = JSON.parse(text);
            if (
              !Array.isArray(v) ||
              !v.every(
                (s) =>
                  typeof s.id === "string" &&
                  typeof s.label === "string" &&
                  typeof s.kind === "string" &&
                  Array.isArray(s.lines) &&
                  s.lines.every(
                    (l: {
                      text?: unknown;
                      stanza?: unknown;
                      chords?: unknown;
                    }) =>
                      typeof l.text === "string" &&
                      typeof l.stanza === "number" &&
                      Array.isArray(l.chords),
                  ),
              )
            )
              throw new Error(
                "Expected an array of sections with id, label, kind, and lyric lines",
              );
            onApply(v);
            setError("");
          } catch (e) {
            setError(String(e));
          }
        }}
      >
        Apply sections
      </button>
      {error && <p role="alert">{error}</p>}
    </>
  );
}

function ListInput({
  values,
  onValues,
  ...props
}: {
  values: string[];
  onValues: (values: string[]) => void;
} & InputHTMLAttributes<HTMLInputElement>) {
  const [draft, setDraft] = useState(values.join(", "));
  const emitted = useRef(values);
  useEffect(() => {
    if (values !== emitted.current) {
      setDraft(values.join(", "));
      emitted.current = values;
    }
  }, [values]);
  return (
    <input
      {...props}
      value={draft}
      onChange={(e) => {
        setDraft(e.target.value);
        const next = e.target.value
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean);
        emitted.current = next;
        onValues(next);
      }}
    />
  );
}

function lyricText(lines: LyricLine[]): string {
  return lines
    .map((line) => line.text)
    .filter((text) => text.trim())
    .join("\n");
}

function LyricEditor({
  lines,
  onLines,
  ...props
}: {
  lines: LyricLine[];
  onLines: (lines: LyricLine[]) => void;
} & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const [draft, setDraft] = useState(lyricText(lines));
  const emitted = useRef(lines);
  useEffect(() => {
    if (lines !== emitted.current) {
      setDraft(lyricText(lines));
      emitted.current = lines;
    }
  }, [lines]);
  return (
    <textarea
      {...props}
      rows={Math.max(4, draft.split("\n").length + 1)}
      value={draft}
      onBlur={() => setDraft(lyricText(emitted.current))}
      onChange={(e) => {
        setDraft(e.target.value);
        const texts = e.target.value.split("\n").filter((text) => text.trim());
        // Anchor the unchanged prefix and suffix when a row is inserted or removed.
        let prefix = 0;
        while (prefix < texts.length && texts[prefix] === lines[prefix]?.text)
          prefix++;
        let suffix = 0;
        while (
          suffix < Math.min(texts.length, lines.length) - prefix &&
          texts[texts.length - 1 - suffix] ===
            lines[lines.length - 1 - suffix].text
        )
          suffix++;
        const next = texts.map((text, i) => {
          const old =
            i >= texts.length - suffix
              ? lines[i + lines.length - texts.length]
              : i < lines.length - suffix
                ? lines[i]
                : undefined;
          if (old?.text === text) return old;
          return old
            ? { text, stanza: old.stanza, chords: old.chords }
            : {
                text,
                stanza: lines[Math.max(0, prefix - 1)]?.stanza ?? 0,
                chords: [],
              };
        });
        emitted.current = next;
        onLines(next);
      }}
    />
  );
}

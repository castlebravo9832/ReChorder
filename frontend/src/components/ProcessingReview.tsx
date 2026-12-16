import { FileIcon } from "./Icons";
import { useState } from "react";
import { api, post } from "../api";
import type {
  Song,
  Category,
  BlockOverride,
  ProcessingOptions,
  ReviewCandidate,
} from "../types";

const categories: Category[] = [
  "lyrics",
  "heading",
  "chords",
  "direction",
  "title",
  "authors",
  "metadata",
  "copyright",
  "furniture",
  "blank",
  "unknown",
];

export default function ProcessingReview({
  song,
  setSong,
}: {
  song: Song;
  setSong: (song: Song) => void;
}) {
  const report = song.processing;
  const structuredResult =
    !!report?.engine &&
    !["offline-rules", "songselect"].includes(report.engine);
  const [options, setOptions] = useState<ProcessingOptions>(
    report?.options ?? {
      collapse_spaces: true,
      repair_syllables: false,
      join_pdf_wraps: false,
      infer_pdf_stanzas: false,
    },
  );
  const [overrides, setOverrides] = useState<Record<string, BlockOverride>>(
    report?.overrides ?? {},
  );
  const [filter, setFilter] = useState("uncertain");
  const [candidate, setCandidate] = useState<ReviewCandidate | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [candidateBase, setCandidateBase] = useState("");
  async function request(reextract = false) {
    setError("");
    setBusy(true);
    setCandidateBase(JSON.stringify(song));
    try {
      setCandidate(
        await api<ReviewCandidate>(
          reextract ? `/songs/${song.id}/reprocess` : "/import/review",
          post(reextract ? song : { song, options, overrides }),
        ),
      );
    } catch (error) {
      setError(String(error));
    } finally {
      setBusy(false);
    }
  }
  function override(id: string, change: Partial<BlockOverride>) {
    setOverrides({
      ...overrides,
      [id]: { ...overrides[id], accepted: true, ...change },
    });
    setCandidate(null);
  }
  const unresolved =
    report?.lines.filter((row) => row.needs_review && !row.accepted).length ??
    0;
  const rows =
    report?.lines.filter(
      (row) =>
        filter === "all" ||
        (filter === "uncertain"
          ? row.needs_review
          : filter === "changed"
            ? row.changes.length > 0
            : [
                "furniture",
                "copyright",
                "metadata",
                "title",
                "authors",
              ].includes(row.category)),
    ) ?? [];
  return (
    <details className="processing-review" data-review={unresolved > 0}>
      <summary>
        Extraction decisions{" "}
        <span>
          {unresolved === 1
            ? "1 line needs review"
            : unresolved + " lines need review"}
        </span>
      </summary>
      <p className="muted small">
        Original text stays intact. Review classification and cleanup here;
        split or join lyric lines in the section editor below. Reprocessing
        proposes changes and never saves over your revisions.
      </p>
      <fieldset disabled={busy} className="workspace-content">
        {report && (
          <>
            <div className="row">
              <span className="pill">
                {report.engine === "songselect"
                  ? report.version
                  : report.engine === "offline-rules"
                    ? "Document rules"
                    : report.engine === "chordpro"
                      ? "ChordPro"
                      : "Saved extraction"}
              </span>
              <span className="small muted">
                <FileIcon file={report.document.filename || "txt"} />{" "}
                {report.document.filename || "Pasted text"} ·{" "}
                {report.document.encoding ?? "Document text"}
                {report.document.encoding_uncertain
                  ? " (detected; verify)"
                  : ""}
              </span>
            </div>
            {report.document.layout && (
              <p className="small muted">
                PDF rows reconstructed from positioned text. Original fragments
                are retained; compare with the source PDF before saving.
              </p>
            )}
            {!structuredResult && (
              <>
                <div className="checks">
                  {(
                    [
                      "collapse_spaces",
                      "repair_syllables",
                      "join_pdf_wraps",
                      "infer_pdf_stanzas",
                    ] as const
                  ).map((key) => (
                    <label key={key}>
                      <input
                        type="checkbox"
                        checked={options[key]}
                        onChange={(e) => {
                          setOptions({ ...options, [key]: e.target.checked });
                          setCandidate(null);
                        }}
                      />
                      {key === "repair_syllables"
                        ? "Join one-sided syllable gaps"
                        : key === "infer_pdf_stanzas"
                          ? "Use PDF vertical gaps as stanza breaks"
                          : key === "collapse_spaces"
                            ? "Collapse spaces"
                            : "Join PDF wraps"}
                    </label>
                  ))}
                </div>
                <p className="small muted">
                  Review optional syllable joins, PDF wrap joins and inferred
                  stanza breaks before applying them.
                </p>
              </>
            )}
            {report.engine === "chordpro" && (
              <p className="small muted">
                ChordPro syntax was read directly. Edit the chart in the section
                editor below.
              </p>
            )}
            {structuredResult && report.engine !== "chordpro" && (
              <p className="small muted">
                Edit the lyrics and section labels from this saved extraction in
                the section editor below.
              </p>
            )}
            {report.warnings.map((warning, i) => (
              <p className="notice" key={i}>
                {warning}
              </p>
            ))}
            <label className="field">
              <span>Show processing decisions</span>
              <select
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              >
                <option value="uncertain">Uncertain decisions</option>
                <option value="changed">Changed lyric lines</option>
                <option value="excluded">Metadata and excluded text</option>
                <option value="all">All source lines</option>
              </select>
            </label>
            <div className="review-lines">
              {rows.map((row) => {
                const source = report.document.lines.find(
                  (source) => source.id === row.source_id,
                );
                return (
                  <div className="review-line" key={row.id}>
                    <div className="section-heading">
                      <span className="small muted">
                        {source?.page ? `Page ${source.page} · ` : ""}Line{" "}
                        {source?.paragraph ?? row.source_id} ·{" "}
                        {Math.round(row.confidence * 100)}%{" "}
                        {structuredResult && report.engine !== "chordpro"
                          ? "recorded score"
                          : "rule score"}
                        {row.accepted ? " · reviewed" : ""}
                      </span>
                      <select
                        disabled={structuredResult}
                        aria-label={`Classification ${row.id}`}
                        value={overrides[row.id]?.category ?? row.category}
                        onChange={(e) =>
                          override(row.id, {
                            category: e.target.value as Category,
                          })
                        }
                      >
                        {categories.map((category) => (
                          <option key={category}>{category}</option>
                        ))}
                      </select>
                    </div>
                    <div className="review-comparison">
                      <div>
                        <small>
                          {report.document.layout
                            ? "RECONSTRUCTED ROW"
                            : "ORIGINAL"}
                        </small>
                        <pre>{row.original || "(blank)"}</pre>
                      </div>
                      <div>
                        <small>PROPOSED TEXT</small>
                        <pre>{row.text || "(blank)"}</pre>
                      </div>
                    </div>
                    <p className="small muted">
                      {[...row.reasons, ...row.changes].join(" · ") ||
                        "Preserved source text"}
                    </p>
                    {structuredResult && (
                      <button
                        onClick={() =>
                          setSong({
                            ...song,
                            processing: {
                              ...report,
                              lines: report.lines.map((line) =>
                                line.id === row.id
                                  ? { ...line, accepted: true }
                                  : line,
                              ),
                            },
                          })
                        }
                      >
                        Mark reviewed
                      </button>
                    )}
                    {!structuredResult && (
                      <>
                        <label className="field">
                          <span>Edit proposed source line</span>
                          <textarea
                            rows={2}
                            aria-label={`Correction ${row.id}`}
                            value={overrides[row.id]?.text ?? row.original}
                            onChange={(e) =>
                              override(row.id, { text: e.target.value })
                            }
                          />
                        </label>
                        <div className="row">
                          {row.suggestion && (
                            <button
                              onClick={() =>
                                override(row.id, { text: row.suggestion! })
                              }
                            >
                              Use suggested repair
                            </button>
                          )}
                          <button
                            onClick={() => override(row.id, { accepted: true })}
                          >
                            Mark reviewed
                          </button>
                          <button
                            onClick={() => {
                              const next = { ...overrides };
                              delete next[row.id];
                              setOverrides(next);
                              setCandidate(null);
                            }}
                          >
                            Reset decision
                          </button>
                        </div>
                      </>
                    )}
                  </div>
                );
              })}
              {!rows.length && (
                <p className="muted small">
                  No matching decisions. Choose “All source lines” to inspect or
                  restore other content.
                </p>
              )}
            </div>
            {!structuredResult && (
              <button onClick={() => void request()}>
                Preview processing changes
              </button>
            )}
          </>
        )}
        {song.revision_number > 0 && (
          <button onClick={() => void request(true)}>
            Reprocess original for review
          </button>
        )}
        {!report && (
          <p className="notice">
            This song predates the document pipeline. Reprocessing creates a
            candidate for review; existing edits remain saved.
          </p>
        )}
        {candidate && (
          <div className="notice">
            <strong>Candidate only · not saved</strong>
            <p>
              {candidate.manual_edits_detected
                ? "Existing manual edits were detected. Applying replaces the editor sections; compare the changes before accepting."
                : "Compare the proposed changes before applying."}
            </p>
            <pre className="source">
              {candidate.diff ||
                "No lyric or musical-block changes. Processing decisions or metadata may have changed."}
            </pre>
            <div className="review-comparison">
              <div>
                <small>CURRENT TITLE</small>
                <p>{song.title}</p>
              </div>
              <div>
                <small>PROPOSED TITLE</small>
                <p>{candidate.song.title}</p>
              </div>
            </div>
            <button
              className="primary"
              disabled={candidateBase !== JSON.stringify(song)}
              onClick={() => {
                setSong(candidate.song);
                setOptions(candidate.song.processing!.options);
                setOverrides(candidate.song.processing!.overrides);
                setCandidate(null);
              }}
            >
              Apply candidate to editor
            </button>
            {candidateBase !== JSON.stringify(song) && (
              <p className="small">
                The editor changed after this preview. Preview processing again
                to compare your latest edits.
              </p>
            )}
            <button onClick={() => setCandidate(null)}>
              Discard candidate
            </button>
            <p className="small">
              Use the song's Save button afterward to create a revision.
            </p>
          </div>
        )}
      </fieldset>
      {busy && <p role="status">Analyzing source…</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </details>
  );
}

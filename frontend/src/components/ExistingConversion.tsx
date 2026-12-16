import { FileIcon } from "./Icons";
import Modal from "./Modal";

export type ConversionMatch = {
  song_id: string;
  title: string;
  ccli_number: string | null;
  authors: string[];
  revision_id: string;
  revision_number: number;
  similarity: number;
  reasons: string[];
  presentations: {
    id: string;
    title: string;
    slides: number;
    revision_id: string;
    created_at: string;
  }[];
  exports: { id: string; format: string; download_url: string }[];
};
export type MatchChoice =
  | { action: "cancel" | "new" }
  | { action: "reuse"; match: ConversionMatch; presentationId?: string }
  | { action: "arrange" | "override"; match: ConversionMatch };

export default function ExistingConversion({
  matches,
  choose,
}: {
  matches: ConversionMatch[];
  choose: (choice: MatchChoice) => void;
}) {
  return (
    <Modal
      title="Use an existing conversion?"
      onClose={() => choose({ action: "cancel" })}
    >
      <p>
        A saved song may match this document. Check the writers and version
        before choosing.
      </p>
      {matches.map((match) => (
        <section className="section-card" key={match.song_id}>
          <h3>{match.title}</h3>
          <p className="small muted">
            Saved song revision {match.revision_number}
            {match.ccli_number ? ` · CCLI ${match.ccli_number}` : ""}
            {match.authors.length ? ` · ${match.authors.join(", ")}` : ""}
          </p>
          <p>{match.reasons.join(" · ")}</p>
          <p className="small">
            {match.similarity}% lyric-text similarity. This is overlap in word
            sequences, not a probability of identity.
          </p>
          <div className="row">
            {match.presentations.slice(0, 3).map((presentation) => (
              <button
                className="primary"
                key={presentation.id}
                onClick={() =>
                  choose({
                    action: "reuse",
                    match,
                    presentationId: presentation.id,
                  })
                }
              >
                Open saved slides · {presentation.slides} slides ·{" "}
                {new Date(
                  presentation.created_at.endsWith("Z")
                    ? presentation.created_at
                    : presentation.created_at + "Z",
                ).toLocaleDateString()}
              </button>
            ))}
            <button onClick={() => choose({ action: "reuse", match })}>
              Use existing song
            </button>
            <button onClick={() => choose({ action: "arrange", match })}>
              Create new arrangement
            </button>
            <button onClick={() => choose({ action: "override", match })}>
              Override existing song
            </button>
          </div>
          {!!match.exports.length && (
            <details>
              <summary>Download previously converted files</summary>
              <div className="row">
                {match.exports.map((item) => (
                  <a
                    className="download"
                    download
                    key={item.id}
                    href={item.download_url}
                  >
                    <FileIcon file={item.format} /> Download{" "}
                    {item.format.toUpperCase()} · {item.id.slice(0, 6)}
                  </a>
                ))}
              </div>
            </details>
          )}
        </section>
      ))}
      <div className="actions">
        <button onClick={() => choose({ action: "cancel" })}>
          Cancel import
        </button>
        <button onClick={() => choose({ action: "new" })}>
          Process this document instead
        </button>
      </div>
    </Modal>
  );
}

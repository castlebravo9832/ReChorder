import { FileIcon } from "./Icons";
import { useState } from "react";
import Typography from "./Typography";
import { api } from "../api";
import { Field, type Run } from "./shared";
import type { Settings } from "../types";
export default function SettingsView({
  settings,
  setSettings,
  run,
}: {
  settings: Settings;
  setSettings: (s: Settings) => void;
  run: Run;
}) {
  const [draft, setDraft] = useState(settings);
  return (
    <div className="preferences">
      <section className="panel">
        <div className="panel-head">
          <h1>Local preferences</h1>
          <a
            className="download"
            href="/privacy/index.html"
            target="_blank"
            rel="noopener noreferrer"
          >
            Privacy policy ↗
          </a>
        </div>
        <p className="muted">
          Choose the default export format and typography for new arrangements.
        </p>
        <div className="export-format">
          <FileIcon file={draft.default_format} size={26} />
          <Field label="Default export">
            <select
              value={draft.default_format}
              onChange={(e) =>
                setDraft({ ...draft, default_format: e.target.value })
              }
            >
              <option value="txt">TXT · lyric text</option>
              <option value="pptx">PPTX · editable text</option>
              <option value="pdf">PDF · fixed slides</option>
              <option value="pro">PRO · experimental</option>
            </select>
          </Field>
        </div>
        <h3>New arrangement defaults</h3>
        <Typography
          config={draft.generation}
          update={(generation) => setDraft({ ...draft, generation })}
        />
        <button
          className="primary"
          onClick={() =>
            void run(async () => {
              const result = await api<Settings>("/settings", {
                method: "PUT",
                body: JSON.stringify(draft),
              });
              setDraft(result);
              setSettings(result);
            })
          }
        >
          Save settings
        </button>
      </section>
      <div>
        <section className="panel">
          <h3>Library backup</h3>
          <p className="muted">
            Back up songs, immutable revisions, original documents, settings,
            presentation models, and staged exports.
          </p>
          <a className="download" href="/api/backup" download>
            <FileIcon file="zip" />
            Download application backup ↓
          </a>
          <p className="small muted">
            Stop ReChorder before restoring a backup. See the troubleshooting
            guide for relocation details.
          </p>
        </section>
      </div>
    </div>
  );
}

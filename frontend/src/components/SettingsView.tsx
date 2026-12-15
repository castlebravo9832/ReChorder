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
    <div className="import-grid">
      <section className="panel">
        <h2>Local preferences</h2>
        <div className="form-grid">
          <Field label="Default export">
            <select
              value={draft.default_format}
              onChange={(e) =>
                setDraft({ ...draft, default_format: e.target.value })
              }
            >
              <option>txt</option>
              <option>pptx</option>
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
          <h3>Your library is stored here.</h3>
          <p className="muted">
            Back up songs, immutable revisions, original documents, settings,
            presentation models, and staged exports.
          </p>
          <a className="download" href="/api/backup" download>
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

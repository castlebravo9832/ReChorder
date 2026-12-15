import { useEffect, useState } from "react";
import { api, ApiError, post } from "../api";
import Typography from "./Typography";
import ArrangementEditor from "./ArrangementEditor";
import { Field, Empty, type Run } from "./shared";
import {
  defaultConfig,
  type Song,
  type Settings,
  type Config,
  type Presentation,
} from "../types";
export default function Generator({
  dirty,
  song,
  settings,
  run,
  presentation,
  setPresentation,
  draftOrder,
}: {
  dirty: boolean;
  song: Song;
  settings: Settings;
  run: Run;
  presentation: Presentation | null;
  setPresentation: (p: Presentation) => Promise<void>;
  draftOrder?: string[];
}) {
  const [config, setConfig] = useState<Config>(
    presentation?.config ?? {
      ...settings.generation,
      lines_per_slide: 2,
      preserve_stanzas: false,
      avoid_orphans: true,
      theme: {
        ...defaultConfig.theme,
        foreground: settings.generation.theme.foreground,
        background: settings.generation.theme.background,
        transparent_background:
          settings.generation.theme.transparent_background,
        font: settings.generation.theme.font,
        font_size: settings.generation.theme.font_size,
      },
    },
  );
  const [order, setOrder] = useState(
    presentation?.arrangement ?? draftOrder ?? song.arrangement,
  );
  const [selected, setSelected] = useState(0);
  const [format, setFormat] = useState(settings.default_format);
  const [delimiter, setDelimiter] = useState("\\n\\n");
  const [txtLabels, setTxtLabels] = useState(true);
  const [exported, setExported] = useState<{
    download_url: string;
    path: string;
  } | null>(null);
  const [breaks, setBreaks] = useState(JSON.stringify(config.manual_breaks));
  const [preview, setPreview] = useState<{
    request: string;
    result?: Presentation;
    error?: string;
  }>();
  let request: string | undefined;
  try {
    request = JSON.stringify({
      config: { ...config, manual_breaks: JSON.parse(breaks) },
      arrangement: order,
      expected_revision: song.revision_id,
    });
  } catch {
    // An incomplete manual-break edit will be ready to preview once it is valid JSON.
  }
  const savedRequest =
    presentation &&
    JSON.stringify({
      config: presentation.config,
      arrangement: presentation.arrangement,
      expected_revision: song.revision_id,
    });
  const matchesSaved = request === savedRequest;
  const draft = preview?.request === request ? preview : undefined;
  const shown = matchesSaved ? presentation : draft?.result;
  // Keep the previous frame visible during a slider drag. Save and export
  // still require a response for the exact current request.
  const pending = !dirty && request !== undefined && !matchesSaved && !draft;
  const slides =
    (shown ?? (pending ? (preview?.result ?? presentation) : null))?.slides ??
    [];
  const activeIndex = Math.min(Math.max(0, slides.length - 1), selected);
  const slide = slides[activeIndex];
  const colors = pending ? config.theme : slide?.theme;

  useEffect(() => {
    if (dirty || matchesSaved || request === undefined) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const result = await api<Presentation>(
          `/songs/${song.id}/presentation-preview`,
          {
            method: "POST",
            body: request,
            signal: controller.signal,
          },
        );
        if (!controller.signal.aborted) setPreview({ request, result });
      } catch (error) {
        if (!controller.signal.aborted) {
          setPreview({
            request,
            error:
              error instanceof ApiError && error.status === 405
                ? "This local server cannot generate slide previews. Restart ReChorder, then reload this page."
                : error instanceof Error
                  ? error.message
                  : String(error),
          });
        }
      }
    }, 80);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [dirty, matchesSaved, request, song.id]);
  const change = (key: keyof Config, value: unknown) => {
    setConfig({ ...config, [key]: value });
  };
  return (
    <div className="generator-grid">
      <section className="panel arrangement-panel">
        {dirty && (
          <p className="notice">
            Song edits are unsaved. Return to Song editor and save the revision
            before generating.
          </p>
        )}
        <ArrangementEditor
          changes={shown?.ending_changes ?? []}
          sections={song.sections}
          order={order}
          setOrder={setOrder}
          endings={config.transition_endings ?? []}
          setEndings={(endings) => change("transition_endings", endings)}
        />
      </section>
      <section className="panel">
        <div className="eyebrow">03 / SLIDE STYLE</div>
        <Typography config={config} update={setConfig} />
        <div className="checks">
          {(
            [
              "title_slide",
              "copyright_slide",
              "section_labels",
              "remove_punctuation",
              "remove_parentheticals",
              "expand_contractions",
              "include_chords",
              "include_non_lyrical",
            ] as const
          ).map((key) => (
            <label key={key}>
              <input
                type="checkbox"
                checked={config[key]}
                onChange={(e) => change(key, e.target.checked)}
              />
              {key === "include_non_lyrical"
                ? "Include non-lyrical sections"
                : key === "expand_contractions"
                  ? "Expand musical contractions"
                  : key.replaceAll("_", " ")}
            </label>
          ))}
        </div>
        <details>
          <summary>Manual slide breaks</summary>
          <p className="muted small">
            JSON maps section IDs to zero-based line indices. Example:{" "}
            {`{"verse1":[2,5]}`} breaks before lines 3 and 6.
          </p>
          <textarea
            aria-label="Manual slide breaks"
            value={breaks}
            onChange={(e) => setBreaks(e.target.value)}
            rows={3}
          />
        </details>
        <button
          className="primary full"
          disabled={dirty || !request || (!matchesSaved && !draft?.result)}
          onClick={() =>
            void run(async () => {
              const result = await api<Presentation>(
                `/songs/${song.id}/generate`,
                { method: "POST", body: request },
              );
              await setPresentation(result);
              setSelected(0);
              setExported(null);
            })
          }
        >
          Save arrangement →
        </button>
        <p className="muted small">
          Preview uses saved song revision {song.revision_number}. Saving adds
          an arrangement to the library.
        </p>
      </section>
      <div>
        <section className="panel preview-panel">
          <div className="section-heading">
            <div>
              <div className="eyebrow">SLIDE PREVIEW</div>
              <h3>{shown?.title ?? song.title}</h3>
            </div>
            <span className="pill">{pending ? "Updating…" : "16:9"}</span>
          </div>
          {slide ? (
            <>
              <div
                className="slide"
                data-clear={colors?.transparent_background}
                style={{
                  background: colors?.transparent_background
                    ? undefined
                    : colors?.background,
                  color: colors?.foreground,
                  fontFamily: pending ? config.theme.font : slide.theme.font,
                  textAlign: slide.theme.alignment,
                  padding: `0 ${slide.theme.margin * 100}%`,
                }}
              >
                <div className="slide-label">{slide.label}</div>
                <div
                  style={{
                    fontSize: `${((pending ? config.theme.font_size : slide.theme.font_size) / (960 * (1 - 2 * slide.theme.margin))) * 100}cqw`,
                  }}
                >
                  {slide.lines.map((line, i) => (
                    <div key={i}>{line}</div>
                  ))}
                </div>
              </div>
              <div className="row preview-nav">
                <button
                  disabled={activeIndex <= 0}
                  onClick={() => setSelected(activeIndex - 1)}
                >
                  ←
                </button>
                <span>
                  {activeIndex + 1} / {slides.length} · {slide.section_id} ·
                  occurrence {slide.occurrence}
                </span>
                <button
                  disabled={activeIndex >= slides.length - 1}
                  onClick={() => setSelected(activeIndex + 1)}
                >
                  →
                </button>
              </div>
              <div className="thumbnails">
                {slides.map((s, i) => (
                  <button
                    className={activeIndex === i ? "selected" : ""}
                    onClick={() => setSelected(i)}
                    key={s.id}
                  >
                    <span>{i + 1}</span>
                    {s.lines[0]}
                  </button>
                ))}
              </div>
            </>
          ) : (
            <Empty>
              {dirty
                ? "Save song edits to refresh the preview."
                : !request
                  ? "Enter valid JSON for manual slide breaks."
                  : (draft?.error ?? "Updating preview…")}
            </Empty>
          )}
        </section>
        <section className="panel">
          <div className="eyebrow">04 / EXPORT</div>
          <h3>Ready for the booth</h3>
          <div className="form-grid">
            <Field label="File format">
              <select
                value={format}
                onChange={(e) => {
                  setExported(null);
                  setFormat(e.target.value);
                }}
              >
                <option value="txt">TXT · lyric text</option>
                <option value="pdf">PDF · fixed slides</option>
                <option value="pptx">PPTX · editable text</option>
                <option value="pro">PRO · ProPresenter (experimental)</option>
              </select>
            </Field>
          </div>
          {format === "pdf" && (
            <p className="muted small">
              One page per slide. Import under Slides in WorshipTools Presenter
              on Mac.
              {config.theme.transparent_background &&
                " Clear slides use a contrasting black or white background in PDF."}
            </p>
          )}
          {format === "pro" && (
            <p className="muted small">
              Experimental native file. Test in a separate ProPresenter library
              and check the text, sizes and groups before use.
            </p>
          )}
          {format === "pptx" && config.theme.transparent_background && (
            <p className="muted small">
              PPTX uses no fill. Some viewers show a white background. Check
              text contrast after import.
            </p>
          )}
          {format === "txt" && (
            <>
              <Field label="Slide delimiter (use \\n for newline)">
                <input
                  value={delimiter}
                  onChange={(e) => setDelimiter(e.target.value)}
                />
              </Field>
              <label>
                <input
                  type="checkbox"
                  checked={txtLabels}
                  onChange={(e) => setTxtLabels(e.target.checked)}
                />
                Include TXT section headings
              </label>
            </>
          )}
          <button
            disabled={!presentation || !matchesSaved}
            className="primary"
            onClick={() =>
              void run(async () =>
                setExported(
                  await api(
                    `/presentations/${presentation!.id}/export`,
                    post({
                      format,
                      delimiter: delimiter.replaceAll("\\n", "\n"),
                      include_section_labels: txtLabels,
                    }),
                  ),
                ),
              )
            }
          >
            Export {format.toUpperCase()} ↓
          </button>
          {exported && matchesSaved && (
            <div className="export-result">
              <a className="download" href={exported.download_url} download>
                {format === "pro"
                  ? "Download experimental .pro ↓"
                  : "Download verified file ↓"}
              </a>
              <p className="small muted">Saved to {exported.path}</p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}

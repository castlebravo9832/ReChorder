import { FileIcon } from "./Icons";
import { useEffect, useRef, useState } from "react";
import { api, ApiError, post, request as fetchResponse } from "../api";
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
  draftOrder,
  ...storage
}: {
  dirty: boolean;
  song: Song;
  settings: Settings;
  run: Run;
  presentation: Presentation | null;
  draftOrder?: string[];
} & (
  | { web: true }
  | {
      web?: false;
      onExport: () => Promise<void>;
      setPresentation: (p: Presentation) => Promise<void>;
    }
)) {
  const web = storage.web;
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
  const stripRef = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState(0);
  const [format, setFormat] = useState(settings.default_format);
  const [delimiter, setDelimiter] = useState("\\n\\n");
  const [txtLabels, setTxtLabels] = useState(true);
  const [preview, setPreview] = useState<{
    request: string;
    result?: Presentation;
    error?: string;
  }>();
  const request = JSON.stringify({
    config,
    arrangement: order,
    ...(web
      ? {
          song: {
            ...song,
            processing: undefined,
            original_text: undefined,
            provenance: undefined,
          },
        }
      : { expected_revision: song.revision_id }),
  });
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
  const pending = !dirty && !matchesSaved && !draft;
  const slides =
    (shown ?? (pending ? (preview?.result ?? presentation) : null))?.slides ??
    [];
  const activeIndex = Math.min(Math.max(0, slides.length - 1), selected);
  const slide = slides[activeIndex];
  const colors = pending ? config.theme : slide?.theme;

  useEffect(() => {
    const strip = stripRef.current;
    const button = strip?.querySelector<HTMLElement>(".selected");
    if (strip && button)
      strip.scrollLeft =
        button.offsetLeft - (strip.clientWidth - button.clientWidth) / 2;
  }, [activeIndex, slides.length]);
  useEffect(() => {
    if (dirty || matchesSaved) return;
    const controller = new AbortController();
    const timer = window.setTimeout(
      async () => {
        try {
          const result = await api<Presentation>(
            web ? "/preview" : `/songs/${song.id}/presentation-preview`,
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
                !web && error instanceof ApiError && error.status === 405
                  ? "This local server cannot generate slide previews. Restart ReChorder, then reload this page."
                  : error instanceof Error
                    ? error.message
                    : String(error),
            });
          }
        }
      },
      web ? 250 : 80,
    );
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [dirty, matchesSaved, request, song.id, web]);
  const change = (key: keyof Config, value: unknown) => {
    setConfig({ ...config, [key]: value });
  };
  return (
    <div className="generator-grid">
      <div className="inspector">
        <section className="panel arrangement-panel">
          {dirty && (
            <p className="notice">
              Song edits are unsaved. Return to Song editor and save the
              revision before generating.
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
        <section className="panel style-panel">
          <div className="panel-head">
            <h2>Slide style</h2>
            <span>Typography &amp; rules</span>
          </div>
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
                    : key[0].toUpperCase() + key.slice(1).replaceAll("_", " ")}
              </label>
            ))}
          </div>
          {!storage.web && (
            <>
              <button
                className="primary full"
                disabled={dirty || (!matchesSaved && !draft?.result)}
                onClick={() =>
                  void run(async () => {
                    const result = await api<Presentation>(
                      `/songs/${song.id}/generate`,
                      { method: "POST", body: request },
                    );
                    await storage.setPresentation(result);
                    setSelected(0);
                  })
                }
              >
                Save Lyric Slides
              </button>
              <p className="muted small">
                {matchesSaved
                  ? "Slides saved. Export below."
                  : "Save a new arrangement to enable export."}
              </p>
            </>
          )}
        </section>

        <section className="panel export-panel">
          <div className="panel-head">
            <h2>Export</h2>
            <span>Direct download</span>
          </div>
          <div className="export-format">
            <FileIcon file={format} size={25} />
            <Field label="File format">
              <select
                value={format}
                onChange={(e) => {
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
            disabled={web ? !shown || dirty : !presentation || !matchesSaved}
            className="primary full"
            onClick={() =>
              void run(async () => {
                const options = {
                  format,
                  delimiter: delimiter.replaceAll("\\n", "\n"),
                  include_section_labels: txtLabels,
                };
                const link = document.createElement("a");
                if (storage.web) {
                  if (!shown || dirty) return;
                  const response = await fetchResponse(
                    "/export",
                    post({ ...JSON.parse(request), ...options }),
                  );
                  const url = URL.createObjectURL(await response.blob());
                  link.href = url;
                  link.download =
                    (song.title
                      .replace(/[^\p{L}\p{N} _-]/gu, "_")
                      .slice(0, 80) || "slides") +
                    "." +
                    format;
                  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
                } else {
                  if (!presentation || !matchesSaved) return;
                  const file = await api<{
                    download_url: string;
                    filename: string;
                  }>(`/presentations/${presentation.id}/export`, post(options));
                  link.href = file.download_url;
                  link.download = file.filename;
                }
                document.body.appendChild(link);
                link.click();
                link.remove();
                if (!storage.web) await storage.onExport();
              })
            }
          >
            <FileIcon file={format} />
            Export {format.toUpperCase()} ↓
          </button>
        </section>
      </div>
      <section className="preview-panel">
        <div className="stage">
          <div className="section-heading">
            <div>
              <h2>Slide preview</h2>
              <span>{shown?.title ?? song.title}</span>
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
                  ← Prev
                </button>
                <span>
                  {activeIndex + 1} / {slides.length} · {slide.section_id} ·
                  occurrence {slide.occurrence}
                </span>
                <button
                  disabled={activeIndex >= slides.length - 1}
                  onClick={() => setSelected(activeIndex + 1)}
                >
                  Next →
                </button>
              </div>
            </>
          ) : (
            <Empty>
              {dirty
                ? "Save song edits to refresh the preview."
                : (draft?.error ?? "Updating preview…")}
            </Empty>
          )}
        </div>
        {!!slides.length && (
          <div className="panel strip">
            <h3>Slide strip ({slides.length})</h3>
            <div className="thumbnails" ref={stripRef}>
              {slides.map((s, i) => (
                <button
                  key={s.id}
                  aria-current={activeIndex === i ? "true" : undefined}
                  className={activeIndex === i ? "selected" : ""}
                  onClick={() => setSelected(i)}
                >
                  <span>
                    {String(i + 1).padStart(2, "0")} ·{" "}
                    {song.sections.find(
                      (section) => section.id === s.section_id,
                    )?.label ?? s.section_id}
                  </span>
                  <strong>{s.lines[0]}</strong>
                </button>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

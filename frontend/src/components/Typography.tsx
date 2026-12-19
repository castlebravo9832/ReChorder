import { useEffect, useId, useRef, useState } from "react";
import { api } from "../api";
import type { Config } from "../types";
import { Field } from "./shared";

export default function Typography({
  config,
  update,
}: {
  config: Config;
  update: (next: Config) => void;
}) {
  const [fonts, setFonts] = useState<Record<string, boolean>>({});
  const [unavailable, setUnavailable] = useState(false);
  const [input, setInput] = useState<string>();
  const { theme } = config;
  const slider = useId();
  const bg = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    function outside(e: Event) {
      if (bg.current && !bg.current.contains(e.target as Node))
        bg.current.open = false;
    }
    document.addEventListener("pointerdown", outside);
    document.addEventListener("focusin", outside);
    return () => {
      document.removeEventListener("pointerdown", outside);
      document.removeEventListener("focusin", outside);
    };
  }, []);
  useEffect(() => {
    api<Record<string, boolean>>("/presentation-fonts")
      .then(setFonts)
      .catch(() => setUnavailable(true));
  }, []);
  const families = Object.keys(fonts);
  if (!families.includes(theme.font)) families.unshift(theme.font);

  function resize(size: number) {
    if (Number.isInteger(size) && size >= 12 && size <= 80)
      update({ ...config, theme: { ...theme, font_size: size } });
  }

  return (
    <>
      <div className="form-grid">
        <Field label="Font">
          <select
            value={theme.font}
            onChange={(e) =>
              update({ ...config, theme: { ...theme, font: e.target.value } })
            }
          >
            {families.map((font) => (
              <option key={font} style={{ fontFamily: font }}>
                {font}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Capitalization">
          <select
            value={config.capitalization}
            onChange={(e) =>
              update({ ...config, capitalization: e.target.value })
            }
          >
            <option value="preserve">As written</option>
            <option value="upper">ALL CAPS</option>
            <option value="lower">lowercase</option>
            <option value="sentence">Sentence</option>
          </select>
        </Field>
      </div>
      <div className="type-size">
        <label htmlFor={slider}>Size</label>
        <input
          id={slider}
          type="range"
          min={12}
          max={80}
          value={theme.font_size}
          onChange={(e) => resize(e.target.valueAsNumber)}
        />
        <input
          aria-label="Font size in points"
          type="number"
          min={12}
          max={80}
          value={input ?? theme.font_size}
          onChange={(e) => {
            setInput(e.target.value);
            resize(e.target.valueAsNumber);
          }}
          onBlur={() => setInput(undefined)}
          onKeyDown={(e) => {
            if (e.key === "Enter") e.currentTarget.blur();
          }}
        />
        pt
      </div>
      <div className="slide-colors">
        <label>
          Text
          <input
            type="color"
            aria-label="Text color"
            value={theme.foreground}
            onChange={(e) =>
              update({
                ...config,
                theme: { ...theme, foreground: e.target.value },
              })
            }
          />
        </label>
        <details
          className="bg-picker"
          ref={bg}
          onKeyDown={(e) => {
            if (e.key === "Escape") {
              e.currentTarget.open = false;
              e.currentTarget.querySelector("summary")?.focus();
            }
          }}
        >
          <summary>
            <span
              className="swatch"
              data-clear={theme.transparent_background}
              style={{ backgroundColor: theme.background }}
            />
            Bg{" "}
            <code>
              {theme.transparent_background
                ? "Clear"
                : theme.background.toUpperCase()}
            </code>
          </summary>
          <div className="popover">
            <label>
              Background
              <input
                type="color"
                value={theme.background}
                disabled={theme.transparent_background}
                onChange={(e) =>
                  update({
                    ...config,
                    theme: { ...theme, background: e.target.value },
                  })
                }
              />
            </label>
            <label>
              <input
                type="checkbox"
                checked={theme.transparent_background}
                onChange={(e) =>
                  update({
                    ...config,
                    theme: {
                      ...theme,
                      transparent_background: e.target.checked,
                    },
                  })
                }
              />
              Clear background
            </label>
          </div>
        </details>
      </div>
      {unavailable && (
        <p role="alert" className="muted small">
          Cannot load font choices. Restart ReChorder and reload this page.
        </p>
      )}
      {fonts[theme.font] === false && (
        <p className="muted small">
          The exact font is unavailable for layout. Line breaks and PDF text may
          differ. Check that {theme.font} is installed on the presentation
          computer.
        </p>
      )}
    </>
  );
}

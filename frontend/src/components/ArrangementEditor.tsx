import { useEffect, useRef, useState, type DragEvent } from "react";
import type { EndingChange, Section, TransitionEnding } from "../types";

type Drag = { sectionId: string; from?: number };

export default function ArrangementEditor({
  changes,
  sections,
  order,
  setOrder,
  endings,
  setEndings,
}: {
  changes: EndingChange[];
  sections: Section[];
  order: string[];
  setOrder: (order: string[]) => void;
  endings: TransitionEnding[];
  setEndings: (endings: TransitionEnding[]) => void;
}) {
  const [drag, setDrag] = useState<Drag | null>(null);
  const [over, setOver] = useState<number | null>(null);
  const list = useRef<HTMLOListElement>(null);
  const [card, setCard] = useState<{
    index: number;
    pinned: boolean;
    left: number;
    top: number;
  } | null>(null);
  const byVisit = new Map(
    changes.map((change) => [change.visit_index, change]),
  );
  useEffect(() => {
    function close() {
      setCard(null);
    }
    function outside(event: PointerEvent) {
      if (!list.current?.contains(event.target as Node)) close();
    }
    document.addEventListener("pointerdown", outside);
    window.addEventListener("resize", close);
    return () => {
      document.removeEventListener("pointerdown", outside);
      window.removeEventListener("resize", close);
    };
  }, []);

  function showCard(index: number, button: HTMLButtonElement, pinned: boolean) {
    setCard({
      index,
      pinned,
      left: button.offsetLeft,
      top: button.offsetTop + button.offsetHeight,
    });
  }

  const byId = new Map(sections.map((section) => [section.id, section]));
  const seen = new Map<string, string>();
  const canonical = new Map<string, string>();
  const variants = new Map<string, string[]>();
  const palette = sections.filter((section) => {
    // Keep distinct labels and visible lyric variants available. Existing
    // visits retain the original IDs, including chart-specific chords and cues.
    const signature = JSON.stringify([
      section.kind,
      section.label.trim().toLowerCase(),
      section.lines.map((line) => line.text.trim().replaceAll(/\s+/g, " ")),
      section.lines.length
        ? []
        : section.musical_blocks?.map((block) => block.text),
    ]);
    const duplicate = seen.get(signature);
    if (duplicate) {
      canonical.set(section.id, duplicate);
      return false;
    }
    seen.set(signature, section.id);
    const ids = variants.get(section.label) ?? [];
    ids.push(section.id);
    variants.set(section.label, ids);
    return true;
  });

  function move(item: Drag, before: number) {
    setCard(null);
    const next = [...order];
    if (item.from !== undefined) next.splice(item.from, 1);
    const index =
      item.from !== undefined && item.from < before ? before - 1 : before;
    next.splice(index, 0, item.sectionId);
    setOrder(next);
  }

  function start(event: DragEvent, item: Drag) {
    event.dataTransfer.effectAllowed =
      item.from === undefined ? "copy" : "move";
    event.dataTransfer.setData("text/plain", item.sectionId);
    setCard(null);
    setDrag(item);
  }

  function clearDrag() {
    setDrag(null);
    setOver(null);
  }

  function dropTarget(index: number) {
    function slot(event: DragEvent) {
      const box = event.currentTarget.getBoundingClientRect();
      return index < order.length && event.clientX > box.left + box.width / 2
        ? index + 1
        : index;
    }
    return {
      onDragOver(event: DragEvent) {
        if (!drag) return;
        event.preventDefault();
        event.stopPropagation();
        event.dataTransfer.dropEffect =
          drag.from === undefined ? "copy" : "move";
        setOver(slot(event));
      },
      onDrop(event: DragEvent) {
        if (!drag) return;
        event.preventDefault();
        event.stopPropagation();
        move(drag, slot(event));
        clearDrag();
      },
    };
  }

  const labels = new Map<string, string>();
  for (const [label, ids] of variants) {
    ids.forEach((id, index) =>
      labels.set(id, ids.length > 1 ? `${label} · ${index + 1}` : label),
    );
  }
  for (const [duplicate, original] of canonical)
    labels.set(duplicate, labels.get(original)!);

  return (
    <div className="arrangement-editor">
      <div className="arrangement-row">
        <div className="panel-head">
          <h2>Arrangement</h2>
          <span>Drag or click</span>
        </div>
        <ol
          ref={list}
          aria-label="Arrangement"
          className="arrangement-order"
          {...dropTarget(order.length)}
          onKeyDown={(e) => {
            if (e.key === "Escape" && card) {
              list.current
                ?.querySelectorAll<HTMLButtonElement>(".arrangement-visit")
                [card.index]?.focus();
              setCard(null);
            }
          }}
          onBlur={(e) => {
            if (!e.currentTarget.contains(e.relatedTarget)) setCard(null);
          }}
        >
          {order.map((sectionId, index) => {
            const section = byId.get(sectionId);
            const after = order[index + 1];
            const label = labels.get(sectionId) ?? section?.label ?? sectionId;
            const destination =
              labels.get(after) ?? byId.get(after)?.label ?? after;
            const matches = (ending: TransitionEnding) =>
              ending.section_id === sectionId &&
              ending.next_section_id === after;
            const ending = endings.find(matches);
            const change = byVisit.get(index);
            const active = card?.index === index;
            const changed = Boolean(change || ending);
            return (
              <li
                key={`${sectionId}:${index}`}
                className={
                  over === index ? "arrangement-drop-active" : undefined
                }
                {...dropTarget(index)}
                onMouseLeave={() => {
                  if (active && !card.pinned) setCard(null);
                }}
              >
                <button
                  type="button"
                  className="section-chip arrangement-visit"
                  data-kind={section?.kind}
                  draggable
                  aria-expanded={active}
                  aria-label={
                    changed
                      ? `${label}, changed ending before ${destination}`
                      : label
                  }
                  aria-describedby={
                    active && changed ? "ending-description" : undefined
                  }
                  onDragStart={(event) =>
                    start(event, { sectionId, from: index })
                  }
                  onDragEnd={clearDrag}
                  onMouseEnter={(e) => {
                    if (changed && !drag && !card?.pinned)
                      showCard(index, e.currentTarget, false);
                  }}
                  onFocus={(e) => {
                    if (changed && e.currentTarget.matches(":focus-visible"))
                      showCard(index, e.currentTarget, false);
                  }}
                  onClick={(e) => {
                    if (active && card.pinned) setCard(null);
                    else showCard(index, e.currentTarget, true);
                  }}
                >
                  {label}
                  {changed && (
                    <span className="change-info" aria-hidden="true">
                      i
                    </span>
                  )}
                </button>
                {active && (
                  <div
                    className="visit-card"
                    style={{
                      left: `min(${card.left}px, max(0px, 100% - 19rem))`,
                      top: card.top,
                    }}
                  >
                    {changed && (
                      <div id="ending-description">
                        <strong>
                          {ending || change?.source === "manual"
                            ? "Custom"
                            : "Chart"}{" "}
                          ending before {destination}
                        </strong>
                        <div className="ending-text">
                          {change
                            ? change.lines.join("\n") ||
                              "Hidden by text cleanup"
                            : ending?.last_line}
                        </div>
                      </div>
                    )}
                    {card.pinned && (
                      <>
                        <div className="visit-actions">
                          <button
                            type="button"
                            disabled={!index}
                            aria-label={`Move ${label} earlier`}
                            onClick={() =>
                              move({ sectionId, from: index }, index - 1)
                            }
                          >
                            ←
                          </button>
                          <button
                            type="button"
                            disabled={index === order.length - 1}
                            aria-label={`Move ${label} later`}
                            onClick={() =>
                              move({ sectionId, from: index }, index + 2)
                            }
                          >
                            →
                          </button>
                          <button
                            type="button"
                            aria-label={`Remove ${label}`}
                            onClick={() => {
                              setCard(null);
                              setOrder(order.filter((_, i) => i !== index));
                            }}
                          >
                            Remove
                          </button>
                          <button type="button" onClick={() => setCard(null)}>
                            Done
                          </button>
                        </div>
                        {after && Boolean(section?.lines.length) && (
                          <label className="field">
                            <span>Last line before {destination}</span>
                            <input
                              placeholder="Use chart ending"
                              maxLength={1000}
                              value={ending?.last_line ?? ""}
                              onChange={(event) => {
                                const last_line = event.target.value;
                                setEndings([
                                  ...endings.filter((item) => !matches(item)),
                                  ...(last_line
                                    ? [
                                        {
                                          section_id: sectionId,
                                          next_section_id: after,
                                          last_line,
                                        },
                                      ]
                                    : []),
                                ]);
                              }}
                            />
                          </label>
                        )}
                      </>
                    )}
                  </div>
                )}
              </li>
            );
          })}
          <li
            aria-hidden="true"
            className={`arrangement-drop-end ${over === order.length ? "arrangement-drop-active" : ""}`}
          >
            {order.length === 0 && "Add a section below or drop it here"}
          </li>
        </ol>
      </div>
      <div className="arrangement-row">
        <h3>Add section to arrangement</h3>
        <div
          className="section-palette"
          role="group"
          aria-label="Song sections"
        >
          {palette.map((section) => (
            <button
              type="button"
              key={section.id}
              className="section-chip"
              data-kind={section.kind}
              aria-label={`Add ${labels.get(section.id)}`}
              title={section.lines[0]?.text ?? section.label}
              draggable
              onDragStart={(event) => start(event, { sectionId: section.id })}
              onDragEnd={clearDrag}
              onClick={() => move({ sectionId: section.id }, order.length)}
            >
              + {labels.get(section.id)}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

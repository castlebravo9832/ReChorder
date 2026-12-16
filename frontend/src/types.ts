export type Chord = { symbol: string; column: number };
export type LyricLine = {
  text: string;
  chords: Chord[];
  stanza: number;
  source_ids?: string[];
  source_columns?: number[];
};
export type Category =
  | "blank"
  | "title"
  | "authors"
  | "metadata"
  | "copyright"
  | "heading"
  | "lyrics"
  | "chords"
  | "direction"
  | "furniture"
  | "unknown";
export type BlockOverride = {
  category?: Category;
  text?: string;
  accepted: boolean;
};
export type ProcessingOptions = {
  collapse_spaces: boolean;
  repair_syllables: boolean;
  join_pdf_wraps: boolean;
  infer_pdf_stanzas: boolean;
};
export type SourceLine = {
  id: string;
  text: string;
  page: number | null;
  paragraph: number | null;
  bbox: number[] | null;
  region?: string | null;
};
export type ProcessingReport = {
  version: string;
  engine: string;
  options: ProcessingOptions;
  overrides: Record<string, BlockOverride>;
  document: {
    filename: string;
    encoding: string | null;
    encoding_uncertain: boolean;
    source_type: string;
    lines: SourceLine[];
    layout?: {
      version: string;
      route: string;
      source_lines: SourceLine[];
      links: {
        line_id: string;
        start: number;
        end: number;
        source_id: string;
        source_start: number;
        source_end: number;
      }[];
      warnings: string[];
    } | null;
  };
  lines: {
    id: string;
    source_id: string;
    original: string;
    text: string;
    category: Category;
    confidence: number;
    needs_review: boolean;
    accepted: boolean;
    reasons: string[];
    changes: string[];
    suggestion: string | null;
  }[];
  warnings: string[];
};
export type ReviewCandidate = {
  song: Song;
  diff: string;
  manual_edits_detected: boolean;
  saved: boolean;
};
export type Section = {
  id: string;
  kind: string;
  label: string;
  lines: LyricLine[];
  content_type?: "lyrical" | "instrumental" | "mixed" | "unknown";
  musical_blocks?: {
    id: string;
    kind: "chord_grid" | "direction" | "annotation";
    text: string;
    before_line: number;
    source_ids: string[];
  }[];
};
export type Song = {
  id: string;
  revision_id: string;
  revision_number: number;
  content_hash: string;
  title: string;
  alternate_titles: string[];
  ccli_number: string | null;
  authors: string[];
  publishers: string[];
  copyright: string;
  licensing: Record<string, string>;
  provenance: {
    source_type: string;
    source: string;
    page: number | null;
    paragraph: number | null;
    text: string;
  }[];
  original_text: string;
  source_blob_hash: string | null;
  processing?: ProcessingReport | null;
  sections: Section[];
  arrangement: string[];
  key: string | null;
  bpm: number | null;
  time_signature: string | null;
};
export type Theme = {
  name: string;
  font: string;
  font_size: number;
  foreground: string;
  background: string;
  transparent_background: boolean;
  margin: number;
  alignment: "left" | "center" | "right";
};
export type TransitionEnding = {
  section_id: string;
  next_section_id: string;
  last_line: string;
};
export type Config = {
  lines_per_slide: number;
  preserve_stanzas: boolean;
  avoid_orphans: boolean;
  title_slide: boolean;
  copyright_slide: boolean;
  section_labels: boolean;
  remove_punctuation: boolean;
  remove_parentheticals: boolean;
  expand_contractions: boolean;
  capitalization: string;
  include_chords: boolean;
  include_non_lyrical: boolean;
  theme: Theme;
  manual_breaks: Record<string, number[]>;
  transition_endings: TransitionEnding[];
};
export type EndingChange = {
  visit_index: number;
  source: "chart" | "manual";
  lines: string[];
};
export type Presentation = {
  ending_changes?: EndingChange[];
  id: string;
  title: string;
  song_id: string;
  revision_id: string;
  slides: {
    id: string;
    lines: string[];
    label: string;
    section_id: string;
    occurrence: number;
    theme: Theme;
  }[];
  config: Config;
  arrangement: string[];
};
export type Settings = {
  default_format: string;
  generation: Config;
};
export type SongSummary = {
  id: string;
  title: string;
  ccli_number: string | null;
  authors: string[];
  revision_number: number;
  updated_at: string;
};
export type History = {
  imports: {
    id: string;
    song_id: string;
    source: string;
    duplicate: boolean;
    created_at: string;
  }[];
  exports: {
    id: string;
    format: string;
    output_path: string;
    created_at: string;
  }[];
};
export type Preview = {
  song: Song;
  extraction: { text: string; warnings: string[] };
};
export const defaultConfig: Config = {
  lines_per_slide: 2,
  preserve_stanzas: false,
  avoid_orphans: true,
  title_slide: false,
  copyright_slide: true,
  section_labels: false,
  remove_punctuation: false,
  remove_parentheticals: false,
  expand_contractions: false,
  capitalization: "preserve",
  include_chords: false,
  include_non_lyrical: false,
  manual_breaks: {},
  transition_endings: [],
  theme: {
    name: "Midnight",
    font: "Arial",
    font_size: 36,
    foreground: "#FFFFFF",
    background: "#111827",
    transparent_background: false,
    margin: 0.08,
    alignment: "center",
  },
};

export type LibraryLayout = {
  version: number;
  folders: string[];
  assignments: Record<string, string>;
  hide_reimport_tip: boolean;
};

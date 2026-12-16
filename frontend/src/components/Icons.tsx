const shapes = {
  chevron: "M6 9l6 6 6-6",
  right: "M9 6l6 6-6 6",
  menu: "M3 5h18M3 12h18M3 19h18",
  close: "M5 5l14 14M19 5L5 19",
  plus: "M12 4v16M4 12h16",
  edit: "M4 20l4-1L21 6l-4-4L4 15zM14 5l4 4",
  folder: "M2 6V4h8l2 3h10v13H2zM2 9h20",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6",
  grip: "M8 5h.8v.8H8zM15 5h.8v.8H15zM8 12h.8v.8H8zM15 12h.8v.8H15zM8 19h.8v.8H8zM15 19h.8v.8H15z",
  settings:
    "M9 3l.5-1h5l.5 3 2 1 3-.5 2 4-2 2v2l2 2-2 4-3-.5-2 1-1 3h-4l-1-3-2-1-3 .5-2-4 2-2v-2l-2-2 2-4 3 .5 2-1zM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 2.83Q12 12 12 14M12 17v.5",
  upload: "M12 16V3m-6 6 6-6 6 6M3 15v6h18v-6",
  download: "M12 3v13m-6-6 6 6 6-6M3 16v5h18v-5",
  move: "M2 12h19m-6-6 6 6-6 6M4 6v12",
  check: "M4 12l5 5 11-11",
  pages: "M8 2h12v16H8zM4 6v16h12M11 7h6m-6 4h6",
};
export function Icon({
  name,
  size = 16,
}: {
  name: keyof typeof shapes;
  size?: number;
}) {
  return (
    <svg
      aria-hidden="true"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={shapes[name]} />
    </svg>
  );
}
export function fileType(file: string) {
  return file.split(".").pop()?.toUpperCase() || "TXT";
}
export function FileIcon({ file, size = 21 }: { file: string; size?: number }) {
  const type = fileType(file);
  const music = ["CHO", "CHOPRO", "CHORDPRO", "CRD"].includes(type);
  const label = music
    ? ""
    : type === "DOCX"
      ? "W"
      : type === "PPTX"
        ? "P"
        : type.slice(0, 3);
  const color = music
    ? "#713e87"
    : type === "PDF"
      ? "#b91c1c"
      : type === "PPTX"
        ? "#b45309"
        : type === "CSV"
          ? "#147056"
          : type === "DOCX"
            ? "#2659a8"
            : "#475d7b";
  return (
    <svg
      aria-hidden="true"
      className="file-icon"
      width={size}
      height={size}
      viewBox="0 0 24 24"
      style={{ color }}
    >
      <path
        d="M4 1.5h10l6 6v15H4zM14 2v6h6"
        stroke="currentColor"
        strokeWidth="1.4"
        fill="white"
      />
      {music ? (
        <path d="M14 15V8l3 1v2l-2-1v6a3 2.5 0 1 1-1-1Z" fill="currentColor" />
      ) : (
        <>
          <path d="M1 10h20v10H1z" fill="currentColor" />
          <text
            x="11"
            y="17.6"
            textAnchor="middle"
            fontFamily="Arial,sans-serif"
            fontWeight="bold"
            fontSize={label.length > 1 ? 7.5 : 9}
            fill="white"
          >
            {label}
          </text>
        </>
      )}
    </svg>
  );
}

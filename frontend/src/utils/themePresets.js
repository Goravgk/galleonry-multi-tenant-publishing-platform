export const FONT_PAIRINGS = [
  {
    id: "editorial-serif",
    label: "Serif Editorial",
    description: "Newsreader display + Inter body",
    headingFont: '"Newsreader", Georgia, serif',
    bodyFont: '"Inter", sans-serif',
    headingFontName: "Newsreader",
    bodyFontName: "Inter",
    specimenClass: "font-serif",
  },
  {
    id: "editorial-contrast",
    label: "Editorial Contrast",
    description: "Display serif + geometric sans",
    headingFont: '"Newsreader", Georgia, serif',
    bodyFont: '"Inter", sans-serif',
    headingFontName: "Newsreader",
    bodyFontName: "Inter",
    specimenClass: "font-serif",
  },
  {
    id: "clean-sans",
    label: "Clean Sans",
    description: "Inter display + Inter body",
    headingFont: '"Inter", sans-serif',
    bodyFont: '"Inter", sans-serif',
    headingFontName: "Inter",
    bodyFontName: "Inter",
    specimenClass: "font-sans",
  },
  {
    id: "classic-mono",
    label: "Classic Mono",
    description: "Technical archival index style",
    headingFont: "ui-monospace, monospace",
    bodyFont: '"Inter", sans-serif',
    headingFontName: "Monospace",
    bodyFontName: "Inter",
    specimenClass: "font-mono",
  },
];

export const SURFACE_TONES = [
  {
    id: "pure-white",
    label: "Crisp White",
    bg: "#FFFFFF",
    cardBg: "#FFFFFF",
    text: "#141413",
    muted: "#6E6D68",
    border: "#E5E5E3",
  },
  {
    id: "warm-paper",
    label: "Warm Archival",
    bg: "#F7F7F5",
    cardBg: "#FFFFFF",
    text: "#141413",
    muted: "#6E6D68",
    border: "#E5E5E3",
  },
  {
    id: "stone",
    label: "Stone Folio",
    bg: "#F0EFEA",
    cardBg: "#FFFFFF",
    text: "#141413",
    muted: "#6E6D68",
    border: "#E5E5E3",
  },
];

export const HEADER_STYLES = [
  {
    id: "centered",
    label: "Centered Masthead",
  },
  {
    id: "left-aligned",
    label: "Left-Aligned Banner",
  },
  {
    id: "minimal",
    label: "Minimal Strip",
  },
];

export const ACCENT_PRESETS = [
  "#B83A2D",
  "#141413",
  "#2563EB",
  "#047857",
  "#7C3AED",
  "#A16207",
];

export const DEFAULT_THEME = {
  primary_color: "#B83A2D",
  accent_color: "#2563EB",
  surface_tone: "pure-white",
  font_pairing: "editorial-serif",
  header_style: "centered",
};

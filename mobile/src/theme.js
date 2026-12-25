// theme.js — Intentional clinical design system for Anvay
// Palette: calm medical teal + warm paper off-white + high-contrast ink (WCAG AA+)
export const COLORS = {
  primary: "#0B6E69",       // Trustworthy deep clinical teal
  primaryDark: "#08524E",
  primaryLight: "#D7F3EF",
  primarySoft: "#F0FAF8",

  bg: "#F5F8F7",            // Calm clinical canvas
  surface: "#FFFFFF",
  surfaceMuted: "#F1F5F4",
  border: "#DCE5E3",
  borderStrong: "#C3D2CE",

  text: "#14212B",          // High-contrast ink
  textMuted: "#4E616E",
  textLight: "#6B7D8A",

  success: "#146C43",
  successBg: "#E6F4EC",
  successBorder: "#A3D9BA",

  warning: "#9A4E06",
  warningBg: "#FEF4E4",
  warningBorder: "#E8A94F",

  danger: "#A61B1B",
  dangerBg: "#FDECEC",
  dangerBorder: "#E57373",

  info: "#184E8E",
  infoBg: "#E8F1FC",
  infoBorder: "#9EC2EC",
};

export const SPACING = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  xxl: 24,
};

export const RADIUS = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 20,
  pill: 999,
};

export const TYPOGRAPHY = {
  hero: { fontSize: 32, fontWeight: "800", lineHeight: 38, letterSpacing: -0.5, color: COLORS.text },
  h1: { fontSize: 23, fontWeight: "800", lineHeight: 30, letterSpacing: -0.3, color: COLORS.text },
  h2: { fontSize: 16, fontWeight: "800", lineHeight: 22, color: COLORS.text },
  body: { fontSize: 15, fontWeight: "400", lineHeight: 22, color: COLORS.text },
  bodyMuted: { fontSize: 13.5, fontWeight: "400", lineHeight: 20, color: COLORS.textMuted },
  label: { fontSize: 12.5, fontWeight: "700", lineHeight: 17, color: COLORS.textMuted },
  caption: { fontSize: 11.5, fontWeight: "600", lineHeight: 16, color: COLORS.textLight },
};

export const SHADOW = {
  shadowColor: "#0B3B38",
  shadowOffset: { width: 0, height: 3 },
  shadowOpacity: 0.06,
  shadowRadius: 10,
  elevation: 2,
};

export const BUCKET_LABELS = {
  morning_before_food: "Morning • Before Food",
  morning_after_food: "Morning • After Food",
  afternoon_before_food: "Afternoon • Before Food",
  afternoon_after_food: "Afternoon • After Food",
  night_before_food: "Night • Before Food",
  night_after_food: "Night • After Food",
  night_bedtime: "Night • Bedtime",
  as_needed: "Only When Needed (SOS)",
  weekly: "Once a Week",
  unparsed: "Confirm Timing with Doctor",
};

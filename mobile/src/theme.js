// theme.js — Sky blue, crisp white, lime & deep black health-app design system
// Inspired by modern minimalist schedule-first healthcare UI
export const COLORS = {
  primary: "#2589F5",       // Crisp sky blue
  primaryDark: "#1466C3",
  primaryLight: "#E6F2FF",
  primarySoft: "#F2F8FF",

  accentLime: "#C8F542",    // Vibrant lime highlight
  accentLimeSoft: "#F2FCE0",
  inkBlack: "#0F1419",      // High-contrast jet black

  bg: "#F3F7FB",            // Cool airy sky-tinted canvas
  surface: "#FFFFFF",
  surfaceMuted: "#EEF3F8",
  border: "#E1E9F2",
  borderStrong: "#C8D6E5",

  text: "#0F1419",
  textMuted: "#52606D",
  textLight: "#7B8794",

  success: "#157A3D",
  successBg: "#E6F7EC",
  successBorder: "#9ADCB2",

  warning: "#9A5B00",
  warningBg: "#FFF5E0",
  warningBorder: "#F0B95B",

  danger: "#C62828",
  dangerBg: "#FDECEC",
  dangerBorder: "#EC8C8C",

  info: "#1466C3",
  infoBg: "#E6F2FF",
  infoBorder: "#A3CCFA",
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
  sm: 10,
  md: 14,
  lg: 20,
  xl: 26,
  pill: 999,
};

export const TYPOGRAPHY = {
  hero: { fontSize: 34, fontWeight: "900", lineHeight: 40, letterSpacing: -0.7, color: COLORS.inkBlack },
  h1: { fontSize: 25, fontWeight: "800", lineHeight: 31, letterSpacing: -0.4, color: COLORS.inkBlack },
  h2: { fontSize: 16, fontWeight: "800", lineHeight: 22, color: COLORS.inkBlack },
  body: { fontSize: 15, fontWeight: "400", lineHeight: 22, color: COLORS.text },
  bodyMuted: { fontSize: 13.5, fontWeight: "400", lineHeight: 20, color: COLORS.textMuted },
  label: { fontSize: 12.5, fontWeight: "700", lineHeight: 17, color: COLORS.textMuted },
  caption: { fontSize: 11.5, fontWeight: "600", lineHeight: 16, color: COLORS.textLight },
};

export const SHADOW = {
  shadowColor: "#0F1419",
  shadowOffset: { width: 0, height: 6 },
  shadowOpacity: 0.06,
  shadowRadius: 16,
  elevation: 3,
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

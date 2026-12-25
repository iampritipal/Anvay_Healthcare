// theme.js — Warm, accessible healthcare design system for Anvay
export const COLORS = {
  primary: "#0F766E",       // Deep calming teal
  primaryDark: "#115E59",
  primaryLight: "#CCFBF1",
  primarySoft: "#F0FDFA",

  bg: "#F4F7F6",            // Clean soft off-white
  surface: "#FFFFFF",
  border: "#E2E8F0",

  text: "#0F172A",
  textMuted: "#475569",
  textLight: "#64748B",

  success: "#15803D",
  successBg: "#DCFCE7",

  warning: "#B45309",
  warningBg: "#FEF3C7",
  warningBorder: "#F59E0B",

  danger: "#B91C1C",
  dangerBg: "#FEE2E2",
  dangerBorder: "#EF4444",

  info: "#1D4ED8",
  infoBg: "#DBEAFE",
};

export const SHADOW = {
  shadowColor: "#0F172A",
  shadowOffset: { width: 0, height: 2 },
  shadowOpacity: 0.06,
  shadowRadius: 8,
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

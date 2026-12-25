// components.js — Clean reusable UI primitives for Anvay
import React from "react";
import { StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { COLORS, SHADOW } from "./theme";
import { LANG_OPTIONS } from "./strings";

export function Card({ children, style }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Badge({ label, tone = "info" }) {
  const palette = {
    success: { bg: COLORS.successBg, fg: COLORS.success },
    warning: { bg: COLORS.warningBg, fg: COLORS.warning },
    danger: { bg: COLORS.dangerBg, fg: COLORS.danger },
    info: { bg: COLORS.infoBg, fg: COLORS.info },
    teal: { bg: COLORS.primaryLight, fg: COLORS.primaryDark },
  }[tone] || { bg: COLORS.infoBg, fg: COLORS.info };

  return (
    <View style={[styles.badge, { backgroundColor: palette.bg }]}>
      <Text style={[styles.badgeText, { color: palette.fg }]}>{label}</Text>
    </View>
  );
}

export function PrimaryButton({ title, onPress, disabled, color = COLORS.primary, style }) {
  return (
    <TouchableOpacity
      onPress={onPress}
      disabled={disabled}
      activeOpacity={0.82}
      style={[
        styles.primaryBtn,
        { backgroundColor: disabled ? "#94A3B8" : color },
        style,
      ]}
    >
      <Text style={styles.primaryBtnText}>{title}</Text>
    </TouchableOpacity>
  );
}

export function OutlineButton({ title, onPress, color = COLORS.primary, style }) {
  return (
    <TouchableOpacity
      onPress={onPress}
      activeOpacity={0.78}
      style={[styles.outlineBtn, { borderColor: color }, style]}
    >
      <Text style={[styles.outlineBtnText, { color }]}>{title}</Text>
    </TouchableOpacity>
  );
}

export function LangSwitcher({ lang, onChange }) {
  return (
    <View style={styles.langRow}>
      {LANG_OPTIONS.map((opt) => {
        const active = opt.code === lang;
        return (
          <TouchableOpacity
            key={opt.code}
            onPress={() => onChange(opt.code)}
            style={[styles.langPill, active && styles.langPillActive]}
          >
            <Text style={[styles.langText, active && styles.langTextActive]}>
              {opt.label}
            </Text>
          </TouchableOpacity>
        );
      })}
    </View>
  );
}

export function SectionTitle({ children, right }) {
  return (
    <View style={styles.sectionHeader}>
      <Text style={styles.sectionTitle}>{children}</Text>
      {right}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 16,
    marginBottom: 12,
    borderWidth: 1,
    borderColor: COLORS.border,
    ...SHADOW,
  },
  badge: {
    alignSelf: "flex-start",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
  },
  badgeText: {
    fontSize: 12,
    fontWeight: "700",
  },
  primaryBtn: {
    borderRadius: 12,
    paddingVertical: 13,
    paddingHorizontal: 18,
    alignItems: "center",
    justifyContent: "center",
  },
  primaryBtnText: {
    color: "#FFFFFF",
    fontSize: 15,
    fontWeight: "700",
  },
  outlineBtn: {
    borderRadius: 12,
    borderWidth: 1.5,
    paddingVertical: 10,
    paddingHorizontal: 14,
    alignItems: "center",
    justifyContent: "center",
  },
  outlineBtnText: {
    fontSize: 14,
    fontWeight: "700",
  },
  langRow: {
    flexDirection: "row",
    backgroundColor: "#E2E8F0",
    borderRadius: 999,
    padding: 3,
    gap: 2,
  },
  langPill: {
    paddingVertical: 5,
    paddingHorizontal: 10,
    borderRadius: 999,
  },
  langPillActive: {
    backgroundColor: COLORS.surface,
  },
  langText: {
    fontSize: 12,
    fontWeight: "600",
    color: COLORS.textMuted,
  },
  langTextActive: {
    color: COLORS.primaryDark,
    fontWeight: "700",
  },
  sectionHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    marginTop: 10,
    marginBottom: 8,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: "800",
    color: COLORS.text,
  },
});

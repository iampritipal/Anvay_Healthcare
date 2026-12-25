// components.js — Accessible, touch-safe reusable UI primitives for Anvay
import React, { useState } from "react";
import { ActivityIndicator, Alert, Platform, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { COLORS, SHADOW } from "./theme";
import { LANG_OPTIONS } from "./strings";

/** Cross-platform confirm dialog before destructive actions (reject / remove / reset). */
export function confirmAction(title, message, onConfirm) {
  if (Platform.OS === "web" && typeof window !== "undefined" && typeof window.confirm === "function") {
    if (window.confirm(`${title}\n\n${message}`)) {
      onConfirm();
    }
    return;
  }
  Alert.alert(title, message, [
    { text: "Cancel", style: "cancel" },
    { text: "Yes, continue", style: "destructive", onPress: onConfirm },
  ]);
}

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

/** Rule 2: Minimum 48px touch target + clear Rule 8 loading spinner */
export function PrimaryButton({ title, onPress, disabled, loading = false, color = COLORS.primary, style }) {
  const isDisabled = disabled || loading;
  return (
    <TouchableOpacity
      onPress={onPress}
      disabled={isDisabled}
      activeOpacity={0.82}
      style={[
        styles.primaryBtn,
        { backgroundColor: isDisabled ? "#94A3B8" : color },
        style,
      ]}
    >
      {loading ? (
        <View style={styles.btnInner}>
          <ActivityIndicator size="small" color="#FFFFFF" />
          <Text style={[styles.primaryBtnText, { marginLeft: 8 }]}>{title}</Text>
        </View>
      ) : (
        <Text style={styles.primaryBtnText}>{title}</Text>
      )}
    </TouchableOpacity>
  );
}

/** Rule 2: Minimum 48px touch target with comfortable spacing */
export function OutlineButton({ title, onPress, disabled, color = COLORS.primary, style }) {
  return (
    <TouchableOpacity
      onPress={onPress}
      disabled={disabled}
      activeOpacity={0.78}
      style={[styles.outlineBtn, { borderColor: disabled ? "#CBD5E1" : color }, style]}
    >
      <Text style={[styles.outlineBtnText, { color: disabled ? "#94A3B8" : color }]}>{title}</Text>
    </TouchableOpacity>
  );
}

/** Rule 6: Expandable section to hide advanced settings & break up lengthy forms */
export function CollapsibleSection({ title, subtitle, defaultOpen = false, children }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <Card style={styles.collapsibleCard}>
      <TouchableOpacity
        onPress={() => setOpen((o) => !o)}
        activeOpacity={0.75}
        style={styles.collapsibleHeader}
      >
        <View style={{ flex: 1 }}>
          <Text style={styles.collapsibleTitle}>{title}</Text>
          {subtitle ? <Text style={styles.collapsibleSub}>{subtitle}</Text> : null}
        </View>
        <Text style={styles.chevron}>{open ? "▲" : "▼"}</Text>
      </TouchableOpacity>
      {open ? <View style={styles.collapsibleBody}>{children}</View> : null}
    </Card>
  );
}

/** Rule 4: Helpful empty state with a clear next action */
export function EmptyState({ title, message, actionLabel, onAction }) {
  return (
    <Card style={styles.emptyCard}>
      <Text style={styles.emptyTitle}>{title}</Text>
      <Text style={styles.emptyMsg}>{message}</Text>
      {actionLabel && onAction ? (
        <PrimaryButton title={actionLabel} onPress={onAction} style={{ marginTop: 14, minWidth: 180 }} />
      ) : null}
    </Card>
  );
}

/** Rule 9: Field-level inline error message directly under an input */
export function FieldError({ message }) {
  if (!message) return null;
  return <Text style={styles.fieldError}>{message}</Text>;
}

/** Rule 8: Clear status feedback banner for saving/saved/error */
export function StatusBanner({ tone = "success", message }) {
  if (!message) return null;
  const map = {
    success: { bg: COLORS.successBg, border: COLORS.success, fg: COLORS.success },
    danger: { bg: COLORS.dangerBg, border: COLORS.dangerBorder, fg: COLORS.danger },
    info: { bg: COLORS.infoBg, border: COLORS.info, fg: COLORS.info },
  };
  const pal = map[tone] || map.info;
  return (
    <View style={[styles.banner, { backgroundColor: pal.bg, borderColor: pal.border }]}>
      <Text style={[styles.bannerText, { color: pal.fg }]}>{message}</Text>
    </View>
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
    marginBottom: 14,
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
    minHeight: 48,
    borderRadius: 12,
    paddingVertical: 13,
    paddingHorizontal: 18,
    alignItems: "center",
    justifyContent: "center",
  },
  btnInner: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
  },
  primaryBtnText: {
    color: "#FFFFFF",
    fontSize: 15,
    fontWeight: "700",
  },
  outlineBtn: {
    minHeight: 48,
    borderRadius: 12,
    borderWidth: 1.5,
    paddingVertical: 11,
    paddingHorizontal: 14,
    alignItems: "center",
    justifyContent: "center",
  },
  outlineBtnText: {
    fontSize: 14,
    fontWeight: "700",
  },
  collapsibleCard: {
    padding: 0,
    overflow: "hidden",
  },
  collapsibleHeader: {
    minHeight: 54,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  collapsibleTitle: {
    fontSize: 15,
    fontWeight: "800",
    color: COLORS.text,
  },
  collapsibleSub: {
    fontSize: 12,
    color: COLORS.textMuted,
    marginTop: 2,
  },
  chevron: {
    fontSize: 13,
    fontWeight: "800",
    color: COLORS.primaryDark,
    marginLeft: 10,
  },
  collapsibleBody: {
    paddingHorizontal: 16,
    paddingBottom: 16,
    borderTopWidth: 1,
    borderTopColor: "#F1F5F9",
  },
  emptyCard: {
    alignItems: "center",
    paddingVertical: 24,
    paddingHorizontal: 18,
  },
  emptyTitle: {
    fontSize: 16,
    fontWeight: "800",
    color: COLORS.text,
    textAlign: "center",
  },
  emptyMsg: {
    fontSize: 13,
    color: COLORS.textMuted,
    textAlign: "center",
    marginTop: 6,
    lineHeight: 19,
  },
  fieldError: {
    fontSize: 12,
    color: COLORS.danger,
    fontWeight: "700",
    marginTop: 4,
  },
  banner: {
    borderRadius: 10,
    borderWidth: 1,
    paddingHorizontal: 12,
    paddingVertical: 10,
    marginTop: 10,
    marginBottom: 8,
  },
  bannerText: {
    fontSize: 13,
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
    minHeight: 34,
    justifyContent: "center",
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
    marginTop: 12,
    marginBottom: 8,
  },
  sectionTitle: {
    fontSize: 16,
    fontWeight: "800",
    color: COLORS.text,
  },
});

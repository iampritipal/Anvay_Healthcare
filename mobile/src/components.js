// components.js — Accessible, touch-safe reusable UI primitives for Anvay
import React, { useState } from "react";
import { ActivityIndicator, Alert, Platform, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { COLORS, RADIUS, SHADOW, SPACING, TYPOGRAPHY } from "./theme";
import { LANG_OPTIONS } from "./strings";

/** Cross-platform confirm dialog before destructive actions (reject / remove / sign out). */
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

export function Card({ children, variant = "default", style }) {
  const variantStyle = {
    default: null,
    teal: { backgroundColor: COLORS.primarySoft, borderColor: COLORS.primaryLight },
    warning: { backgroundColor: COLORS.warningBg, borderColor: COLORS.warningBorder },
    danger: { backgroundColor: COLORS.dangerBg, borderColor: COLORS.dangerBorder },
  }[variant];

  return <View style={[styles.card, variantStyle, style]}>{children}</View>;
}

export function Badge({ label, tone = "info" }) {
  const palette = {
    success: { bg: COLORS.successBg, fg: COLORS.success, border: COLORS.successBorder },
    warning: { bg: COLORS.warningBg, fg: COLORS.warning, border: COLORS.warningBorder },
    danger: { bg: COLORS.dangerBg, fg: COLORS.danger, border: COLORS.dangerBorder },
    info: { bg: COLORS.infoBg, fg: COLORS.info, border: COLORS.infoBorder },
    teal: { bg: COLORS.primaryLight, fg: COLORS.primaryDark, border: "#A7DFD7" },
  }[tone] || { bg: COLORS.infoBg, fg: COLORS.info, border: COLORS.infoBorder };

  return (
    <View style={[styles.badge, { backgroundColor: palette.bg, borderColor: palette.border }]}>
      <Text style={[styles.badgeText, { color: palette.fg }]}>{label}</Text>
    </View>
  );
}

/** Rule 2: Minimum 48px touch target + accessible role + Rule 8 loading spinner */
export function PrimaryButton({ title, onPress, disabled, loading = false, color = COLORS.primary, style }) {
  const isDisabled = disabled || loading;
  return (
    <TouchableOpacity
      onPress={onPress}
      disabled={isDisabled}
      activeOpacity={0.84}
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityState={{ disabled: isDisabled, busy: loading }}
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
      accessibilityRole="button"
      accessibilityLabel={title}
      accessibilityState={{ disabled: !!disabled }}
      style={[
        styles.outlineBtn,
        {
          borderColor: disabled ? "#CBD5E1" : color,
          backgroundColor: disabled ? "#F8FAFC" : COLORS.surface,
        },
        style,
      ]}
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
        accessibilityRole="button"
        accessibilityLabel={title}
        accessibilityState={{ expanded: open }}
        style={styles.collapsibleHeader}
      >
        <View style={{ flex: 1 }}>
          <Text style={styles.collapsibleTitle}>{title}</Text>
          {subtitle ? <Text style={styles.collapsibleSub}>{subtitle}</Text> : null}
        </View>
        <View style={styles.chevronPill}>
          <Text style={styles.chevron}>{open ? "Hide" : "Show"}</Text>
        </View>
      </TouchableOpacity>
      {open ? <View style={styles.collapsibleBody}>{children}</View> : null}
    </Card>
  );
}

/** Rule 4: Helpful empty state with a clear next action */
export function EmptyState({ title, message, actionLabel, onAction }) {
  return (
    <Card style={styles.emptyCard}>
      <View style={styles.emptyMark}>
        <Text style={styles.emptyMarkText}>+</Text>
      </View>
      <Text style={styles.emptyTitle}>{title}</Text>
      <Text style={styles.emptyMsg}>{message}</Text>
      {actionLabel && onAction ? (
        <PrimaryButton title={actionLabel} onPress={onAction} style={{ marginTop: 16, minWidth: 190 }} />
      ) : null}
    </Card>
  );
}

/** Rule 9: Field-level inline error message directly under an input */
export function FieldError({ message }) {
  if (!message) return null;
  return (
    <Text accessibilityRole="alert" style={styles.fieldError}>
      {message}
    </Text>
  );
}

/** Rule 8: Clear status feedback banner for saving/saved/error */
export function StatusBanner({ tone = "success", message }) {
  if (!message) return null;
  const map = {
    success: { bg: COLORS.successBg, border: COLORS.successBorder, fg: COLORS.success },
    danger: { bg: COLORS.dangerBg, border: COLORS.dangerBorder, fg: COLORS.danger },
    info: { bg: COLORS.infoBg, border: COLORS.infoBorder, fg: COLORS.info },
  };
  const pal = map[tone] || map.info;
  return (
    <View
      accessibilityRole={tone === "danger" ? "alert" : "text"}
      style={[styles.banner, { backgroundColor: pal.bg, borderColor: pal.border }]}
    >
      <Text style={[styles.bannerText, { color: pal.fg }]}>{message}</Text>
    </View>
  );
}

export function LangSwitcher({ lang, onChange }) {
  return (
    <View style={styles.langRow} accessibilityRole="tablist">
      {LANG_OPTIONS.map((opt) => {
        const active = opt.code === lang;
        return (
          <TouchableOpacity
            key={opt.code}
            onPress={() => onChange(opt.code)}
            accessibilityRole="tab"
            accessibilityLabel={`Switch language to ${opt.label}`}
            accessibilityState={{ selected: active }}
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
    borderRadius: RADIUS.lg,
    padding: SPACING.lg,
    marginBottom: 14,
    borderWidth: 1,
    borderColor: COLORS.border,
    ...SHADOW,
  },
  badge: {
    alignSelf: "flex-start",
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
  },
  badgeText: {
    fontSize: 12,
    fontWeight: "700",
    letterSpacing: 0.1,
  },
  primaryBtn: {
    minHeight: 48,
    borderRadius: RADIUS.md,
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
    letterSpacing: 0.1,
  },
  outlineBtn: {
    minHeight: 48,
    borderRadius: RADIUS.md,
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
    minHeight: 58,
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: SPACING.lg,
    paddingVertical: SPACING.md,
  },
  collapsibleTitle: {
    ...TYPOGRAPHY.h2,
    fontSize: 15,
  },
  collapsibleSub: {
    ...TYPOGRAPHY.caption,
    marginTop: 2,
  },
  chevronPill: {
    backgroundColor: COLORS.primarySoft,
    borderColor: COLORS.primaryLight,
    borderWidth: 1,
    borderRadius: RADIUS.pill,
    paddingHorizontal: 10,
    paddingVertical: 4,
    marginLeft: 10,
  },
  chevron: {
    fontSize: 12,
    fontWeight: "700",
    color: COLORS.primaryDark,
  },
  collapsibleBody: {
    paddingHorizontal: SPACING.lg,
    paddingBottom: SPACING.lg,
    borderTopWidth: 1,
    borderTopColor: COLORS.surfaceMuted,
  },
  emptyCard: {
    alignItems: "center",
    paddingVertical: 28,
    paddingHorizontal: 20,
    backgroundColor: COLORS.primarySoft,
    borderColor: COLORS.primaryLight,
  },
  emptyMark: {
    width: 44,
    height: 44,
    borderRadius: 22,
    backgroundColor: COLORS.primaryLight,
    alignItems: "center",
    justifyContent: "center",
    marginBottom: 10,
  },
  emptyMarkText: {
    fontSize: 22,
    fontWeight: "800",
    color: COLORS.primaryDark,
  },
  emptyTitle: {
    ...TYPOGRAPHY.h2,
    textAlign: "center",
  },
  emptyMsg: {
    ...TYPOGRAPHY.bodyMuted,
    textAlign: "center",
    marginTop: 6,
    maxWidth: 340,
  },
  fieldError: {
    fontSize: 12.5,
    color: COLORS.danger,
    fontWeight: "700",
    marginTop: 5,
  },
  banner: {
    borderRadius: RADIUS.md,
    borderWidth: 1,
    paddingHorizontal: 13,
    paddingVertical: 11,
    marginTop: 10,
    marginBottom: 8,
  },
  bannerText: {
    fontSize: 13.5,
    fontWeight: "700",
    lineHeight: 19,
  },
  langRow: {
    flexDirection: "row",
    backgroundColor: COLORS.surfaceMuted,
    borderRadius: RADIUS.pill,
    borderWidth: 1,
    borderColor: COLORS.border,
    padding: 3,
    gap: 2,
  },
  langPill: {
    minHeight: 34,
    justifyContent: "center",
    paddingVertical: 5,
    paddingHorizontal: 11,
    borderRadius: RADIUS.pill,
  },
  langPillActive: {
    backgroundColor: COLORS.surface,
    ...SHADOW,
  },
  langText: {
    fontSize: 12,
    fontWeight: "600",
    color: COLORS.textMuted,
  },
  langTextActive: {
    color: COLORS.primaryDark,
    fontWeight: "800",
  },
  sectionHeader: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    marginTop: 14,
    marginBottom: 8,
  },
  sectionTitle: {
    ...TYPOGRAPHY.h2,
  },
});

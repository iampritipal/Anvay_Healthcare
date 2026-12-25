// HomeScreen.js — Screen 2: Calm clinical summary + Elderly Simple Mode quick actions
import React, { useCallback, useEffect, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { apiRequest } from "../api";
import { Badge, Card, EmptyState, SectionTitle, StatusBanner } from "../components";
import { t } from "../strings";
import { BUCKET_LABELS, COLORS, RADIUS, SHADOW, TYPOGRAPHY } from "../theme";

export default function HomeScreen({ user, lang, onNavigate }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiRequest("/home/today");
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const routineEntries = Object.entries((data && data.routine_buckets) || {});
  const totalActiveMeds = routineEntries.reduce((acc, [, list]) => acc + list.length, 0);

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={<RefreshControl refreshing={loading} onRefresh={load} />}
    >
      <View style={styles.heroHeader}>
        <Text style={styles.greeting}>Hello, {user.name.split(" ")[0]}</Text>
        <Text style={styles.sub}>
          {user.role === "caregiver"
            ? "Caregiver View — showing only patient-permitted records"
            : "Your verified daily care summary"}
        </Text>
      </View>

      <StatusBanner tone="danger" message={error} />

      {/* Compact Glance Summary Strip */}
      {data ? (
        <View style={styles.statsRow}>
          <TouchableOpacity
            style={styles.statCard}
            activeOpacity={0.8}
            accessibilityRole="button"
            onPress={() => onNavigate("upload")}
          >
            <Text style={[styles.statNum, data.pending_verification_count > 0 && { color: COLORS.warning }]}>
              {data.pending_verification_count}
            </Text>
            <Text style={styles.statLabel}>Pending</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.statCard}
            activeOpacity={0.8}
            accessibilityRole="button"
            onPress={() => onNavigate("care")}
          >
            <Text style={[styles.statNum, data.unresolved_conflict_count > 0 && { color: COLORS.danger }]}>
              {data.unresolved_conflict_count}
            </Text>
            <Text style={styles.statLabel}>Alerts</Text>
          </TouchableOpacity>
          <View style={styles.statCard}>
            <Text style={[styles.statNum, { color: COLORS.primaryDark }]}>{totalActiveMeds}</Text>
            <Text style={styles.statLabel}>Daily Doses</Text>
          </View>
        </View>
      ) : null}

      {/* Top 3 Big Accessible Action Buttons (Elderly Simple Mode) */}
      <View style={styles.quickGrid}>
        <TouchableOpacity
          style={[styles.bigAction, { backgroundColor: COLORS.primary }]}
          activeOpacity={0.85}
          accessibilityRole="button"
          accessibilityLabel={t(lang, "btnUpload")}
          onPress={() => onNavigate("upload")}
        >
          <Text style={styles.bigActionText}>{t(lang, "btnUpload")}</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.bigAction, { backgroundColor: "#0E5E8A" }]}
          activeOpacity={0.85}
          accessibilityRole="button"
          accessibilityLabel={t(lang, "btnVerbal")}
          onPress={() => onNavigate("upload")}
        >
          <Text style={styles.bigActionText}>{t(lang, "btnVerbal")}</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.bigAction, { backgroundColor: COLORS.danger }]}
          activeOpacity={0.85}
          accessibilityRole="button"
          accessibilityLabel={t(lang, "btnUnwell")}
          onPress={() => onNavigate("qa")}
        >
          <Text style={styles.bigActionText}>{t(lang, "btnUnwell")}</Text>
        </TouchableOpacity>
      </View>

      {/* Alert Banners */}
      {data && data.pending_verification_count > 0 ? (
        <TouchableOpacity activeOpacity={0.82} onPress={() => onNavigate("upload")}>
          <Card variant="warning">
            <Badge label="Action Needed" tone="warning" />
            <Text style={styles.warnText}>
              {data.pending_verification_count} {t(lang, "pendingBanner")}
            </Text>
          </Card>
        </TouchableOpacity>
      ) : null}

      {data && data.unresolved_conflict_count > 0 ? (
        <TouchableOpacity activeOpacity={0.82} onPress={() => onNavigate("care")}>
          <Card variant="danger">
            <Badge label="Safety Alert" tone="danger" />
            <Text style={styles.dangerText}>
              {data.unresolved_conflict_count} {t(lang, "conflictBanner")}
            </Text>
          </Card>
        </TouchableOpacity>
      ) : null}

      {/* Active Conflict Details */}
      {data && data.active_conflicts && data.active_conflicts.length > 0 ? (
        <>
          <SectionTitle>Active Safety Alerts</SectionTitle>
          {data.active_conflicts.slice(0, 3).map((c) => (
            <Card
              key={c.id}
              style={{
                borderLeftWidth: 4,
                borderLeftColor: c.severity === "high" ? COLORS.danger : COLORS.warning,
              }}
            >
              <View style={styles.rowBetween}>
                <Badge
                  label={c.conflict_type.replace(/_/g, " ")}
                  tone={c.severity === "high" ? "danger" : "warning"}
                />
                <Badge
                  label={c.severity.toUpperCase()}
                  tone={c.severity === "high" ? "danger" : "warning"}
                />
              </View>
              <Text style={styles.medName}>{c.title}</Text>
              <Text style={styles.muted}>{c.explanation}</Text>
              <View style={styles.docQBox}>
                <Text style={styles.docQ}>Ask doctor: "{c.doctor_question}"</Text>
              </View>
            </Card>
          ))}
        </>
      ) : null}

      {/* Today's Confirmed Medicine Routine */}
      <SectionTitle>{t(lang, "todayMeds")}</SectionTitle>
      {routineEntries.length === 0 ? (
        <EmptyState
          title="No Confirmed Medicines Yet"
          message={t(lang, "noMedsYet")}
          actionLabel={t(lang, "btnUpload")}
          onAction={() => onNavigate("upload")}
        />
      ) : (
        routineEntries.map(([bucket, meds]) => (
          <Card key={bucket}>
            <Text style={styles.bucketTitle}>{BUCKET_LABELS[bucket] || bucket}</Text>
            {meds.map((m) => (
              <View key={`${bucket}-${m.id}`} style={styles.medRow}>
                <View style={{ flex: 1 }}>
                  <Text style={styles.medName}>
                    {m.brand_name} {m.dosage ? `(${m.dosage})` : ""}
                  </Text>
                  <Text style={styles.muted}>
                    Salt: {m.generic_salt || "Unverified"} • {m.plain_instructions}
                  </Text>
                </View>
                {m.is_unknown_salt ? (
                  <Badge label="Verify Salt" tone="warning" />
                ) : (
                  <Badge label={`Doc #${m.source_document_id}`} tone="teal" />
                )}
              </View>
            ))}
          </Card>
        ))
      )}

      {/* Confirmed Follow-Ups */}
      {data && data.follow_ups && data.follow_ups.length > 0 ? (
        <>
          <SectionTitle>{t(lang, "followUps")}</SectionTitle>
          {data.follow_ups.map((fu) => (
            <Card key={fu.item_id} variant="teal">
              <Text style={styles.medName}>{fu.task}</Text>
              <Text style={styles.muted}>
                {fu.due_hint ? `When: ${fu.due_hint} • ` : ""}Source: {fu.document_title} ({fu.doc_date})
              </Text>
            </Card>
          ))}
        </>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, paddingBottom: 36 },
  heroHeader: { marginBottom: 14 },
  greeting: { ...TYPOGRAPHY.h1, fontSize: 25 },
  sub: { ...TYPOGRAPHY.bodyMuted, marginTop: 2 },
  statsRow: { flexDirection: "row", gap: 10, marginBottom: 14 },
  statCard: {
    flex: 1,
    backgroundColor: COLORS.surface,
    borderRadius: RADIUS.lg,
    borderWidth: 1,
    borderColor: COLORS.border,
    paddingVertical: 12,
    paddingHorizontal: 10,
    alignItems: "center",
    ...SHADOW,
  },
  statNum: { fontSize: 24, fontWeight: "900", color: COLORS.text },
  statLabel: { ...TYPOGRAPHY.caption, marginTop: 2 },
  quickGrid: { flexDirection: "row", gap: 8, marginBottom: 14, flexWrap: "wrap" },
  bigAction: {
    flex: 1,
    minWidth: 100,
    minHeight: 54,
    borderRadius: RADIUS.md,
    paddingVertical: 14,
    paddingHorizontal: 10,
    alignItems: "center",
    justifyContent: "center",
    ...SHADOW,
  },
  bigActionText: { color: "#FFFFFF", fontSize: 13.5, fontWeight: "800", textAlign: "center" },
  warnText: { color: COLORS.warning, fontWeight: "700", fontSize: 14, marginTop: 6 },
  dangerText: { color: COLORS.danger, fontWeight: "700", fontSize: 14, marginTop: 6 },
  bucketTitle: { fontSize: 14, fontWeight: "800", color: COLORS.primaryDark, marginBottom: 8 },
  medRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: 9,
    borderTopWidth: 1,
    borderTopColor: COLORS.surfaceMuted,
    gap: 8,
  },
  medName: { fontSize: 15, fontWeight: "700", color: COLORS.text, marginTop: 4 },
  muted: { ...TYPOGRAPHY.bodyMuted, fontSize: 13, marginTop: 2 },
  docQBox: {
    backgroundColor: COLORS.primarySoft,
    borderRadius: RADIUS.sm,
    paddingHorizontal: 10,
    paddingVertical: 8,
    marginTop: 8,
    borderWidth: 1,
    borderColor: COLORS.primaryLight,
  },
  docQ: { fontSize: 13, fontWeight: "600", color: COLORS.primaryDark },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
});

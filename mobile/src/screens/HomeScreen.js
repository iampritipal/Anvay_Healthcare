// HomeScreen.js — Screen 2: Elderly Simple Mode + Today's Confirmed Routine & Alerts
import React, { useCallback, useEffect, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { apiRequest } from "../api";
import { Badge, Card, PrimaryButton, SectionTitle } from "../components";
import { t } from "../strings";
import { BUCKET_LABELS, COLORS } from "../theme";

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

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={<RefreshControl refreshing={loading} onRefresh={load} />}
    >
      <Text style={styles.greeting}>Hello, {user.name.split(" ")[0]}</Text>
      <Text style={styles.sub}>
        {user.role === "caregiver"
          ? "Caregiver View — showing only patient-permitted records"
          : "Your verified daily care summary"}
      </Text>

      {error ? (
        <Card style={{ borderColor: COLORS.dangerBorder, backgroundColor: COLORS.dangerBg }}>
          <Text style={{ color: COLORS.danger, fontWeight: "700" }}>{error}</Text>
        </Card>
      ) : null}

      {/* Top 3 Big Accessible Action Buttons (Elderly Simple Mode) */}
      <View style={styles.quickGrid}>
        <TouchableOpacity
          style={[styles.bigAction, { backgroundColor: COLORS.primary }]}
          onPress={() => onNavigate("upload")}
        >
          <Text style={styles.bigActionText}>{t(lang, "btnUpload")}</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.bigAction, { backgroundColor: "#0369A1" }]}
          onPress={() => onNavigate("upload")}
        >
          <Text style={styles.bigActionText}>{t(lang, "btnVerbal")}</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.bigAction, { backgroundColor: COLORS.danger }]}
          onPress={() => onNavigate("qa")}
        >
          <Text style={styles.bigActionText}>{t(lang, "btnUnwell")}</Text>
        </TouchableOpacity>
      </View>

      {/* Alert Banners */}
      {data && data.pending_verification_count > 0 ? (
        <TouchableOpacity onPress={() => onNavigate("upload")}>
          <Card style={styles.warnCard}>
            <Badge label="Action Needed" tone="warning" />
            <Text style={styles.warnText}>
              {data.pending_verification_count} {t(lang, "pendingBanner")}
            </Text>
          </Card>
        </TouchableOpacity>
      ) : null}

      {data && data.unresolved_conflict_count > 0 ? (
        <TouchableOpacity onPress={() => onNavigate("care")}>
          <Card style={styles.dangerCard}>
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
            <Card key={c.id} style={{ borderLeftWidth: 4, borderLeftColor: c.severity === "high" ? COLORS.danger : COLORS.warning }}>
              <View style={styles.rowBetween}>
                <Badge label={c.conflict_type.replace(/_/g, " ")} tone={c.severity === "high" ? "danger" : "warning"} />
                <Badge label={c.severity.toUpperCase()} tone={c.severity === "high" ? "danger" : "warning"} />
              </View>
              <Text style={styles.medName}>{c.title}</Text>
              <Text style={styles.muted}>{c.explanation}</Text>
              <Text style={styles.docQ}>Ask doctor: "{c.doctor_question}"</Text>
            </Card>
          ))}
        </>
      ) : null}

      {/* Today's Confirmed Medicine Routine */}
      <SectionTitle>{t(lang, "todayMeds")}</SectionTitle>
      {routineEntries.length === 0 ? (
        <Card>
          <Text style={styles.muted}>{t(lang, "noMedsYet")}</Text>
          <View style={{ height: 10 }} />
          <PrimaryButton title={t(lang, "btnUpload")} onPress={() => onNavigate("upload")} />
        </Card>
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
                {m.is_unknown_salt ? <Badge label="Verify Salt" tone="warning" /> : <Badge label={`Doc #${m.source_document_id}`} tone="teal" />}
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
            <Card key={fu.item_id}>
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
  container: { padding: 16, paddingBottom: 32 },
  greeting: { fontSize: 24, fontWeight: "900", color: COLORS.text },
  sub: { fontSize: 13, color: COLORS.textMuted, marginBottom: 14 },
  quickGrid: { flexDirection: "row", gap: 8, marginBottom: 14, flexWrap: "wrap" },
  bigAction: {
    flex: 1,
    minWidth: 100,
    borderRadius: 14,
    paddingVertical: 14,
    paddingHorizontal: 10,
    alignItems: "center",
    justifyContent: "center",
  },
  bigActionText: { color: "#FFFFFF", fontSize: 13, fontWeight: "800", textAlign: "center" },
  warnCard: { backgroundColor: COLORS.warningBg, borderColor: COLORS.warningBorder },
  warnText: { color: COLORS.warning, fontWeight: "700", fontSize: 14, marginTop: 6 },
  dangerCard: { backgroundColor: COLORS.dangerBg, borderColor: COLORS.dangerBorder },
  dangerText: { color: COLORS.danger, fontWeight: "700", fontSize: 14, marginTop: 6 },
  bucketTitle: { fontSize: 14, fontWeight: "800", color: COLORS.primaryDark, marginBottom: 8 },
  medRow: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingVertical: 8,
    borderTopWidth: 1,
    borderTopColor: "#F1F5F9",
    gap: 8,
  },
  medName: { fontSize: 15, fontWeight: "700", color: COLORS.text, marginTop: 4 },
  muted: { fontSize: 13, color: COLORS.textMuted, marginTop: 2 },
  docQ: { fontSize: 13, fontWeight: "600", color: COLORS.primaryDark, marginTop: 6, fontStyle: "italic" },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
});

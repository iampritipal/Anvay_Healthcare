// HomeScreen.js — Screen 2: Sky-blue, lime & black schedule-first dashboard
// Features a horizontal week strip + "Coming up" grid + calm grouped medicine cards
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { apiRequest } from "../api";
import { Badge, Card, EmptyState, SectionTitle, StatusBanner } from "../components";
import { t } from "../strings";
import { BUCKET_LABELS, COLORS, RADIUS, SHADOW, TYPOGRAPHY } from "../theme";

function buildWeekStrip() {
  const days = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
  const now = new Date();
  const out = [];
  for (let i = -2; i <= 4; i++) {
    const d = new Date(now);
    d.setDate(now.getDate() + i);
    out.push({
      key: d.toISOString().slice(0, 10),
      day: days[d.getDay()],
      date: d.getDate(),
      isToday: i === 0,
    });
  }
  return out;
}

export default function HomeScreen({ user, lang, onNavigate }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const week = useMemo(() => buildWeekStrip(), []);
  const [selectedDay, setSelectedDay] = useState(() => week.find((w) => w.isToday)?.key || week[0].key);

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
      {/* Top Greeting */}
      <View style={styles.heroHeader}>
        <Text style={styles.subLabel}>
          {user.role === "caregiver" ? "Caregiver View" : "Daily Care Schedule"}
        </Text>
        <Text style={styles.greeting}>Hello, {user.name.split(" ")[0]}</Text>
      </View>

      {/* Horizontal Date Strip (black pill for active day) */}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.dateStrip}>
        {week.map((item) => {
          const active = item.key === selectedDay;
          return (
            <TouchableOpacity
              key={item.key}
              activeOpacity={0.8}
              onPress={() => setSelectedDay(item.key)}
              accessibilityRole="button"
              accessibilityLabel={`${item.day} ${item.date}`}
              style={[styles.datePill, active && styles.datePillActive]}
            >
              <Text style={[styles.dateDay, active && styles.dateDayActive]}>{item.day}</Text>
              <Text style={[styles.dateNum, active && styles.dateNumActive]}>{item.date}</Text>
              {item.isToday ? <View style={[styles.todayDot, active && { backgroundColor: COLORS.accentLime }]} /> : null}
            </TouchableOpacity>
          );
        })}
      </ScrollView>

      <StatusBanner tone="danger" message={error} />

      {/* "Coming up" 2-Column Highlight Grid (Sky Blue + Lime + Black cards) */}
      <SectionTitle>Coming up</SectionTitle>
      <View style={styles.gridRow}>
        <TouchableOpacity
          activeOpacity={0.85}
          style={[styles.featureTile, { backgroundColor: COLORS.inkBlack }]}
          onPress={() => onNavigate("upload")}
        >
          <View style={[styles.tileTag, { backgroundColor: COLORS.accentLime }]}>
            <Text style={[styles.tileTagText, { color: COLORS.inkBlack }]}>
              {data ? data.pending_verification_count : 0} pending
            </Text>
          </View>
          <Text style={[styles.tileTitle, { color: "#FFFFFF" }]}>{t(lang, "btnUpload")}</Text>
          <Text style={[styles.tileSub, { color: "#B8C4D0" }]}>Verify before active</Text>
        </TouchableOpacity>

        <TouchableOpacity
          activeOpacity={0.85}
          style={[styles.featureTile, { backgroundColor: COLORS.primary }]}
          onPress={() => onNavigate("care")}
        >
          <View style={[styles.tileTag, { backgroundColor: "#FFFFFF" }]}>
            <Text style={[styles.tileTagText, { color: COLORS.primaryDark }]}>
              {data ? data.unresolved_conflict_count : 0} alerts
            </Text>
          </View>
          <Text style={[styles.tileTitle, { color: "#FFFFFF" }]}>Visit Card</Text>
          <Text style={[styles.tileSub, { color: "#DCEEFF" }]}>1-page doctor summary</Text>
        </TouchableOpacity>
      </View>

      <View style={styles.gridRow}>
        <TouchableOpacity
          activeOpacity={0.85}
          style={[styles.featureTile, { backgroundColor: COLORS.accentLime }]}
          onPress={() => onNavigate("upload")}
        >
          <Text style={[styles.tileTitle, { color: COLORS.inkBlack }]}>{t(lang, "btnVerbal")}</Text>
          <Text style={[styles.tileSub, { color: "#364A09" }]}>Log doctor's advice</Text>
        </TouchableOpacity>

        <TouchableOpacity
          activeOpacity={0.85}
          style={[styles.featureTile, { backgroundColor: COLORS.dangerBg, borderWidth: 1, borderColor: COLORS.dangerBorder }]}
          onPress={() => onNavigate("qa")}
        >
          <Text style={[styles.tileTitle, { color: COLORS.danger }]}>{t(lang, "btnUnwell")}</Text>
          <Text style={[styles.tileSub, { color: "#8C2D2D" }]}>Instant safety check</Text>
        </TouchableOpacity>
      </View>

      {/* Active Safety Alerts */}
      {data && data.active_conflicts && data.active_conflicts.length > 0 ? (
        <>
          <SectionTitle>Safety Alerts</SectionTitle>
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
      <SectionTitle
        right={<Badge label={`${totalActiveMeds} doses`} tone="teal" />}
      >
        {t(lang, "todayMeds")}
      </SectionTitle>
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
            <Card key={fu.item_id} style={{ backgroundColor: COLORS.primarySoft, borderColor: COLORS.primaryLight }}>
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
  heroHeader: { marginBottom: 12 },
  subLabel: { fontSize: 12.5, fontWeight: "700", color: COLORS.primaryDark },
  greeting: { ...TYPOGRAPHY.h1, fontSize: 27, marginTop: 2 },
  dateStrip: { gap: 8, paddingVertical: 6, marginBottom: 8 },
  datePill: {
    width: 58,
    minHeight: 74,
    borderRadius: RADIUS.lg,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    alignItems: "center",
    justifyContent: "center",
    paddingVertical: 10,
    ...SHADOW,
  },
  datePillActive: {
    backgroundColor: COLORS.inkBlack,
    borderColor: COLORS.inkBlack,
  },
  dateDay: { fontSize: 11.5, fontWeight: "600", color: COLORS.textLight },
  dateDayActive: { color: "#CBD5E1" },
  dateNum: { fontSize: 18, fontWeight: "900", color: COLORS.inkBlack, marginTop: 2 },
  dateNumActive: { color: "#FFFFFF" },
  todayDot: { width: 5, height: 5, borderRadius: 3, backgroundColor: COLORS.primary, marginTop: 4 },
  gridRow: { flexDirection: "row", gap: 10, marginBottom: 10 },
  featureTile: {
    flex: 1,
    minHeight: 112,
    borderRadius: RADIUS.xl,
    padding: 15,
    justifyContent: "space-between",
    ...SHADOW,
  },
  tileTag: {
    alignSelf: "flex-start",
    paddingHorizontal: 9,
    paddingVertical: 4,
    borderRadius: RADIUS.pill,
    marginBottom: 8,
  },
  tileTagText: { fontSize: 11, fontWeight: "800" },
  tileTitle: { fontSize: 15, fontWeight: "900", lineHeight: 20 },
  tileSub: { fontSize: 12, fontWeight: "600", marginTop: 3 },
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

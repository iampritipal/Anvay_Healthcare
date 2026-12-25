// TimelineLabsScreen.js — Screen 4: Unified Chronological Timeline + Multi-Lab Trends & Explainer
import React, { useCallback, useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import * as Speech from "expo-speech";
import { apiRequest } from "../api";
import { Badge, Card, OutlineButton, SectionTitle } from "../components";
import { t } from "../strings";
import { COLORS } from "../theme";

export default function TimelineLabsScreen({ user, lang }) {
  const [view, setView] = useState("timeline"); // "timeline" | "labs"
  const [timeline, setTimeline] = useState([]);
  const [trends, setTrends] = useState([]);
  const [explanations, setExplanations] = useState({});
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const [tl, tr] = await Promise.all([
        apiRequest("/timeline"),
        apiRequest("/labs/trends").catch(() => []),
      ]);
      setTimeline(tl);
      setTrends(tr);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function togglePrivacy(docId, currentPrivate) {
    try {
      await apiRequest(`/documents/${docId}/privacy`, {
        method: "PATCH",
        body: JSON.stringify({ is_private: !currentPrivate }),
      });
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function explainLab(itemId) {
    try {
      const res = await apiRequest(`/labs/${itemId}/explain`, {
        method: "POST",
        body: JSON.stringify({ lang }),
      });
      setExplanations((prev) => ({ ...prev, [itemId]: res.explanation }));
    } catch (err) {
      setError(err.message);
    }
  }

  function speakText(text) {
    const langCode = lang === "hi" ? "hi-IN" : lang === "gu" ? "gu-IN" : "en-IN";
    Speech.stop();
    Speech.speak(text, { language: langCode });
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.heading}>History & Lab Trends</Text>
      <Text style={styles.muted}>Connected across hospitals, labs, and dates—with objective reference ranges.</Text>

      <View style={styles.modeRow}>
        <TouchableOpacity
          style={[styles.modeTab, view === "timeline" && styles.modeTabActive]}
          onPress={() => setView("timeline")}
        >
          <Text style={[styles.modeText, view === "timeline" && styles.modeTextActive]}>
            My Timeline ({timeline.length})
          </Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.modeTab, view === "labs" && styles.modeTabActive]}
          onPress={() => setView("labs")}
        >
          <Text style={[styles.modeText, view === "labs" && styles.modeTextActive]}>
            Lab Trends ({trends.length})
          </Text>
        </TouchableOpacity>
      </View>

      {error ? (
        <Card style={{ backgroundColor: COLORS.dangerBg, borderColor: COLORS.dangerBorder }}>
          <Text style={{ color: COLORS.danger, fontWeight: "700" }}>{error}</Text>
        </Card>
      ) : null}

      {view === "timeline" ? (
        timeline.length === 0 ? (
          <Card>
            <Text style={styles.muted}>No records yet. Upload a prescription, lab report, or log a symptom.</Text>
          </Card>
        ) : (
          timeline.map((e) => (
            <Card key={e.entry_id} style={e.is_urgent ? { borderLeftWidth: 4, borderLeftColor: COLORS.danger } : null}>
              <View style={styles.rowBetween}>
                <Badge
                  label={e.entry_type.replace("_", " ")}
                  tone={e.is_urgent ? "danger" : e.entry_type === "lab_report" ? "info" : "teal"}
                />
                <Text style={styles.dateText}>{e.event_date}</Text>
              </View>
              <Text style={styles.title}>{e.title}</Text>
              <Text style={styles.muted}>{e.subtitle} • {e.badge}</Text>

              {user.role === "patient" && e.document_id ? (
                <View style={styles.footerRow}>
                  <Badge label={e.is_private ? "Private (Hidden from Family)" : "Shared with Family"} tone={e.is_private ? "warning" : "success"} />
                  <TouchableOpacity onPress={() => togglePrivacy(e.document_id, e.is_private)}>
                    <Text style={styles.toggleLink}>{e.is_private ? "Make Shared" : "Make Private"}</Text>
                  </TouchableOpacity>
                </View>
              ) : null}
            </Card>
          ))
        )
      ) : trends.length === 0 ? (
        <Card>
          <Text style={styles.muted}>No confirmed lab results yet. Confirm extracted lab reports to see trends over time.</Text>
        </Card>
      ) : (
        trends.map((tr) => {
          const latestPoint = tr.readings[tr.readings.length - 1];
          const statusTone =
            tr.latest_range_status === "within_range"
              ? "success"
              : tr.latest_range_status === "unknown"
              ? "info"
              : "warning";

          return (
            <Card key={tr.test_name}>
              <View style={styles.rowBetween}>
                <Text style={styles.title}>{tr.test_name}</Text>
                <Badge label={tr.latest_range_status.replace("_", " ")} tone={statusTone} />
              </View>
              <Text style={styles.bigVal}>
                {tr.latest_value} {tr.unit}
              </Text>
              <Text style={styles.muted}>
                Ref: {tr.reference_range || "Not listed"} • Latest: {tr.latest_date}
              </Text>
              {tr.delta_summary ? (
                <Text style={styles.deltaText}>Change: {tr.delta_summary}</Text>
              ) : null}

              <SectionTitle>History ({tr.readings.length})</SectionTitle>
              {tr.readings.map((p) => (
                <View key={p.item_id} style={styles.pointRow}>
                  <Text style={styles.pointText}>
                    {p.doc_date} ({p.lab_name || p.document_title})
                  </Text>
                  <Text style={styles.pointVal}>
                    {p.value_raw} {p.unit}
                  </Text>
                </View>
              ))}

              <View style={{ height: 10 }} />
              <View style={styles.btnRow}>
                <OutlineButton
                  title="Explain Simply"
                  onPress={() => explainLab(latestPoint.item_id)}
                  style={{ flex: 1 }}
                />
                {explanations[latestPoint.item_id] ? (
                  <OutlineButton
                    title={t(lang, "readAloud")}
                    onPress={() => speakText(explanations[latestPoint.item_id])}
                    style={{ flex: 1 }}
                  />
                ) : null}
              </View>

              {explanations[latestPoint.item_id] ? (
                <View style={styles.explainBox}>
                  <Text style={styles.explainText}>{explanations[latestPoint.item_id]}</Text>
                </View>
              ) : null}

              <Text style={styles.docQ}>Ask doctor: "{tr.doctor_question}"</Text>
            </Card>
          );
        })
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, paddingBottom: 32 },
  heading: { fontSize: 22, fontWeight: "900", color: COLORS.text },
  muted: { fontSize: 13, color: COLORS.textMuted, marginTop: 2 },
  modeRow: { flexDirection: "row", gap: 8, marginTop: 14, marginBottom: 12 },
  modeTab: { flex: 1, paddingVertical: 10, borderRadius: 10, backgroundColor: "#E2E8F0", alignItems: "center" },
  modeTabActive: { backgroundColor: COLORS.primary },
  modeText: { fontSize: 13, fontWeight: "700", color: COLORS.textMuted },
  modeTextActive: { color: "#FFFFFF" },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  dateText: { fontSize: 12, color: COLORS.textLight, fontWeight: "600" },
  title: { fontSize: 16, fontWeight: "800", color: COLORS.text, marginTop: 6 },
  bigVal: { fontSize: 24, fontWeight: "900", color: COLORS.primaryDark, marginTop: 6 },
  deltaText: { fontSize: 13, fontWeight: "700", color: COLORS.info, marginTop: 4 },
  footerRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginTop: 10 },
  toggleLink: { fontSize: 12, fontWeight: "700", color: COLORS.primary, textDecorationLine: "underline" },
  pointRow: { flexDirection: "row", justifyContent: "space-between", paddingVertical: 4, borderTopWidth: 1, borderTopColor: "#F1F5F9" },
  pointText: { fontSize: 13, color: COLORS.textMuted },
  pointVal: { fontSize: 13, fontWeight: "700", color: COLORS.text },
  btnRow: { flexDirection: "row", gap: 8 },
  explainBox: { backgroundColor: COLORS.primarySoft, borderRadius: 10, padding: 10, marginTop: 8, borderWidth: 1, borderColor: COLORS.primaryLight },
  explainText: { fontSize: 13, color: COLORS.text, lineHeight: 19 },
  docQ: { fontSize: 12, fontWeight: "600", color: COLORS.primaryDark, marginTop: 8, fontStyle: "italic" },
});

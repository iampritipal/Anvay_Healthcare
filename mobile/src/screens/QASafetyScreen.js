// QASafetyScreen.js — Screen 5: Grounded Multilingual Q&A + Red-Flag Symptom Escalation
import React, { useState } from "react";
import { Linking, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import * as Speech from "expo-speech";
import { apiRequest } from "../api";
import { Badge, Card, OutlineButton, PrimaryButton, SectionTitle } from "../components";
import { t } from "../strings";
import { COLORS } from "../theme";

export default function QASafetyScreen({ lang }) {
  const [symptomText, setSymptomText] = useState("");
  const [symptomResult, setSymptomResult] = useState(null);
  const [question, setQuestion] = useState("");
  const [qaResult, setQaResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function handleLogSymptom() {
    if (!symptomText.trim()) return;
    setBusy(true);
    setError("");
    try {
      const res = await apiRequest("/symptoms/log", {
        method: "POST",
        body: JSON.stringify({ symptom_text: symptomText.trim(), lang }),
      });
      setSymptomResult(res);
      setSymptomText("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleAskQA() {
    if (!question.trim()) return;
    setBusy(true);
    setError("");
    try {
      const res = await apiRequest("/qa/ask", {
        method: "POST",
        body: JSON.stringify({ question: question.trim(), lang }),
      });
      setQaResult(res);
      setQuestion("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function speak(text) {
    const langCode = lang === "hi" ? "hi-IN" : lang === "gu" ? "gu-IN" : "en-IN";
    Speech.stop();
    Speech.speak(text, { language: langCode });
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.heading}>Ask Anvay & Symptom Safety</Text>
      <Text style={styles.muted}>Emergency symptoms trigger deterministic safety alerts immediately—never AI guessing.</Text>

      {error ? (
        <Card style={{ backgroundColor: COLORS.dangerBg, borderColor: COLORS.dangerBorder }}>
          <Text style={{ color: COLORS.danger, fontWeight: "700" }}>{error}</Text>
        </Card>
      ) : null}

      {/* Section A: Symptom Check-In */}
      <SectionTitle>Symptom Check-In</SectionTitle>
      <Card>
        <TextInput
          style={[styles.input, { height: 74, textAlignVertical: "top" }]}
          value={symptomText}
          onChangeText={setSymptomText}
          multiline
          placeholder={t(lang, "symptomPlaceholder")}
        />
        <View style={{ height: 10 }} />
        <PrimaryButton
          title={busy ? "Checking safely..." : t(lang, "logSymptom")}
          color={COLORS.danger}
          disabled={busy}
          onPress={handleLogSymptom}
        />
      </Card>

      {symptomResult ? (
        <Card
          style={
            symptomResult.is_red_flag
              ? { backgroundColor: COLORS.dangerBg, borderColor: COLORS.dangerBorder, borderWidth: 2 }
              : { backgroundColor: COLORS.successBg, borderColor: COLORS.success }
          }
        >
          <Badge
            label={symptomResult.is_red_flag ? t(lang, "emergencyTitle") : "Symptom Logged Safely"}
            tone={symptomResult.is_red_flag ? "danger" : "success"}
          />
          <Text style={[styles.resultText, symptomResult.is_red_flag && { color: COLORS.danger, fontWeight: "800" }]}>
            {symptomResult.guidance}
          </Text>
          {symptomResult.matched_rule ? (
            <Text style={styles.ruleMeta}>Safety Rule Triggered: {symptomResult.matched_rule}</Text>
          ) : null}
          {symptomResult.is_red_flag ? (
            <View style={{ marginTop: 10, gap: 8 }}>
              <PrimaryButton
                title="Call Emergency (108)"
                color={COLORS.danger}
                onPress={() => Linking.openURL("tel:108")}
              />
              {symptomResult.emergency_contact_phone ? (
                <OutlineButton
                  title={`${t(lang, "callFamily")} (${symptomResult.emergency_contact_name || "Family"})`}
                  color={COLORS.danger}
                  onPress={() => Linking.openURL(`tel:${symptomResult.emergency_contact_phone}`)}
                />
              ) : null}
              <Text style={styles.ruleMeta}>Live urgent alert pushed to Caregiver Dashboard.</Text>
            </View>
          ) : null}
        </Card>
      ) : null}

      {/* Section B: Grounded Multilingual Q&A */}
      <SectionTitle>Ask About Your Verified Records</SectionTitle>
      <Card>
        <TextInput
          style={[styles.input, { height: 74, textAlignVertical: "top" }]}
          value={question}
          onChangeText={setQuestion}
          multiline
          placeholder={t(lang, "askPlaceholder")}
        />
        <View style={{ height: 10 }} />
        <PrimaryButton
          title={busy ? "Finding cited answer..." : t(lang, "send")}
          disabled={busy}
          onPress={handleAskQA}
        />
      </Card>

      {qaResult ? (
        <Card
          style={
            qaResult.is_red_flag
              ? { backgroundColor: COLORS.dangerBg, borderColor: COLORS.dangerBorder, borderWidth: 2 }
              : { backgroundColor: COLORS.primarySoft, borderColor: COLORS.primaryLight }
          }
        >
          <View style={styles.rowBetween}>
            <Badge
              label={qaResult.is_red_flag ? "EMERGENCY INTERCEPT" : `Grounded (${qaResult.language.toUpperCase()})`}
              tone={qaResult.is_red_flag ? "danger" : "teal"}
            />
            <OutlineButton title={t(lang, "readAloud")} onPress={() => speak(qaResult.answer)} />
          </View>
          <Text style={styles.resultText}>{qaResult.answer}</Text>

          {qaResult.citations && qaResult.citations.length > 0 ? (
            <View style={styles.citeBox}>
              <Text style={styles.citeTitle}>Sources Used:</Text>
              {qaResult.citations.map((c) => (
                <Text key={c.document_id} style={styles.citeItem}>
                  • [Doc#{c.document_id}] {c.title} ({c.doc_date})
                </Text>
              ))}
            </View>
          ) : null}

          <Text style={styles.disclaimer}>{qaResult.disclaimer}</Text>
        </Card>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, paddingBottom: 32 },
  heading: { fontSize: 22, fontWeight: "900", color: COLORS.text },
  muted: { fontSize: 13, color: COLORS.textMuted, marginTop: 2, marginBottom: 8 },
  input: {
    backgroundColor: "#F8FAFC",
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: COLORS.text,
  },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  resultText: { fontSize: 14, color: COLORS.text, lineHeight: 21, marginTop: 10 },
  ruleMeta: { fontSize: 12, color: COLORS.danger, fontWeight: "600", marginTop: 6 },
  citeBox: { backgroundColor: "#FFFFFF", borderRadius: 8, padding: 8, marginTop: 10, borderWidth: 1, borderColor: COLORS.border },
  citeTitle: { fontSize: 12, fontWeight: "800", color: COLORS.text },
  citeItem: { fontSize: 12, color: COLORS.textMuted, marginTop: 2 },
  disclaimer: { fontSize: 11, color: COLORS.textLight, marginTop: 8, fontStyle: "italic" },
});

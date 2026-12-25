// VisitCardCaregiverScreen.js — Screen 6: 1-Page Printable Doctor Visit Card + Safety Profile + RBAC Caregiver Hub
import React, { useCallback, useEffect, useState } from "react";
import { Platform, ScrollView, StyleSheet, Switch, Text, TextInput, TouchableOpacity, View } from "react-native";
import { apiRequest } from "../api";
import { Badge, Card, OutlineButton, PrimaryButton, SectionTitle } from "../components";
import { t } from "../strings";
import { COLORS } from "../theme";

export default function VisitCardCaregiverScreen({ user, lang }) {
  const [subTab, setSubTab] = useState(user.role === "caregiver" ? "caregiver" : "visit");
  const [card, setCard] = useState(null);
  const [cgDash, setCgDash] = useState(null);
  const [perms, setPerms] = useState([]);
  const [profAge, setProfAge] = useState("");
  const [profConditions, setProfConditions] = useState("");
  const [profAllergies, setProfAllergies] = useState("");
  const [profContactName, setProfContactName] = useState("");
  const [profContactPhone, setProfContactPhone] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const [vc, cg, pm, prof] = await Promise.all([
        apiRequest("/visit-card"),
        apiRequest("/caregiver/dashboard"),
        apiRequest("/caregiver/permissions"),
        apiRequest("/profile"),
      ]);
      setCard(vc);
      setCgDash(cg);
      setPerms(pm);
      setProfAge(prof.age ? String(prof.age) : "");
      setProfConditions((prof.chronic_conditions || []).join(", "));
      setProfAllergies((prof.allergies || []).join(", "));
      setProfContactName(prof.emergency_contact_name || "");
      setProfContactPhone(prof.emergency_contact_phone || "");
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function saveProfile() {
    setError("");
    setNotice("");
    try {
      await apiRequest("/profile", {
        method: "PUT",
        body: JSON.stringify({
          age: profAge.trim() ? parseInt(profAge.trim(), 10) : null,
          chronic_conditions: profConditions.split(",").map((s) => s.trim()).filter(Boolean),
          allergies: profAllergies.split(",").map((s) => s.trim()).filter(Boolean),
          emergency_contact_name: profContactName.trim() || null,
          emergency_contact_phone: profContactPhone.trim() || null,
        }),
      });
      setNotice("Safety profile saved! Allergy checks & Visit Card updated.");
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function togglePermission(row, field) {
    setNotice("");
    setError("");
    try {
      const updated = await apiRequest("/caregiver/permissions", {
        method: "PUT",
        body: JSON.stringify({
          caregiver_email: row.caregiver_email,
          can_view_meds: field === "can_view_meds" ? !row.can_view_meds : row.can_view_meds,
          can_view_labs: field === "can_view_labs" ? !row.can_view_labs : row.can_view_labs,
          can_view_conflicts: field === "can_view_conflicts" ? !row.can_view_conflicts : row.can_view_conflicts,
          can_view_private_docs: field === "can_view_private_docs" ? !row.can_view_private_docs : row.can_view_private_docs,
          can_upload_verify: field === "can_upload_verify" ? !row.can_upload_verify : row.can_upload_verify,
        }),
      });
      setPerms((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setNotice("Privacy permissions updated in backend RBAC.");
    } catch (err) {
      setError(err.message);
    }
  }

  function handlePrint() {
    if (Platform.OS === "web" && typeof window !== "undefined") {
      window.print();
    } else {
      setNotice("Tip: Open Anvay in your browser (Expo Web) to print or save as a 1-page PDF.");
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.heading}>{t(lang, "careHeading")}</Text>

      <View style={styles.modeRow}>
        <TouchableOpacity
          style={[styles.modeTab, subTab === "visit" && styles.modeTabActive]}
          onPress={() => setSubTab("visit")}
        >
          <Text style={[styles.modeText, subTab === "visit" && styles.modeTextActive]}>{t(lang, "visitCardTab")}</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.modeTab, subTab === "caregiver" && styles.modeTabActive]}
          onPress={() => setSubTab("caregiver")}
        >
          <Text style={[styles.modeText, subTab === "caregiver" && styles.modeTextActive]}>
            {t(lang, "caregiverTab")}
          </Text>
        </TouchableOpacity>
      </View>

      {error ? (
        <Card style={{ backgroundColor: COLORS.dangerBg, borderColor: COLORS.dangerBorder }}>
          <Text style={{ color: COLORS.danger, fontWeight: "700" }}>{error}</Text>
        </Card>
      ) : null}
      {notice ? <Text style={styles.okText}>{notice}</Text> : null}

      {subTab === "visit" && card ? (
        <>
          <PrimaryButton title={t(lang, "printCard")} onPress={handlePrint} style={{ marginBottom: 12 }} />
          <Card>
            <View style={styles.rowBetween}>
              <Text style={styles.bigName}>
                {card.patient_name}{card.age ? `, ${card.age} yrs` : ""}
              </Text>
              <Badge label="Auto-Generated" tone="teal" />
            </View>
            <Text style={styles.muted}>
              Conditions: {card.chronic_conditions.length ? card.chronic_conditions.join(", ") : "None listed"}
            </Text>
            <View style={{ marginTop: 8 }}>
              <Badge
                label={`Allergies: ${card.allergies.length ? card.allergies.join(", ") : "None listed"}`}
                tone={card.allergies.length ? "danger" : "success"}
              />
            </View>

            <SectionTitle>Active Confirmed Medicines ({card.active_medications.length})</SectionTitle>
            {card.active_medications.length === 0 ? (
              <Text style={styles.muted}>None confirmed yet.</Text>
            ) : (
              card.active_medications.map((m, idx) => (
                <Text key={idx} style={styles.bullet}>
                  • {m.brand_name} {m.dosage ? `(${m.dosage})` : ""} — {m.generic_salt || "Unverified salt"} — {m.plain_instructions}
                </Text>
              ))
            )}

            <SectionTitle>Prescription / Allergy Alerts ({card.unresolved_conflicts.length})</SectionTitle>
            {card.unresolved_conflicts.length === 0 ? (
              <Text style={styles.muted}>No active conflicts flagged.</Text>
            ) : (
              card.unresolved_conflicts.map((c) => (
                <Text key={c.id} style={[styles.bullet, { color: COLORS.danger, fontWeight: "600" }]}>
                  • [{c.severity.toUpperCase()}] {c.title}
                </Text>
              ))
            )}

            <SectionTitle>Key Lab Results ({card.key_lab_changes.length})</SectionTitle>
            {card.key_lab_changes.length === 0 ? (
              <Text style={styles.muted}>No confirmed lab results yet.</Text>
            ) : (
              card.key_lab_changes.map((l, idx) => (
                <Text key={idx} style={styles.bullet}>
                  • {l.test_name}: {l.latest_value} {l.unit} (Ref: {l.reference_range || "N/A"})
                  {l.delta_summary ? ` — ${l.delta_summary}` : ""}
                </Text>
              ))
            )}

            <SectionTitle>Questions for the Doctor</SectionTitle>
            {card.suggested_doctor_questions.length === 0 ? (
              <Text style={styles.muted}>No open questions yet.</Text>
            ) : (
              card.suggested_doctor_questions.map((q, idx) => (
                <Text key={idx} style={[styles.bullet, { color: COLORS.primaryDark, fontWeight: "600" }]}>
                  {idx + 1}. {q}
                </Text>
              ))
            )}
          </Card>
        </>
      ) : null}

      {subTab === "caregiver" && cgDash ? (
        <>
          <Card>
            <Text style={styles.cardHeading}>Live Caregiver Alerts</Text>
            {cgDash.urgent_alerts.length === 0 ? (
              <Text style={styles.muted}>Zero urgent red-flag alerts.</Text>
            ) : (
              cgDash.urgent_alerts.map((a) => (
                <View key={a.id} style={styles.alertBox}>
                  <Badge label="URGENT ALERT" tone="danger" />
                  <Text style={styles.alertText}>{a.symptom_text}</Text>
                  <Text style={styles.muted}>{a.matched_rule}</Text>
                </View>
              ))
            )}
            <View style={{ marginTop: 10 }}>
              <Text style={styles.muted}>
                Pending verifications: {cgDash.pending_verification_count} • Hidden private docs:{" "}
                {cgDash.hidden_private_doc_count}
              </Text>
            </View>
          </Card>

          <SectionTitle>{t(lang, "safetyProfile")}</SectionTitle>
          <Card>
            <Text style={styles.label}>Age</Text>
            <TextInput style={styles.input} value={profAge} onChangeText={setProfAge} keyboardType="numeric" placeholder="e.g., 62" />
            <Text style={styles.label}>Known Drug Allergies (comma-separated)</Text>
            <TextInput style={styles.input} value={profAllergies} onChangeText={setProfAllergies} placeholder="e.g., Penicillin, Sulfa" />
            <Text style={styles.label}>Chronic Conditions (comma-separated)</Text>
            <TextInput style={styles.input} value={profConditions} onChangeText={setProfConditions} placeholder="e.g., Type 2 Diabetes, Hypertension" />
            <Text style={styles.label}>Emergency Contact Name</Text>
            <TextInput style={styles.input} value={profContactName} onChangeText={setProfContactName} placeholder="e.g., Priya Sharma (Daughter)" />
            <Text style={styles.label}>Emergency Contact Phone</Text>
            <TextInput style={styles.input} value={profContactPhone} onChangeText={setProfContactPhone} keyboardType="phone-pad" placeholder="+91-98000-00001" />
            <View style={{ height: 12 }} />
            <PrimaryButton title={t(lang, "saveProfile")} onPress={saveProfile} />
          </Card>

          <SectionTitle>Granular RBAC Privacy Controls</SectionTitle>
          {perms.map((p) => (
            <Card key={p.id}>
              <Text style={styles.cardHeading}>
                {p.caregiver_name} ({p.caregiver_email})
              </Text>
              <Text style={styles.muted}>
                {user.role === "patient"
                  ? "Toggle exactly what your family member can access:"
                  : "Read-only — only the patient can change these permissions."}
              </Text>
              {[
                ["can_view_meds", "View Active Medicines"],
                ["can_view_labs", "View Lab Trends"],
                ["can_view_conflicts", "View Conflict & Allergy Alerts"],
                ["can_upload_verify", "Help Upload & Verify Docs"],
                ["can_view_private_docs", "View PRIVATE Documents"],
              ].map(([field, label]) => (
                <View key={field} style={styles.permRow}>
                  <Text style={[styles.permLabel, field === "can_view_private_docs" && { color: COLORS.warning, fontWeight: "700" }]}>
                    {label}
                  </Text>
                  <Switch
                    value={!!p[field]}
                    disabled={user.role !== "patient"}
                    onValueChange={() => togglePermission(p, field)}
                    trackColor={{ true: COLORS.primary }}
                  />
                </View>
              ))}
            </Card>
          ))}
          <OutlineButton title="Refresh Dashboard" onPress={load} />
        </>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 16, paddingBottom: 32 },
  heading: { fontSize: 22, fontWeight: "900", color: COLORS.text },
  modeRow: { flexDirection: "row", gap: 8, marginTop: 12, marginBottom: 12 },
  modeTab: { flex: 1, paddingVertical: 10, borderRadius: 10, backgroundColor: "#E2E8F0", alignItems: "center" },
  modeTabActive: { backgroundColor: COLORS.primary },
  modeText: { fontSize: 13, fontWeight: "700", color: COLORS.textMuted },
  modeTextActive: { color: "#FFFFFF" },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  bigName: { fontSize: 20, fontWeight: "900", color: COLORS.text },
  cardHeading: { fontSize: 15, fontWeight: "800", color: COLORS.text, marginBottom: 4 },
  muted: { fontSize: 13, color: COLORS.textMuted, marginTop: 2 },
  label: { fontSize: 12, fontWeight: "700", color: COLORS.textMuted, marginTop: 10, marginBottom: 4 },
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
  bullet: { fontSize: 13, color: COLORS.text, lineHeight: 20, marginBottom: 4 },
  okText: { color: COLORS.success, fontWeight: "700", fontSize: 13, marginBottom: 8 },
  alertBox: { backgroundColor: COLORS.dangerBg, borderRadius: 10, padding: 10, marginTop: 8, borderWidth: 1, borderColor: COLORS.dangerBorder },
  alertText: { fontSize: 14, fontWeight: "800", color: COLORS.danger, marginTop: 4 },
  permRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", paddingVertical: 8, borderTopWidth: 1, borderTopColor: "#F1F5F9" },
  permLabel: { fontSize: 14, color: COLORS.text },
});

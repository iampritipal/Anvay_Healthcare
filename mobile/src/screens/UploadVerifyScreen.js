// UploadVerifyScreen.js — Screen 3: Document Upload, Verbal Notes, & Human Verification Queue
import React, { useCallback, useEffect, useState } from "react";
import { Linking, Platform, ScrollView, StyleSheet, Switch, Text, TextInput, TouchableOpacity, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { apiRequest, getProtectedFileUrl } from "../api";
import { Badge, Card, OutlineButton, PrimaryButton, SectionTitle } from "../components";
import { COLORS } from "../theme";

export default function UploadVerifyScreen({ user }) {
  const [mode, setMode] = useState("upload"); // "upload" | "verbal"
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState("prescription");
  const [sourceName, setSourceName] = useState("");
  const [noteText, setNoteText] = useState("");
  const [isPrivate, setIsPrivate] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [pending, setPending] = useState([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const loadPending = useCallback(async () => {
    try {
      const items = await apiRequest("/items/pending");
      setPending(items);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    loadPending();
  }, [loadPending]);

  async function pickFile() {
    setError("");
    const result = await DocumentPicker.getDocumentAsync({
      type: ["image/jpeg", "image/png", "image/webp", "application/pdf"],
      copyToCacheDirectory: true,
    });
    if (!result.canceled && result.assets && result.assets.length > 0) {
      setSelectedFile(result.assets[0]);
      if (!title) {
        setTitle(result.assets[0].name.replace(/\.[^.]+$/, ""));
      }
    }
  }

  async function handleUpload() {
    if (!selectedFile) {
      setError("Please pick a prescription/lab image or PDF first.");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const form = new FormData();
      if (Platform.OS === "web" && selectedFile.file) {
        form.append("file", selectedFile.file);
      } else {
        form.append("file", {
          uri: selectedFile.uri,
          name: selectedFile.name || "document.jpg",
          type: selectedFile.mimeType || "image/jpeg",
        });
      }
      form.append("title", title.trim() || "Medical Document");
      form.append("doc_type", docType);
      form.append("source_name", sourceName.trim());
      form.append("is_private", String(isPrivate));

      const doc = await apiRequest("/documents/upload", { method: "POST", body: form });
      setMessage(`Extracted ${doc.item_count} items into the Verification Queue below. Please confirm before adding to your routine.`);
      setSelectedFile(null);
      setTitle("");
      setSourceName("");
      await loadPending();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleVerbalNote() {
    if (!noteText.trim()) {
      setError("Enter the doctor's verbal advice first.");
      return;
    }
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const doc = await apiRequest("/documents/verbal-note", {
        method: "POST",
        body: JSON.stringify({
          title: title.trim() || "Doctor Verbal Advice",
          note_text: noteText.trim(),
          source_name: sourceName.trim() || "Clinic Visit",
          is_private: isPrivate,
        }),
      });
      setMessage(`Saved verbal note (${doc.item_count} items queued for confirmation).`);
      setNoteText("");
      setTitle("");
      await loadPending();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function verifyItem(itemId, action) {
    setError("");
    try {
      await apiRequest(`/items/${itemId}/verify`, {
        method: "POST",
        body: JSON.stringify({ action }),
      });
      setMessage(action === "confirm" ? "Confirmed! Conflict & allergy safety checks ran automatically." : "Item rejected.");
      await loadPending();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.heading}>Upload & Verification Queue</Text>
      <Text style={styles.muted}>Nothing enters your active routine until you confirm it.</Text>

      <View style={styles.modeRow}>
        <TouchableOpacity
          style={[styles.modeTab, mode === "upload" && styles.modeTabActive]}
          onPress={() => setMode("upload")}
        >
          <Text style={[styles.modeText, mode === "upload" && styles.modeTextActive]}>Document / Photo</Text>
        </TouchableOpacity>
        <TouchableOpacity
          style={[styles.modeTab, mode === "verbal" && styles.modeTabActive]}
          onPress={() => setMode("verbal")}
        >
          <Text style={[styles.modeText, mode === "verbal" && styles.modeTextActive]}>Verbal Note</Text>
        </TouchableOpacity>
      </View>

      <Card>
        <Text style={styles.label}>Title</Text>
        <TextInput
          style={styles.input}
          value={title}
          onChangeText={setTitle}
          placeholder="e.g., March Heart Clinic Rx"
        />

        {mode === "upload" ? (
          <>
            <Text style={styles.label}>Document Type</Text>
            <View style={styles.typeRow}>
              {["prescription", "lab_report", "discharge"].map((dt) => (
                <TouchableOpacity
                  key={dt}
                  style={[styles.typeChip, docType === dt && styles.typeChipActive]}
                  onPress={() => setDocType(dt)}
                >
                  <Text style={[styles.typeChipText, docType === dt && styles.typeChipTextActive]}>
                    {dt.replace("_", " ")}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
            <Text style={styles.label}>Hospital / Lab Name (optional)</Text>
            <TextInput
              style={styles.input}
              value={sourceName}
              onChangeText={setSourceName}
              placeholder="e.g., City Heart Clinic / Thyrocare"
            />
            <View style={{ height: 10 }} />
            <OutlineButton
              title={selectedFile ? `Selected: ${selectedFile.name}` : "Choose Image or PDF"}
              onPress={pickFile}
            />
          </>
        ) : (
          <>
            <Text style={styles.label}>What did the doctor say verbally?</Text>
            <TextInput
              style={[styles.input, { height: 96, textAlignVertical: "top" }]}
              value={noteText}
              onChangeText={setNoteText}
              multiline
              placeholder="e.g., Reduce salt, walk 20 mins daily, repeat KFT after 10 days..."
            />
          </>
        )}

        {user.role === "patient" ? (
          <View style={styles.switchRow}>
            <Text style={styles.label}>Mark as Private (hide from caregivers)</Text>
            <Switch value={isPrivate} onValueChange={setIsPrivate} trackColor={{ true: COLORS.primary }} />
          </View>
        ) : null}

        {error ? <Text style={styles.errorText}>{error}</Text> : null}
        {message ? <Text style={styles.okText}>{message}</Text> : null}

        <View style={{ height: 12 }} />
        <PrimaryButton
          title={busy ? "Analyzing safely..." : mode === "upload" ? "Upload & Extract Safely" : "Extract from Verbal Note"}
          disabled={busy}
          onPress={mode === "upload" ? handleUpload : handleVerbalNote}
        />
      </Card>

      <SectionTitle>Pending Human Verification ({pending.length})</SectionTitle>
      {pending.length === 0 ? (
        <Card>
          <Text style={styles.muted}>All caught up! Zero unverified items waiting.</Text>
        </Card>
      ) : (
        pending.map((item) => (
          <Card key={item.id} style={item.confidence < 0.8 ? { borderColor: COLORS.warningBorder, borderWidth: 1.5 } : null}>
            <View style={styles.rowBetween}>
              <Badge label={item.item_type.replace("_", " ")} tone="teal" />
              <Badge
                label={`${Math.round(item.confidence * 100)}% confidence${item.confidence < 0.8 ? " • Check!" : ""}`}
                tone={item.confidence < 0.8 ? "warning" : "success"}
              />
            </View>
            <Text style={styles.itemTitle}>
              {item.structured.brand_name || item.structured.test_name || item.structured.task || "Extracted Item"}
              {item.structured.dosage ? ` — ${item.structured.dosage}` : ""}
              {item.structured.value ? ` = ${item.structured.value} ${item.structured.unit || ""}` : ""}
            </Text>
            {item.structured.frequency_raw ? (
              <Text style={styles.muted}>Timing code: {item.structured.frequency_raw}</Text>
            ) : null}
            {item.source_quote ? (
              <View style={styles.quoteBox}>
                <Text style={styles.quoteText}>Original snippet: "{item.source_quote}"</Text>
              </View>
            ) : null}
            <Text style={styles.sourceMeta}>
              From: {item.document_title} ({item.doc_date})
            </Text>
            <View style={styles.actionRow}>
              <View style={{ flex: 1 }}>
                <PrimaryButton title="Confirm" onPress={() => verifyItem(item.id, "confirm")} />
              </View>
              <View style={{ flex: 1 }}>
                <OutlineButton title="Reject" color={COLORS.danger} onPress={() => verifyItem(item.id, "reject")} />
              </View>
            </View>
            {item.has_file ? (
              <TouchableOpacity
                onPress={() => Linking.openURL(getProtectedFileUrl(item.document_id))}
                style={{ marginTop: 8 }}
              >
                <Text style={styles.fileLink}>View Original File (Protected API)</Text>
              </TouchableOpacity>
            ) : null}
          </Card>
        ))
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
  typeRow: { flexDirection: "row", gap: 6, flexWrap: "wrap" },
  typeChip: { paddingVertical: 6, paddingHorizontal: 12, borderRadius: 999, backgroundColor: "#E2E8F0" },
  typeChipActive: { backgroundColor: COLORS.primaryLight, borderWidth: 1, borderColor: COLORS.primary },
  typeChipText: { fontSize: 12, fontWeight: "600", color: COLORS.textMuted, textTransform: "capitalize" },
  typeChipTextActive: { color: COLORS.primaryDark, fontWeight: "700" },
  switchRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", marginTop: 12 },
  errorText: { color: COLORS.danger, fontWeight: "600", fontSize: 13, marginTop: 10 },
  okText: { color: COLORS.success, fontWeight: "600", fontSize: 13, marginTop: 10 },
  rowBetween: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8 },
  itemTitle: { fontSize: 16, fontWeight: "800", color: COLORS.text, marginTop: 8 },
  quoteBox: { backgroundColor: "#F1F5F9", borderRadius: 8, padding: 8, marginTop: 8 },
  quoteText: { fontSize: 12, color: COLORS.textMuted, fontStyle: "italic" },
  sourceMeta: { fontSize: 12, color: COLORS.textLight, marginTop: 6 },
  actionRow: { flexDirection: "row", gap: 8, marginTop: 10 },
  fileLink: { fontSize: 12, fontWeight: "700", color: COLORS.info, textDecorationLine: "underline" },
});

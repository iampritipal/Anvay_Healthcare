// UploadVerifyScreen.js — Screen 3: Document Upload, Verbal Notes, & Human Verification Queue
// Includes inline Edit & authenticated protected-file opening (zero 401 errors!).
import React, { useCallback, useEffect, useState } from "react";
import { Platform, ScrollView, StyleSheet, Switch, Text, TextInput, TouchableOpacity, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { apiRequest, openProtectedFile } from "../api";
import { Badge, Card, OutlineButton, PrimaryButton, SectionTitle } from "../components";
import { t } from "../strings";
import { COLORS } from "../theme";

export default function UploadVerifyScreen({ user, lang }) {
  const [mode, setMode] = useState("upload"); // "upload" | "verbal"
  const [title, setTitle] = useState("");
  const [docType, setDocType] = useState("prescription");
  const [sourceName, setSourceName] = useState("");
  const [noteText, setNoteText] = useState("");
  const [isPrivate, setIsPrivate] = useState(false);
  const [selectedFile, setSelectedFile] = useState(null);
  const [pending, setPending] = useState([]);
  const [editingId, setEditingId] = useState(null);
  const [editDraft, setEditDraft] = useState({});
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
      setMessage(`Extracted ${doc.item_count} items into the Verification Queue below.`);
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

  async function verifyItem(itemId, action, updatedStructured = null) {
    setError("");
    try {
      const body = updatedStructured
        ? { action, updated_structured: updatedStructured }
        : { action };
      await apiRequest(`/items/${itemId}/verify`, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setEditingId(null);
      setEditDraft({});
      setMessage(
        action === "reject"
          ? "Item rejected."
          : "Verified! Conflict & allergy safety checks ran automatically."
      );
      await loadPending();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleViewFile(docId) {
    setError("");
    try {
      const url = await openProtectedFile(docId);
      if (!url) {
        setMessage("Authenticated file preview is supported in Expo Web browser mode.");
      }
    } catch (err) {
      setError(err.message);
    }
  }

  function startEdit(item) {
    setEditingId(item.id);
    setEditDraft({ ...(item.structured || {}) });
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <Text style={styles.heading}>{t(lang, "uploadHeading")}</Text>
      <Text style={styles.muted}>{t(lang, "uploadSub")}</Text>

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
          <Text style={[styles.modeText, mode === "verbal" && styles.modeTextActive]}>{t(lang, "btnVerbal")}</Text>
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

      <SectionTitle>{t(lang, "pendingHeading")} ({pending.length})</SectionTitle>
      {pending.length === 0 ? (
        <Card>
          <Text style={styles.muted}>All caught up! Zero unverified items waiting.</Text>
        </Card>
      ) : (
        pending.map((item) => {
          const isEditing = editingId === item.id;
          return (
            <Card key={item.id} style={item.confidence < 0.8 ? { borderColor: COLORS.warningBorder, borderWidth: 1.5 } : null}>
              <View style={styles.rowBetween}>
                <Badge label={item.item_type.replace("_", " ")} tone="teal" />
                <Badge
                  label={`${Math.round(item.confidence * 100)}% confidence${item.confidence < 0.8 ? " • Check!" : ""}`}
                  tone={item.confidence < 0.8 ? "warning" : "success"}
                />
              </View>

              {!isEditing ? (
                <>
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
                      <PrimaryButton title={t(lang, "confirm")} onPress={() => verifyItem(item.id, "confirm")} />
                    </View>
                    <View style={{ flex: 1 }}>
                      <OutlineButton title={t(lang, "edit")} onPress={() => startEdit(item)} />
                    </View>
                    <View style={{ flex: 1 }}>
                      <OutlineButton title={t(lang, "reject")} color={COLORS.danger} onPress={() => verifyItem(item.id, "reject")} />
                    </View>
                  </View>
                </>
              ) : (
                <View style={{ marginTop: 8 }}>
                  {item.item_type === "medication" ? (
                    <>
                      <Text style={styles.label}>Medicine / Brand Name</Text>
                      <TextInput
                        style={styles.input}
                        value={editDraft.brand_name || ""}
                        onChangeText={(v) => setEditDraft((d) => ({ ...d, brand_name: v }))}
                      />
                      <Text style={styles.label}>Dosage</Text>
                      <TextInput
                        style={styles.input}
                        value={editDraft.dosage || ""}
                        onChangeText={(v) => setEditDraft((d) => ({ ...d, dosage: v }))}
                      />
                      <Text style={styles.label}>Timing Code (e.g. 1-0-1 AC, 0-0-1 HS)</Text>
                      <TextInput
                        style={styles.input}
                        value={editDraft.frequency_raw || ""}
                        onChangeText={(v) => setEditDraft((d) => ({ ...d, frequency_raw: v }))}
                      />
                    </>
                  ) : item.item_type === "lab_result" ? (
                    <>
                      <Text style={styles.label}>Test Name</Text>
                      <TextInput
                        style={styles.input}
                        value={editDraft.test_name || ""}
                        onChangeText={(v) => setEditDraft((d) => ({ ...d, test_name: v }))}
                      />
                      <Text style={styles.label}>Value</Text>
                      <TextInput
                        style={styles.input}
                        value={String(editDraft.value || "")}
                        onChangeText={(v) => setEditDraft((d) => ({ ...d, value: v }))}
                      />
                      <Text style={styles.label}>Unit</Text>
                      <TextInput
                        style={styles.input}
                        value={editDraft.unit || ""}
                        onChangeText={(v) => setEditDraft((d) => ({ ...d, unit: v }))}
                      />
                    </>
                  ) : (
                    <>
                      <Text style={styles.label}>Follow-Up Task</Text>
                      <TextInput
                        style={styles.input}
                        value={editDraft.task || ""}
                        onChangeText={(v) => setEditDraft((d) => ({ ...d, task: v }))}
                      />
                    </>
                  )}
                  <View style={styles.actionRow}>
                    <View style={{ flex: 1 }}>
                      <PrimaryButton title={t(lang, "saveChanges")} onPress={() => verifyItem(item.id, "edit", editDraft)} />
                    </View>
                    <View style={{ flex: 1 }}>
                      <OutlineButton title={t(lang, "cancel")} onPress={() => setEditingId(null)} />
                    </View>
                  </View>
                </View>
              )}

              {item.has_file ? (
                <TouchableOpacity onPress={() => handleViewFile(item.document_id)} style={{ marginTop: 8 }}>
                  <Text style={styles.fileLink}>{t(lang, "viewOriginal")}</Text>
                </TouchableOpacity>
              ) : null}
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
  actionRow: { flexDirection: "row", gap: 6, marginTop: 10 },
  fileLink: { fontSize: 12, fontWeight: "700", color: COLORS.info, textDecorationLine: "underline" },
});

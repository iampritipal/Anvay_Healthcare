// WelcomeScreen.js — Rule 5 (essential signup only), Rule 6 (advanced URL hidden),
// Rule 8 (loading state), Rule 9 (inline field errors)
import React, { useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from "react-native";
import { apiRequest, DEFAULT_API_BASE, setApiBase, setAuthToken } from "../api";
import {
  Badge,
  Card,
  CollapsibleSection,
  FieldError,
  LangSwitcher,
  OutlineButton,
  PrimaryButton,
  StatusBanner,
} from "../components";
import { t } from "../strings";
import { COLORS } from "../theme";

export default function WelcomeScreen({ lang, setLang, onAuthenticated }) {
  const [authMode, setAuthMode] = useState("login"); // "login" | "register"
  const [name, setName] = useState("");
  const [role, setRole] = useState("patient");
  const [email, setEmail] = useState("ramesh@anvay.demo");
  const [password, setPassword] = useState("AnvayDemo123!");
  const [serverUrl, setServerUrl] = useState(DEFAULT_API_BASE);
  const [loading, setLoading] = useState(false);
  const [fieldErrors, setFieldErrors] = useState({});
  const [formError, setFormError] = useState("");

  async function doLogin(targetEmail, targetPassword) {
    const errs = {};
    if (!targetEmail.trim() || !targetEmail.includes("@")) errs.email = "Enter a valid email address.";
    if (!targetPassword) errs.password = "Enter your password.";
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setLoading(true);
    setFormError("");
    try {
      setApiBase(serverUrl);
      const res = await apiRequest("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: targetEmail.trim(), password: targetPassword }),
      });
      setAuthToken(res.access_token);
      onAuthenticated(res.user, res.access_token);
    } catch (err) {
      setFormError(err.message || "Could not connect to backend.");
    } finally {
      setLoading(false);
    }
  }

  async function doRegister() {
    const errs = {};
    if (name.trim().length < 2) errs.name = "Please enter your full name.";
    if (!email.trim() || !email.includes("@")) errs.email = "Enter a valid email address.";
    if (password.length < 6) errs.password = "Password must be at least 6 characters.";
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setLoading(true);
    setFormError("");
    try {
      setApiBase(serverUrl);
      const res = await apiRequest("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          email: email.trim(),
          password,
          role,
          preferred_lang: lang,
        }),
      });
      setAuthToken(res.access_token);
      onAuthenticated(res.user, res.access_token);
    } catch (err) {
      setFormError(err.message || "Could not create account.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={styles.container}>
      <View style={styles.topRow}>
        <Badge label="Verified • Traceable • Safe" tone="teal" />
        <LangSwitcher lang={lang} onChange={setLang} />
      </View>

      <View style={styles.hero}>
        <Text style={styles.logoMark}>अन्वय</Text>
        <Text style={styles.title}>{t(lang, "appName")}</Text>
        <Text style={styles.tagline}>{t(lang, "tagline")}</Text>
        <Text style={styles.desc}>
          Turn scattered prescriptions, lab reports, and verbal advice into verified clarity,
          conflict alerts, and privacy-safe family coordination—without replacing your doctor.
        </Text>
      </View>

      <Card>
        <Text style={styles.cardHeading}>Quick Interview Demo</Text>
        <Text style={styles.muted}>Switch between Patient & Caregiver views in one tap.</Text>
        <View style={styles.gap} />
        <PrimaryButton
          title={loading ? "Connecting..." : t(lang, "demoPatient")}
          loading={loading}
          onPress={() => doLogin("ramesh@anvay.demo", "AnvayDemo123!")}
        />
        <View style={styles.gapSm} />
        <OutlineButton
          title={t(lang, "demoCaregiver")}
          disabled={loading}
          onPress={() => doLogin("priya@anvay.demo", "AnvayDemo123!")}
        />
      </Card>

      <Card>
        <View style={styles.modeRow}>
          <TouchableOpacity
            style={[styles.modeTab, authMode === "login" && styles.modeTabActive]}
            onPress={() => { setAuthMode("login"); setFieldErrors({}); setFormError(""); }}
          >
            <Text style={[styles.modeText, authMode === "login" && styles.modeTextActive]}>{t(lang, "signIn")}</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.modeTab, authMode === "register" && styles.modeTabActive]}
            onPress={() => { setAuthMode("register"); setEmail(""); setPassword(""); setFieldErrors({}); setFormError(""); }}
          >
            <Text style={[styles.modeText, authMode === "register" && styles.modeTextActive]}>{t(lang, "createAccount")}</Text>
          </TouchableOpacity>
        </View>

        {authMode === "register" ? (
          <>
            <Text style={styles.label}>Full Name</Text>
            <TextInput
              style={[styles.input, fieldErrors.name && styles.inputErr]}
              value={name}
              onChangeText={(v) => { setName(v); setFieldErrors((e) => ({ ...e, name: undefined })); }}
              placeholder="e.g., Anita Patel"
            />
            <FieldError message={fieldErrors.name} />

            <Text style={styles.label}>Account Role</Text>
            <View style={styles.roleRow}>
              {["patient", "caregiver"].map((r) => (
                <TouchableOpacity
                  key={r}
                  style={[styles.roleChip, role === r && styles.roleChipActive]}
                  onPress={() => setRole(r)}
                >
                  <Text style={[styles.roleChipText, role === r && styles.roleChipTextActive]}>
                    {r === "patient" ? "Patient" : "Family Caregiver"}
                  </Text>
                </TouchableOpacity>
              ))}
            </View>
          </>
        ) : null}

        <Text style={styles.label}>Email</Text>
        <TextInput
          style={[styles.input, fieldErrors.email && styles.inputErr]}
          value={email}
          onChangeText={(v) => { setEmail(v); setFieldErrors((e) => ({ ...e, email: undefined })); }}
          autoCapitalize="none"
          keyboardType="email-address"
          placeholder="you@example.com"
        />
        <FieldError message={fieldErrors.email} />

        <Text style={styles.label}>Password</Text>
        <TextInput
          style={[styles.input, fieldErrors.password && styles.inputErr]}
          value={password}
          onChangeText={(v) => { setPassword(v); setFieldErrors((e) => ({ ...e, password: undefined })); }}
          secureTextEntry
          placeholder="Password (min 6 chars)"
        />
        <FieldError message={fieldErrors.password} />

        <StatusBanner tone="danger" message={formError} />

        <View style={styles.gap} />
        <PrimaryButton
          title={loading ? "Please wait..." : authMode === "login" ? t(lang, "signIn") : t(lang, "createAccount")}
          loading={loading}
          onPress={authMode === "login" ? () => doLogin(email, password) : doRegister}
        />
      </Card>

      {/* Rule 6: Hide advanced server connection setting behind expandable section */}
      <CollapsibleSection
        title="Advanced Connection Settings"
        subtitle="Only needed when testing on a physical phone via Expo Go"
        defaultOpen={false}
      >
        <Text style={styles.label}>Backend API URL</Text>
        <TextInput
          style={styles.input}
          value={serverUrl}
          onChangeText={setServerUrl}
          autoCapitalize="none"
          placeholder="http://localhost:8000"
        />
      </CollapsibleSection>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flexGrow: 1,
    padding: 20,
    backgroundColor: COLORS.bg,
    maxWidth: 560,
    width: "100%",
    alignSelf: "center",
  },
  topRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    marginTop: 10,
    marginBottom: 20,
    flexWrap: "wrap",
    gap: 8,
  },
  hero: { marginBottom: 20 },
  logoMark: { fontSize: 18, fontWeight: "800", color: COLORS.primary, marginBottom: 2 },
  title: { fontSize: 34, fontWeight: "900", color: COLORS.text },
  tagline: { fontSize: 17, fontWeight: "700", color: COLORS.primaryDark, marginTop: 4 },
  desc: { fontSize: 14, color: COLORS.textMuted, lineHeight: 20, marginTop: 8 },
  cardHeading: { fontSize: 16, fontWeight: "800", color: COLORS.text, marginBottom: 4 },
  muted: { fontSize: 13, color: COLORS.textMuted },
  modeRow: { flexDirection: "row", gap: 8, marginBottom: 8 },
  modeTab: { flex: 1, minHeight: 44, justifyContent: "center", borderRadius: 10, backgroundColor: "#E2E8F0", alignItems: "center" },
  modeTabActive: { backgroundColor: COLORS.primary },
  modeText: { fontSize: 13, fontWeight: "700", color: COLORS.textMuted },
  modeTextActive: { color: "#FFFFFF" },
  roleRow: { flexDirection: "row", gap: 8 },
  roleChip: { flex: 1, minHeight: 44, justifyContent: "center", borderRadius: 10, backgroundColor: "#E2E8F0", alignItems: "center" },
  roleChipActive: { backgroundColor: COLORS.primaryLight, borderWidth: 1, borderColor: COLORS.primary },
  roleChipText: { fontSize: 13, fontWeight: "600", color: COLORS.textMuted },
  roleChipTextActive: { color: COLORS.primaryDark, fontWeight: "700" },
  label: { fontSize: 12, fontWeight: "700", color: COLORS.textMuted, marginTop: 12, marginBottom: 4 },
  input: {
    minHeight: 46,
    backgroundColor: "#F8FAFC",
    borderWidth: 1,
    borderColor: COLORS.border,
    borderRadius: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    fontSize: 14,
    color: COLORS.text,
  },
  inputErr: { borderColor: COLORS.danger, borderWidth: 1.5, backgroundColor: "#FEF2F2" },
  gap: { height: 14 },
  gapSm: { height: 10 },
});

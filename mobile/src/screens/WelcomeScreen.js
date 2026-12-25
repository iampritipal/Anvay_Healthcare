// WelcomeScreen.js — Screen 1: Login + Register + 1-Tap Demo Switcher + Language Toggle
import React, { useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, TouchableOpacity, View } from "react-native";
import { apiRequest, DEFAULT_API_BASE, setApiBase, setAuthToken } from "../api";
import { Badge, Card, LangSwitcher, OutlineButton, PrimaryButton } from "../components";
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
  const [error, setError] = useState("");

  async function doLogin(targetEmail, targetPassword) {
    setLoading(true);
    setError("");
    try {
      setApiBase(serverUrl);
      const res = await apiRequest("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: targetEmail, password: targetPassword }),
      });
      setAuthToken(res.access_token);
      onAuthenticated(res.user, res.access_token);
    } catch (err) {
      setError(err.message || "Could not connect to backend.");
    } finally {
      setLoading(false);
    }
  }

  async function doRegister() {
    if (!name.trim() || !email.trim() || password.length < 6) {
      setError("Please enter your name, a valid email, and a password (6+ characters).");
      return;
    }
    setLoading(true);
    setError("");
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
      setError(err.message || "Could not create account.");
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
          disabled={loading}
          onPress={() => doLogin("ramesh@anvay.demo", "AnvayDemo123!")}
        />
        <View style={styles.gapSm} />
        <OutlineButton
          title={t(lang, "demoCaregiver")}
          onPress={() => doLogin("priya@anvay.demo", "AnvayDemo123!")}
        />
      </Card>

      <Card>
        <View style={styles.modeRow}>
          <TouchableOpacity
            style={[styles.modeTab, authMode === "login" && styles.modeTabActive]}
            onPress={() => { setAuthMode("login"); setError(""); }}
          >
            <Text style={[styles.modeText, authMode === "login" && styles.modeTextActive]}>{t(lang, "signIn")}</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={[styles.modeTab, authMode === "register" && styles.modeTabActive]}
            onPress={() => { setAuthMode("register"); setEmail(""); setPassword(""); setError(""); }}
          >
            <Text style={[styles.modeText, authMode === "register" && styles.modeTextActive]}>{t(lang, "createAccount")}</Text>
          </TouchableOpacity>
        </View>

        {authMode === "register" ? (
          <>
            <Text style={styles.label}>Full Name</Text>
            <TextInput style={styles.input} value={name} onChangeText={setName} placeholder="e.g., Anita Patel" />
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
          style={styles.input}
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          keyboardType="email-address"
          placeholder="you@example.com"
        />
        <Text style={styles.label}>Password</Text>
        <TextInput
          style={styles.input}
          value={password}
          onChangeText={setPassword}
          secureTextEntry
          placeholder="Password (min 6 chars)"
        />
        <Text style={styles.label}>Backend API URL (change to LAN IP for phone)</Text>
        <TextInput
          style={styles.input}
          value={serverUrl}
          onChangeText={setServerUrl}
          autoCapitalize="none"
          placeholder="http://localhost:8000"
        />
        {error ? <Text style={styles.errorText}>{error}</Text> : null}
        <View style={styles.gapSm} />
        <PrimaryButton
          title={loading ? "Please wait..." : authMode === "login" ? t(lang, "signIn") : t(lang, "createAccount")}
          disabled={loading}
          onPress={authMode === "login" ? () => doLogin(email, password) : doRegister}
        />
      </Card>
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
  modeRow: { flexDirection: "row", gap: 6, marginBottom: 8 },
  modeTab: { flex: 1, paddingVertical: 9, borderRadius: 10, backgroundColor: "#E2E8F0", alignItems: "center" },
  modeTabActive: { backgroundColor: COLORS.primary },
  modeText: { fontSize: 13, fontWeight: "700", color: COLORS.textMuted },
  modeTextActive: { color: "#FFFFFF" },
  roleRow: { flexDirection: "row", gap: 8 },
  roleChip: { flex: 1, paddingVertical: 8, borderRadius: 10, backgroundColor: "#E2E8F0", alignItems: "center" },
  roleChipActive: { backgroundColor: COLORS.primaryLight, borderWidth: 1, borderColor: COLORS.primary },
  roleChipText: { fontSize: 13, fontWeight: "600", color: COLORS.textMuted },
  roleChipTextActive: { color: COLORS.primaryDark, fontWeight: "700" },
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
  errorText: { color: COLORS.danger, fontSize: 13, fontWeight: "600", marginTop: 10 },
  gap: { height: 12 },
  gapSm: { height: 8 },
});

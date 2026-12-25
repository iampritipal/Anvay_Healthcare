// App.js — Main Anvay Expo (React Native) entry point for Mobile + Web
import React, { useState } from "react";
import { SafeAreaView, StatusBar, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { setAuthToken } from "./src/api";
import { LangSwitcher } from "./src/components";
import HomeScreen from "./src/screens/HomeScreen";
import QASafetyScreen from "./src/screens/QASafetyScreen";
import TimelineLabsScreen from "./src/screens/TimelineLabsScreen";
import UploadVerifyScreen from "./src/screens/UploadVerifyScreen";
import VisitCardCaregiverScreen from "./src/screens/VisitCardCaregiverScreen";
import WelcomeScreen from "./src/screens/WelcomeScreen";
import { t } from "./src/strings";
import { COLORS } from "./src/theme";

const TABS = [
  { key: "home", labelKey: "tabHome" },
  { key: "upload", labelKey: "tabUpload" },
  { key: "timeline", labelKey: "tabTimeline" },
  { key: "qa", labelKey: "tabQA" },
  { key: "care", labelKey: "tabCare" },
];

export default function App() {
  const [user, setUser] = useState(null);
  const [lang, setLang] = useState("en");
  const [tab, setTab] = useState("home");

  function handleLogout() {
    setAuthToken(null);
    setUser(null);
    setTab("home");
  }

  if (!user) {
    return (
      <SafeAreaView style={styles.root}>
        <StatusBar barStyle="dark-content" />
        <WelcomeScreen
          lang={lang}
          setLang={setLang}
          onAuthenticated={(u) => {
            setUser(u);
            if (u.preferred_lang) setLang(u.preferred_lang);
            setTab("home");
          }}
        />
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar barStyle="dark-content" />

      {/* Top App Bar */}
      <View style={styles.header}>
        <View>
          <Text style={styles.brand}>Anvay</Text>
          <Text style={styles.roleTag}>
            {user.role === "caregiver" ? "Caregiver" : "Patient"} • {user.name.split(" ")[0]}
          </Text>
        </View>
        <View style={styles.headerRight}>
          <LangSwitcher lang={lang} onChange={setLang} />
          <TouchableOpacity onPress={handleLogout} style={styles.logoutBtn}>
            <Text style={styles.logoutText}>Exit</Text>
          </TouchableOpacity>
        </View>
      </View>

      {/* Active Screen */}
      <View style={styles.body}>
        {tab === "home" ? <HomeScreen user={user} lang={lang} onNavigate={setTab} /> : null}
        {tab === "upload" ? <UploadVerifyScreen user={user} lang={lang} /> : null}
        {tab === "timeline" ? <TimelineLabsScreen user={user} lang={lang} /> : null}
        {tab === "qa" ? <QASafetyScreen user={user} lang={lang} /> : null}
        {tab === "care" ? <VisitCardCaregiverScreen user={user} lang={lang} /> : null}
      </View>

      {/* Clean Bottom Navigation Bar */}
      <View style={styles.tabBar}>
        {TABS.map((item) => {
          const active = tab === item.key;
          return (
            <TouchableOpacity key={item.key} onPress={() => setTab(item.key)} style={styles.tabBtn}>
              <View style={[styles.tabIndicator, active && styles.tabIndicatorActive]} />
              <Text style={[styles.tabLabel, active && styles.tabLabelActive]}>
                {t(lang, item.labelKey)}
              </Text>
            </TouchableOpacity>
          );
        })}
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    backgroundColor: COLORS.bg,
  },
  header: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 16,
    paddingVertical: 10,
    backgroundColor: COLORS.surface,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
    gap: 8,
    flexWrap: "wrap",
  },
  brand: { fontSize: 20, fontWeight: "900", color: COLORS.primaryDark },
  roleTag: { fontSize: 11, fontWeight: "600", color: COLORS.textLight },
  headerRight: { flexDirection: "row", alignItems: "center", gap: 8 },
  logoutBtn: { paddingHorizontal: 10, paddingVertical: 6, borderRadius: 8, backgroundColor: "#F1F5F9" },
  logoutText: { fontSize: 12, fontWeight: "700", color: COLORS.textMuted },
  body: {
    flex: 1,
    maxWidth: 720,
    width: "100%",
    alignSelf: "center",
  },
  tabBar: {
    flexDirection: "row",
    backgroundColor: COLORS.surface,
    borderTopWidth: 1,
    borderTopColor: COLORS.border,
    paddingBottom: 8,
    paddingTop: 4,
  },
  tabBtn: {
    flex: 1,
    alignItems: "center",
    paddingVertical: 6,
  },
  tabIndicator: {
    width: 24,
    height: 3,
    borderRadius: 99,
    backgroundColor: "transparent",
    marginBottom: 4,
  },
  tabIndicatorActive: {
    backgroundColor: COLORS.primary,
  },
  tabLabel: {
    fontSize: 11,
    fontWeight: "600",
    color: COLORS.textLight,
  },
  tabLabelActive: {
    color: COLORS.primaryDark,
    fontWeight: "800",
  },
});

// App.js — Main Anvay Expo (React Native) entry point for Mobile + Web
// Rule 1: Back button on every screen (crucial for iOS!)
// Rule 7: Predictable header + bottom tab bar positions across every screen
import React, { useState } from "react";
import { SafeAreaView, StatusBar, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import { setAuthToken } from "./src/api";
import { confirmAction, LangSwitcher } from "./src/components";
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
  const [history, setHistory] = useState([]);

  function navigateTo(nextTab) {
    if (nextTab === tab) return;
    setHistory((prev) => [...prev.slice(-10), tab]);
    setTab(nextTab);
  }

  function handleBack() {
    if (history.length > 0) {
      const prevTab = history[history.length - 1];
      setHistory((prev) => prev.slice(0, -1));
      setTab(prevTab);
    } else if (tab !== "home") {
      setTab("home");
    } else {
      handleLogout();
    }
  }

  function handleLogout() {
    confirmAction("Sign Out", "Are you sure you want to leave this session?", () => {
      setAuthToken(null);
      setUser(null);
      setTab("home");
      setHistory([]);
    });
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
            setHistory([]);
          }}
        />
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.root}>
      <StatusBar barStyle="dark-content" />

      {/* Predictable Top App Bar with Rule 1 Back Button */}
      <View style={styles.header}>
        <View style={styles.headerLeft}>
          <TouchableOpacity
            onPress={handleBack}
            accessibilityLabel="Go back"
            style={styles.backBtn}
          >
            <Text style={styles.backText}>‹ Back</Text>
          </TouchableOpacity>
          <View style={styles.brandRow}>
            <View style={styles.brandBadge}>
              <Text style={styles.brandBadgeText}>अ</Text>
            </View>
            <View>
              <Text style={styles.brand}>Anvay</Text>
              <Text style={styles.roleTag}>
                {user.role === "caregiver" ? "Caregiver" : "Patient"} • {user.name.split(" ")[0]}
              </Text>
            </View>
          </View>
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
        {tab === "home" ? <HomeScreen user={user} lang={lang} onNavigate={navigateTo} /> : null}
        {tab === "upload" ? <UploadVerifyScreen user={user} lang={lang} onNavigate={navigateTo} /> : null}
        {tab === "timeline" ? <TimelineLabsScreen user={user} lang={lang} onNavigate={navigateTo} /> : null}
        {tab === "qa" ? <QASafetyScreen user={user} lang={lang} /> : null}
        {tab === "care" ? <VisitCardCaregiverScreen user={user} lang={lang} /> : null}
      </View>

      {/* Sleek Pill Bottom Navigation Bar (Jet Black + Lime active pill) */}
      <View style={styles.tabWrap}>
        <View style={styles.tabBar}>
          {TABS.map((item) => {
            const active = tab === item.key;
            return (
              <TouchableOpacity
                key={item.key}
                onPress={() => navigateTo(item.key)}
                accessibilityRole="tab"
                accessibilityState={{ selected: active }}
                style={[styles.tabBtn, active && styles.tabBtnActive]}
              >
                <Text style={[styles.tabLabel, active && styles.tabLabelActive]}>
                  {t(lang, item.labelKey)}
                </Text>
              </TouchableOpacity>
            );
          })}
        </View>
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
    paddingHorizontal: 12,
    paddingVertical: 10,
    backgroundColor: COLORS.surface,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
    gap: 8,
    flexWrap: "wrap",
  },
  headerLeft: { flexDirection: "row", alignItems: "center", gap: 10 },
  backBtn: {
    minHeight: 40,
    minWidth: 68,
    paddingHorizontal: 10,
    borderRadius: 10,
    backgroundColor: "#F1F5F9",
    alignItems: "center",
    justifyContent: "center",
  },
  backText: { fontSize: 14, fontWeight: "800", color: COLORS.primaryDark },
  brandRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  brandBadge: {
    width: 32,
    height: 32,
    borderRadius: 10,
    backgroundColor: COLORS.primary,
    alignItems: "center",
    justifyContent: "center",
  },
  brandBadgeText: { fontSize: 17, fontWeight: "900", color: "#FFFFFF" },
  brand: { fontSize: 18, fontWeight: "900", color: COLORS.primaryDark },
  roleTag: { fontSize: 11, fontWeight: "600", color: COLORS.textLight },
  headerRight: { flexDirection: "row", alignItems: "center", gap: 8 },
  logoutBtn: {
    minHeight: 40,
    paddingHorizontal: 12,
    borderRadius: 10,
    backgroundColor: "#F1F5F9",
    alignItems: "center",
    justifyContent: "center",
  },
  logoutText: { fontSize: 13, fontWeight: "700", color: COLORS.textMuted },
  body: {
    flex: 1,
    maxWidth: 720,
    width: "100%",
    alignSelf: "center",
  },
  tabWrap: {
    paddingHorizontal: 12,
    paddingBottom: 12,
    paddingTop: 6,
    backgroundColor: COLORS.bg,
  },
  tabBar: {
    flexDirection: "row",
    backgroundColor: COLORS.inkBlack,
    borderRadius: 999,
    padding: 6,
    gap: 4,
    maxWidth: 680,
    width: "100%",
    alignSelf: "center",
  },
  tabBtn: {
    flex: 1,
    minHeight: 44,
    borderRadius: 999,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 6,
  },
  tabBtnActive: {
    backgroundColor: COLORS.accentLime,
  },
  tabLabel: {
    fontSize: 11,
    fontWeight: "700",
    color: "#B8C4D0",
  },
  tabLabelActive: {
    color: COLORS.inkBlack,
    fontWeight: "900",
  },
});

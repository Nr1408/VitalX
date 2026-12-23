import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TextInput,
  TouchableOpacity,
  Switch,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import * as DocumentPicker from 'expo-document-picker';
import { colors } from '../theme/colors';
import { checkHealthConnectAvailability } from '../services/healthConnect';
import {
  runAllSourcesSync,
  getBackgroundSyncState,
  registerPeriodicSync,
  unregisterDailySync,
} from '../services/backgroundSync';
import type { MobileSettings } from '../services/vitalxApi';
import { saveMobileSettings, uploadExportFile, logQuickWeight } from '../services/vitalxApi';

interface ConnectionsScreenProps {
  settings: MobileSettings;
  onSettingsChange: (settings: MobileSettings) => void;
  onRefresh: () => void;
}

export function ConnectionsScreen({ settings, onSettingsChange, onRefresh }: ConnectionsScreenProps) {
  const [apiUrl, setApiUrl] = useState(settings.apiUrl);
  const [syncToken, setSyncToken] = useState(settings.syncToken);
  const [hcStatus, setHcStatus] = useState('Checking...');
  const [lastSync, setLastSync] = useState<string | null>(null);
  const [autoSyncEnabled, setAutoSyncEnabled] = useState(true);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [weightInput, setWeightInput] = useState('');
  const [fatInput, setFatInput] = useState('');
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    (async () => {
      const hc = await checkHealthConnectAvailability();
      setHcStatus(hc.reason);
      const bg = await getBackgroundSyncState();
      setAutoSyncEnabled(bg.enabled);
      setLastSync(bg.lastLog);
    })();
  }, []);

  const handleSaveSettings = async () => {
    const newSettings = { apiUrl: apiUrl.replace(/\/+$/, ''), syncToken: syncToken.trim() };
    await saveMobileSettings(newSettings);
    onSettingsChange(newSettings);
    setMessage('Settings saved. Testing connection...');
    onRefresh();
  };

  const handleHealthConnectSync = async () => {
    setBusy(true);
    setMessage('Checking Health Connect availability...');
    
    try {
      // Check availability first with extra safety
      let hc;
      try {
        hc = await checkHealthConnectAvailability();
      } catch (availErr: any) {
        setMessage(`Health Connect check failed: ${availErr?.message || 'Unknown error'}. This app requires Android with Health Connect installed.`);
        setBusy(false);
        return;
      }
      
      if (!hc.available) {
        setMessage(`Health Connect unavailable: ${hc.reason}`);
        setBusy(false);
        return;
      }

      setMessage('Requesting Health Connect permissions...');
      
      // Run sync with comprehensive error handling
      let summary;
      try {
        summary = await runAllSourcesSync('manual', true);
      } catch (syncErr: any) {
        const errorMsg = syncErr?.message || 'Unknown sync error';
        console.error('Health Connect sync error:', syncErr);
        
        // Provide helpful error message
        if (errorMsg.includes('permission')) {
          setMessage(`Permission error: ${errorMsg}\n\nManual steps:\n1. Open Health Connect app\n2. Go to "App permissions"\n3. Find "VitalX Mobile"\n4. Enable all data types`);
        } else if (errorMsg.includes('unavailable') || errorMsg.includes('not available')) {
          setMessage(`${errorMsg}\n\nMake sure:\n• Health Connect app is installed\n• You're using a native build (not Expo Go)\n• Your Android version supports Health Connect`);
        } else {
          setMessage(`Sync failed: ${errorMsg}`);
        }
        setBusy(false);
        return;
      }
      
      setLastSync(summary);
      setMessage(summary);
      onRefresh();
    } catch (err: any) {
      // Final catch-all for any unexpected errors
      const errorMsg = err?.message || err?.toString() || 'Unknown error occurred';
      setMessage(`Unexpected error: ${errorMsg}`);
      console.error('Health Connect unexpected error:', err);
    } finally {
      setBusy(false);
    }
  };

  const toggleAutoSync = async (val: boolean) => {
    setAutoSyncEnabled(val);
    if (val) {
      const res = await registerPeriodicSync();
      setMessage(res.message);
    } else {
      await unregisterDailySync();
      setMessage('Automatic sync paused.');
    }
  };

  const handlePickFile = async (
    endpoint:
      | '/api/v1/connectors/weight/import'
      | '/api/v1/connectors/huawei/import'
      | '/api/v1/connectors/myfitnesspal/import'
      | '/api/v1/connectors/hevy/import'
  ) => {
    try {
      const res = await DocumentPicker.getDocumentAsync({ copyToCacheDirectory: true });
      if (res.canceled || !res.assets?.length) return;
      const asset = res.assets[0];
      setBusy(true);
      const uploadRes = await uploadExportFile(settings, endpoint, asset.uri, asset.name, asset.mimeType || 'application/octet-stream');
      setMessage(uploadRes.message);
      onRefresh();
    } catch (err: any) {
      setMessage(`Import failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleQuickWeight = async () => {
    const w = parseFloat(weightInput);
    if (Number.isNaN(w) || w < 20 || w > 350) {
      setMessage('Enter a valid weight in kg.');
      return;
    }
    setBusy(true);
    try {
      await logQuickWeight(settings, w, fatInput ? parseFloat(fatInput) : undefined);
      setWeightInput('');
      setFatInput('');
      setMessage(`Logged ${w.toFixed(1)} kg successfully.`);
      onRefresh();
    } catch (err: any) {
      setMessage(`Failed: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    const bg = await getBackgroundSyncState();
    setLastSync(bg.lastLog);
    setRefreshing(false);
  };

  return (
    <ScrollView
      contentContainerStyle={styles.container}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={handleRefresh} tintColor={colors.pulse} />}
    >
      {message && (
        <View style={styles.banner}>
          <Text style={styles.bannerText}>{message}</Text>
        </View>
      )}

      {/* Health Connect Sync */}
      <View style={styles.card}>
        <View style={styles.row}>
          <Text style={styles.cardTitle}>Auto Sync</Text>
          <Switch
            value={autoSyncEnabled}
            onValueChange={toggleAutoSync}
            trackColor={{ false: colors.border, true: colors.pulse }}
            thumbColor={colors.text}
          />
        </View>
        <Text style={styles.bodyText}>
          Syncs Health Connect every minute while app is open. Background sync runs every ~15 minutes (Android-controlled).
        </Text>
        <Text style={styles.hintText}>Health Connect: {hcStatus}</Text>
        {lastSync && <Text style={styles.hintText}>Last sync: {lastSync}</Text>}
        <TouchableOpacity onPress={handleHealthConnectSync} disabled={busy} style={styles.primaryBtn}>
          {busy ? <ActivityIndicator color={colors.obsidian} /> : <Text style={styles.primaryBtnText}>Sync Health Connect Now</Text>}
        </TouchableOpacity>
      </View>

      {/* Health Connect Setup */}
      <View style={styles.tipBox}>
        <Text style={styles.tipTitle}>Health Connect Setup</Text>
        <Text style={styles.bodyText}>
          Enable data sharing in Health Connect for{' '}
          <Text style={{ color: colors.text, fontWeight: '700' }}>Gadgetbridge</Text>,{' '}
          <Text style={{ color: colors.text, fontWeight: '700' }}>MyFitnessPal</Text>, Hevy, and OpenScale. Cardio sessions are synced as exercise data.
        </Text>
      </View>

      {/* CSV Imports */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>CSV Imports</Text>
        <Text style={styles.bodyText}>Upload exports saved on your phone to your VitalX dashboard.</Text>
        <TouchableOpacity onPress={() => handlePickFile('/api/v1/connectors/hevy/import')} style={styles.secondaryBtn}>
          <Ionicons name="barbell-outline" size={18} color={colors.violet} />
          <Text style={styles.secondaryBtnText}>Import Hevy Workouts CSV</Text>
        </TouchableOpacity>
        <TouchableOpacity onPress={() => handlePickFile('/api/v1/connectors/weight/import')} style={[styles.secondaryBtn, { marginTop: 10 }]}>
          <Ionicons name="scale-outline" size={18} color={colors.pulse} />
          <Text style={styles.secondaryBtnText}>Import Weight Tracker CSV/JSON</Text>
        </TouchableOpacity>
        <TouchableOpacity
          onPress={() => handlePickFile('/api/v1/connectors/myfitnesspal/import')}
          style={[styles.secondaryBtn, { marginTop: 10 }]}
        >
          <Ionicons name="restaurant-outline" size={18} color={colors.amber} />
          <Text style={styles.secondaryBtnText}>Import MyFitnessPal Nutrition CSV</Text>
        </TouchableOpacity>
        <TouchableOpacity onPress={() => handlePickFile('/api/v1/connectors/huawei/import')} style={[styles.secondaryBtn, { marginTop: 10 }]}>
          <Ionicons name="fitness-outline" size={18} color={colors.rose} />
          <Text style={styles.secondaryBtnText}>Import Gadgetbridge/Huawei CSV</Text>
        </TouchableOpacity>
      </View>

      {/* Quick Weight Log */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>Quick Weight Log</Text>
        <TextInput
          placeholder="Weight (kg), e.g. 77.2"
          placeholderTextColor={colors.dim}
          keyboardType="decimal-pad"
          value={weightInput}
          onChangeText={setWeightInput}
          style={styles.input}
        />
        <TextInput
          placeholder="Body fat % (optional)"
          placeholderTextColor={colors.dim}
          keyboardType="decimal-pad"
          value={fatInput}
          onChangeText={setFatInput}
          style={[styles.input, { marginTop: 10 }]}
        />
        <TouchableOpacity onPress={handleQuickWeight} disabled={busy} style={[styles.primaryBtn, { marginTop: 12 }]}>
          {busy ? <ActivityIndicator color={colors.obsidian} /> : <Text style={styles.primaryBtnText}>Log Weight</Text>}
        </TouchableOpacity>
      </View>

      {/* Server Connection Settings */}
      <View style={styles.card}>
        <Text style={styles.cardTitle}>Server Connection</Text>
        <Text style={styles.bodyText}>Copy from your VitalX web dashboard Connections tab.</Text>
        <Text style={styles.label}>API Server URL</Text>
        <TextInput
          value={apiUrl}
          onChangeText={setApiUrl}
          autoCapitalize="none"
          placeholder="http://192.168.1.100:8000"
          placeholderTextColor={colors.dim}
          style={styles.input}
        />
        <Text style={[styles.label, { marginTop: 12 }]}>Sync Token</Text>
        <TextInput
          value={syncToken}
          onChangeText={setSyncToken}
          autoCapitalize="none"
          placeholder="vitalx-local-sync"
          placeholderTextColor={colors.dim}
          style={styles.input}
        />
        <TouchableOpacity onPress={handleSaveSettings} style={[styles.primaryBtn, { marginTop: 16 }]}>
          <Text style={styles.primaryBtnText}>Save & Test Connection</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: { padding: 18, paddingBottom: 32, gap: 14 },
  card: { backgroundColor: colors.surface, borderRadius: 18, padding: 18, borderWidth: 1, borderColor: colors.border },
  cardTitle: { fontSize: 16, fontWeight: '700', color: colors.text, marginBottom: 6 },
  bodyText: { fontSize: 13, lineHeight: 19, color: colors.muted },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 },
  hintText: { fontSize: 11, color: colors.cyan, marginTop: 8 },
  banner: { padding: 12, borderRadius: 12, backgroundColor: `${colors.pulse}22`, borderWidth: 1, borderColor: `${colors.pulse}44` },
  bannerText: { color: colors.pulse, fontSize: 12 },
  tipBox: {
    padding: 14,
    borderRadius: 12,
    backgroundColor: colors.obsidian,
    borderWidth: 1,
    borderColor: colors.border,
  },
  tipTitle: { fontSize: 12, fontWeight: '700', color: colors.cyan, marginBottom: 4 },
  label: { fontSize: 12, color: colors.muted, marginBottom: 6, marginTop: 8 },
  input: {
    backgroundColor: colors.obsidian,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingHorizontal: 14,
    paddingVertical: 12,
    color: colors.text,
    fontSize: 14,
  },
  primaryBtn: { backgroundColor: colors.pulse, borderRadius: 12, paddingVertical: 13, alignItems: 'center', marginTop: 12 },
  primaryBtnText: { color: colors.obsidian, fontWeight: '800', fontSize: 14 },
  secondaryBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: colors.surfaceElevated,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 12,
    paddingVertical: 13,
    paddingHorizontal: 14,
    marginTop: 12,
  },
  secondaryBtnText: { color: colors.text, fontSize: 13, fontWeight: '600', flex: 1 },
});

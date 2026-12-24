import React, { useEffect, useState } from 'react';
import {
  CheckCircle2,
  Clock,
  Database,
  RefreshCw,
  Smartphone,
  Sparkles,
  Trash2,
  Upload,
  UtensilsCrossed,
  Heart,
  Settings,
} from 'lucide-react';
import { Capacitor } from '@capacitor/core';
import { api } from '../api';
import type { ConnectorInfo, MobilePairingInfo, SyncLog, SyncSchedule } from '../types';
import { healthConnectSync, type SyncStatus } from '../services/healthConnectSync';

interface Props {
  hasDemo: boolean;
  onRefresh: () => Promise<void>;
}

const statusBadge = (status: string) => {
  if (status === 'connected') return 'bg-pulse/15 text-pulse border-pulse/30';
  if (status === 'awaiting_mobile') return 'bg-amberWarn/15 text-amberWarn border-amberWarn/30';
  if (status === 'configured' || status === 'ready') return 'bg-cyanGlow/15 text-cyanGlow border-cyanGlow/30';
  return 'bg-slate-100 text-slate-600 border-borderSubtle';
};

export const ConnectionsView: React.FC<Props> = ({ hasDemo, onRefresh }) => {
  const [connectors, setConnectors] = useState<ConnectorInfo[]>([]);
  const [logs, setLogs] = useState<SyncLog[]>([]);
  const [mobileInfo, setMobileInfo] = useState<MobilePairingInfo | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [isNative, setIsNative] = useState(false);
  const [hcConfigured, setHcConfigured] = useState(false);
  const [hcStatus, setHcStatus] = useState<SyncStatus>(healthConnectSync.getStatus());

  const [hevyKey, setHevyKey] = useState('');
  const [huaweiClientId, setHuaweiClientId] = useState('');
  const [huaweiClientSecret, setHuaweiClientSecret] = useState('');
  const [huaweiRegion, setHuaweiRegion] = useState('global');
  const [aiProvider, setAiProvider] = useState('builtin');
  const [aiKey, setAiKey] = useState('');
  const [aiModel, setAiModel] = useState('gemini-2.5-flash');
  const [schedule, setSchedule] = useState<SyncSchedule | null>(null);
  const [slotsText, setSlotsText] = useState('07:30, 12:30, 18:00, 22:30');
  const [schedEnabled, setSchedEnabled] = useState(true);

  const load = async () => {
    const [res, mInfo, sched] = await Promise.all([api.getConnectors(), api.getMobileInfo(), api.getSyncSchedule()]);
    setConnectors(res.connectors);
    setLogs(res.logs);
    setMobileInfo(mInfo);
    setSchedule(sched);
    setSlotsText(sched.slots.join(', '));
    setSchedEnabled(sched.enabled);
    const aiCfg = res.connectors.find((c) => c.key === 'ai_provider')?.config;
    if (aiCfg?.provider) setAiProvider(aiCfg.provider);
    if (aiCfg?.gemini_model) setAiModel(aiCfg.gemini_model);

    const hwCfg = res.connectors.find((c) => c.key === 'huawei_health')?.config;
    if (hwCfg?.client_id) setHuaweiClientId(hwCfg.client_id);
    if (hwCfg?.region) setHuaweiRegion(hwCfg.region);
    
    // Check if Health Connect is configured & permissions granted
    if (Capacitor.isNativePlatform()) {
      await healthConnectSync.refreshStatus();
      const configured = await healthConnectSync.isHealthConnectConfigured();
      setHcConfigured(configured);
    }
  };

  useEffect(() => {
    setIsNative(Capacitor.isNativePlatform());
    const params = new URLSearchParams(window.location.search);
    const hwState = params.get('huawei');
    if (hwState === 'connected') {
      flash('Huawei Health Kit connected! Click "Sync Now" to pull your watch data.');
      window.history.replaceState({}, '', window.location.pathname);
    } else if (hwState === 'error') {
      flash(`Huawei connection failed: ${params.get('msg') || 'Unknown error'}`);
      window.history.replaceState({}, '', window.location.pathname);
    }
    const unsub = healthConnectSync.subscribe(setHcStatus);
    load();
    return unsub;
  }, []);

  const flash = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 5000);
  };

  const handleUpload = async (key: string, endpoint: string, file?: File | null) => {
    if (!file) return;
    setBusy(key);
    try {
      const res = await api.uploadFile(endpoint, file);
      flash(res.message);
      await Promise.all([load(), onRefresh()]);
    } catch (err: any) {
      flash(`Upload error: ${err.message}`);
    } finally {
      setBusy(null);
    }
  };

  const runAction = async (key: string, fn: () => Promise<{ message?: string }>) => {
    setBusy(key);
    try {
      const res = await fn();
      if (res?.message) flash(res.message);
      await Promise.all([load(), onRefresh()]);
    } catch (err: any) {
      flash(`Error: ${err.message}`);
    } finally {
      setBusy(null);
    }
  };

  const byKey = (k: string) => connectors.find((c) => c.key === k);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">Connections & Sync Center</h2>
          <p className="text-xs text-slate-400">Connect APIs, import exports, or pair the VitalX mobile companion app</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => runAction('demo-load', api.loadDemo)}
            disabled={busy === 'demo-load'}
            className="vx-btn-secondary text-xs"
          >
            <Database className="h-3.5 w-3.5" /> Reload Demo Data
          </button>
          {hasDemo && (
            <button
              onClick={() => runAction('demo-clear', api.clearDemo)}
              disabled={busy === 'demo-clear'}
              className="vx-btn-secondary border-roseAlert/30 text-xs text-roseAlert hover:border-roseAlert"
            >
              <Trash2 className="h-3.5 w-3.5" /> Clear Demo Data
            </button>
          )}
        </div>
      </div>

      {toast && (
        <div className="flex items-center gap-2 rounded-xl border border-pulse/40 bg-pulse/10 px-4 py-3 text-sm text-pulse">
          <CheckCircle2 className="h-4 w-4 shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        {/* Health Connect - Only show on native Android */}
        {isNative && (
          <div className="vx-card p-6">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-pulse/15 text-pulse">
                  <Heart className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-white">Google Health Connect</h3>
                  <p className="text-xs text-slate-400">
                    Auto-syncs Hevy, Cardio, Gadgetbridge, OpenScale & MyFitnessPal
                  </p>
                </div>
              </div>
              <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                hcConfigured && hcStatus.permissionsGranted
                  ? 'border-pulse/30 bg-pulse/15 text-pulse'
                  : 'border-amberWarn/30 bg-amberWarn/15 text-amberWarn'
              }`}>
                {hcConfigured && hcStatus.permissionsGranted
                  ? `${hcStatus.grantedCount}/${hcStatus.totalCount} Granted`
                  : 'Setup Needed'}
              </span>
            </div>

            {!hcConfigured || !hcStatus.permissionsGranted ? (
              <div className="space-y-3">
                <div className="rounded-xl border border-amberWarn/25 bg-amberWarn/5 p-3 text-xs text-slate-300">
                  Grant Health Connect read access for: Hevy workouts, Cardio sessions, Gadgetbridge (sleep, steps, HR), OpenScale (weight), and MyFitnessPal (nutrition).
                </div>
                {hcStatus.error && (
                  <div className="rounded-xl border border-roseAlert/30 bg-roseAlert/10 p-3 text-xs text-roseAlert">
                    {hcStatus.error}
                  </div>
                )}
                <button
                  onClick={async () => {
                    setBusy('health-connect-setup');
                    try {
                      const apiUrl = 'https://vital-x-xi.vercel.app';
                      let token = mobileInfo?.sync_token || '';
                      if (!token) {
                        const freshInfo = await api.getMobileInfo();
                        setMobileInfo(freshInfo);
                        token = freshInfo.sync_token || '';
                      }

                      if (!token) {
                        flash('Could not load sync token from API');
                        return;
                      }

                      const result = await healthConnectSync.setupSync(apiUrl, token);
                      flash(result.message || 'Health Connect configured and synced!');
                      await Promise.all([load(), onRefresh()]);
                    } catch (err: any) {
                      flash(`Setup failed: ${err.message}`);
                      await load();
                    } finally {
                      setBusy(null);
                    }
                  }}
                  disabled={busy === 'health-connect-setup'}
                  className="vx-btn-primary w-full text-sm"
                >
                  <Settings className="h-4 w-4" />{' '}
                  {busy === 'health-connect-setup' ? 'Requesting & Syncing...' : 'Grant Health Connect & Sync'}
                </button>
                <button
                  onClick={async () => {
                    try {
                      await healthConnectSync.openSettings();
                    } catch (err: any) {
                      flash(`Could not open Health Connect: ${err.message}`);
                    }
                  }}
                  className="vx-btn-secondary w-full text-xs"
                >
                  Open Health Connect Permissions
                </button>
              </div>
            ) : (
              <div className="space-y-3">
                <div className="rounded-xl border border-pulse/25 bg-pulse/5 p-3 text-xs text-slate-300">
                  ✓ Health Connect active ({hcStatus.grantedCount}/{hcStatus.totalCount} permissions) — Background sync runs every 12 hours.
                  {hcStatus.lastMessage && (
                    <div className="mt-1 text-slate-400">{hcStatus.lastMessage}</div>
                  )}
                </div>
                {hcStatus.error && (
                  <div className="rounded-xl border border-roseAlert/30 bg-roseAlert/10 p-3 text-xs text-roseAlert">
                    {hcStatus.error}
                  </div>
                )}
                <button
                  onClick={async () => {
                    setBusy('health-connect-sync');
                    try {
                      const result = await healthConnectSync.manualSync();
                      flash(result.message || 'Sync completed!');
                      await Promise.all([load(), onRefresh()]);
                    } catch (err: any) {
                      flash(`Sync failed: ${err.message}`);
                    } finally {
                      setBusy(null);
                    }
                  }}
                  disabled={busy === 'health-connect-sync'}
                  className="vx-btn-primary w-full text-sm"
                >
                  <RefreshCw className="h-4 w-4" />{' '}
                  {busy === 'health-connect-sync' ? 'Syncing...' : 'Sync Now'}
                </button>
                {!hcStatus.allPermissionsGranted && (
                  <div className="flex gap-2">
                    <button
                      onClick={async () => {
                        try {
                          await healthConnectSync.requestPermissions();
                          await load();
                        } catch (err: any) {
                          flash(`Permission request failed: ${err.message}`);
                        }
                      }}
                      className="vx-btn-secondary flex-1 text-xs"
                    >
                      Grant Missing Permissions
                    </button>
                    <button
                      onClick={() => healthConnectSync.openSettings()}
                      className="vx-btn-secondary flex-1 text-xs"
                    >
                      Open Health Connect
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        )}
        
        {/* Hevy */}
        <div className="vx-card p-6">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-white">Hevy Workouts</h3>
              <p className="text-xs text-slate-400">Sync sessions through Health Connect. Shared links can supply sets. CSV import is also available.</p>
            </div>
            <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${statusBadge(byKey('hevy')?.status || 'ready')}`}>
              {byKey('hevy')?.status || 'ready'}
            </span>
          </div>
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-borderSubtle bg-obsidian/40 px-4 py-5 text-center transition hover:border-violetLift/60">
            <Upload className="mb-1.5 h-5 w-5 text-violetLift" />
            <span className="text-sm font-medium text-slate-200">Upload Hevy Workouts CSV</span>
            <span className="mt-0.5 text-xs text-slate-500">No Pro subscription required — imports sets, reps, RPE & PRs</span>
            <input type="file" accept=".csv" className="hidden" onChange={(e) => handleUpload('hevy-csv', '/api/v1/connectors/hevy/import', e.target.files?.[0])} />
          </label>
          <details className="mt-3 text-xs text-slate-400">
            <summary className="cursor-pointer hover:text-slate-200">Optional: Hevy Pro API Key Sync</summary>
            <div className="mt-2 flex gap-2">
              <input
                type="password"
                placeholder={byKey('hevy')?.config?.api_key_set ? 'API key saved (enter to replace)' : 'Paste Hevy Pro API key'}
                value={hevyKey}
                onChange={(e) => setHevyKey(e.target.value)}
                className="vx-input"
              />
              <button
                onClick={() =>
                  runAction('hevy-save', async () => {
                    await api.updateConnector('hevy', { api_key: hevyKey });
                    setHevyKey('');
                    return { message: 'Hevy API key saved.' };
                  })
                }
                className="vx-btn-secondary shrink-0 text-xs"
              >
                Save
              </button>
              <button 
                onClick={() => runAction('hevy-fix-volumes', api.fixWorkoutVolumes)} 
                disabled={busy === 'hevy-fix-volumes'} 
                className="vx-btn-secondary shrink-0 text-xs border-cyanGlow/30 text-cyanGlow hover:bg-cyanGlow/10"
                title="Recalculate workout volumes from sets. Use this if workouts show 0kg despite having exercises."
              >
                <RefreshCw className="h-3.5 w-3.5" /> Fix Volumes
              </button>
            </div>
          </details>
          {byKey('hevy')?.last_message && <p className="mt-2.5 text-xs text-slate-500">{byKey('hevy')?.last_message}</p>}
        </div>

        {/* Cardio */}
        <div className="vx-card p-6">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-white">Cardio</h3>
              <p className="text-xs text-slate-400">Cardio sessions sync through Health Connect and appear in Training.</p>
            </div>
          </div>
          <p className="rounded-xl border border-cyanGlow/20 bg-cyanGlow/5 p-3 text-xs text-slate-300">
            No separate cardio connection is needed. Enable exercise, distance, and heart-rate sharing in Health Connect.
          </p>
        </div>

        {/* Simple Weight Tracker */}
        <div className="vx-card p-6">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h3 className="text-base font-bold text-white">OpenScale</h3>
              <p className="text-xs text-slate-400">Sync weight and body fat through Health Connect, or import a CSV/JSON export.</p>
            </div>
            <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${statusBadge(byKey('simple_weight_tracker')?.status || 'ready')}`}>
              {byKey('simple_weight_tracker')?.status || 'ready'}
            </span>
          </div>
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-borderSubtle bg-obsidian/40 px-4 py-6 text-center transition hover:border-pulse/60">
            <Upload className="mb-2 h-6 w-6 text-violetLift" />
            <span className="text-sm font-medium text-slate-200">Upload weight CSV or JSON</span>
            <span className="mt-1 text-xs text-slate-500">Auto-detects date, weight (kg/lbs), body fat %, BMI, notes</span>
            <input
              type="file"
              accept=".csv,.json"
              className="hidden"
              onChange={(e) => handleUpload('weight', '/api/v1/connectors/weight/import', e.target.files?.[0])}
            />
          </label>
          {byKey('simple_weight_tracker')?.last_message && (
            <p className="mt-2.5 text-xs text-slate-500">{byKey('simple_weight_tracker')?.last_message}</p>
          )}
        </div>

        {/* Huawei Health Kit Cloud API (Direct OAuth 2.0) */}
        <div className="vx-card p-6">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div>
              <h3 className="text-base font-bold text-white">Huawei Health Kit (Cloud API)</h3>
              <p className="text-xs text-slate-400">Free direct OAuth sync for sleep, naps, steps, HR, resting HR & cardio — no paid bridge app</p>
            </div>
            <span className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${statusBadge(byKey('huawei_health')?.status || 'ready')}`}>
              {byKey('huawei_health')?.status || 'ready'}
            </span>
          </div>

          <div className="space-y-3 rounded-xl border border-borderSubtle bg-obsidian/40 p-3.5 text-xs">
            <div className="text-slate-400">
              Redirect URI for AppGallery Connect:{' '}
              <code className="break-all text-cyanGlow">
                {`${Capacitor.isNativePlatform() ? 'https://vital-x-xi.vercel.app' : window.location.origin}/api/v1/connectors/huawei/callback`}
              </code>
            </div>

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              <input
                type="text"
                placeholder="Huawei Client ID (App ID)"
                value={huaweiClientId}
                onChange={(e) => setHuaweiClientId(e.target.value)}
                className="vx-input text-xs"
              />
              <input
                type="password"
                placeholder={byKey('huawei_health')?.config?.client_secret_set ? 'Client Secret saved (enter to replace)' : 'Huawei Client Secret'}
                value={huaweiClientSecret}
                onChange={(e) => setHuaweiClientSecret(e.target.value)}
                className="vx-input text-xs"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={huaweiRegion}
                onChange={(e) => setHuaweiRegion(e.target.value)}
                className="vx-input max-w-[220px] text-xs"
              >
                <option value="global">Global / India / Asia-Pacific</option>
                <option value="eu">Europe (EU)</option>
                <option value="cn">China</option>
              </select>
              <button
                onClick={() =>
                  runAction('huawei-save', async () => {
                    const payload: Record<string, any> = {
                      client_id: huaweiClientId.trim(),
                      region: huaweiRegion,
                    };
                    if (huaweiClientSecret.trim()) {
                      payload.client_secret = huaweiClientSecret.trim();
                    }
                    await api.updateConnector('huawei_health', payload);
                    setHuaweiClientSecret('');
                    return { message: 'Huawei Health Kit credentials saved.' };
                  })
                }
                disabled={busy === 'huawei-save' || !huaweiClientId.trim()}
                className="vx-btn-secondary text-xs"
              >
                Save Credentials
              </button>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={async () => {
                  setBusy('huawei-auth');
                  try {
                    const { auth_url } = await api.getHuaweiAuthUrl();
                    window.location.href = auth_url;
                  } catch (err: any) {
                    flash(`Huawei auth error: ${err.message}`);
                  } finally {
                    setBusy(null);
                  }
                }}
                disabled={busy === 'huawei-auth'}
                className="vx-btn-primary text-xs"
              >
                {byKey('huawei_health')?.config?.access_token_set || byKey('huawei_health')?.config?.refresh_token_set
                  ? 'Reconnect Huawei ID'
                  : 'Connect Huawei ID'}
              </button>

              {(byKey('huawei_health')?.config?.access_token_set || byKey('huawei_health')?.config?.refresh_token_set) && (
                <>
                  <button
                    onClick={() => runAction('huawei-sync', () => api.syncHuawei(90))}
                    disabled={busy === 'huawei-sync'}
                    className="vx-btn-secondary border-pulse/40 text-xs text-pulse hover:bg-pulse/10"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> {busy === 'huawei-sync' ? 'Syncing...' : 'Sync Now'}
                  </button>
                  <button
                    onClick={() => runAction('huawei-disconnect', api.disconnectHuawei)}
                    disabled={busy === 'huawei-disconnect'}
                    className="vx-btn-secondary text-xs text-roseAlert hover:border-roseAlert/50"
                  >
                    Disconnect
                  </button>
                </>
              )}
            </div>
          </div>

          <label className="mt-3 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-borderSubtle bg-obsidian/40 px-4 py-4 text-center transition hover:border-cyanGlow/60">
            <Upload className="mb-1.5 h-5 w-5 text-cyanGlow" />
            <span className="text-xs font-medium text-slate-200">Optional: Manual .ZIP / .JSON / .CSV Biometrics Import</span>
            <input
              type="file"
              accept=".zip,.json,.csv"
              className="hidden"
              onChange={(e) => handleUpload('huawei', '/api/v1/connectors/huawei/import', e.target.files?.[0])}
            />
          </label>
          {byKey('huawei_health')?.last_message && (
            <p className="mt-2.5 text-xs text-slate-500">{byKey('huawei_health')?.last_message}</p>
          )}
        </div>

        {/* MyFitnessPal */}
        <div className="vx-card p-6">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <UtensilsCrossed className="h-4 w-4 text-amberWarn" />
              <div>
                <h3 className="text-base font-bold text-white">MyFitnessPal</h3>
                <p className="text-xs text-slate-400">Auto-synced via Android Health Connect or CSV import</p>
              </div>
            </div>
            <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${statusBadge(byKey('myfitnesspal')?.status || 'ready')}`}>
              {byKey('myfitnesspal')?.status || 'ready'}
            </span>
          </div>
          <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-borderSubtle bg-obsidian/40 px-4 py-6 text-center transition hover:border-amberWarn/60">
            <Upload className="mb-2 h-6 w-6 text-amberWarn" />
            <span className="text-sm font-medium text-slate-200">Upload MyFitnessPal Nutrition CSV</span>
            <span className="mt-1 text-xs text-slate-500">Imports daily meals, calories, protein, carbs, fat, fiber & sodium</span>
            <input
              type="file"
              accept=".csv"
              className="hidden"
              onChange={(e) => handleUpload('mfp', '/api/v1/connectors/myfitnesspal/import', e.target.files?.[0])}
            />
          </label>
          {byKey('myfitnesspal')?.last_message && (
            <p className="mt-2.5 text-xs text-slate-500">{byKey('myfitnesspal')?.last_message}</p>
          )}
        </div>

        {/* Auto Sync Schedule */}
        <div className="vx-card p-6">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-pulse" />
              <div>
                <h3 className="text-base font-bold text-white">Auto Sync Schedule (4× Daily)</h3>
                <p className="text-xs text-slate-400">Syncs Hevy and refreshes the AI brief across the day</p>
              </div>
            </div>
            <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={schedEnabled}
                onChange={(e) => setSchedEnabled(e.target.checked)}
                className="accent-pulse"
              />
              Enabled
            </label>
          </div>
          <label className="mb-1 block text-xs text-slate-400">Daily Sync Slots (24h local time, comma-separated)</label>
          <input value={slotsText} onChange={(e) => setSlotsText(e.target.value)} className="vx-input" />
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              onClick={() =>
                runAction('sched-save', async () => {
                  const slots = slotsText
                    .split(',')
                    .map((s) => s.trim())
                    .filter(Boolean);
                  const res = await api.updateSyncSchedule({ enabled: schedEnabled, slots, auto_analyze_after_sync: true });
                  return { message: `Saved schedule: ${res.slots.join(', ')}` };
                })
              }
              className="vx-btn-secondary text-xs"
            >
              Save Schedule
            </button>
            <button
              onClick={() =>
                runAction('sync-all', async () => {
                  await api.syncAllSources();
                  return { message: 'Triggered unified sync across all cloud sources + AI refresh.' };
                })
              }
              disabled={busy === 'sync-all'}
              className="vx-btn-primary text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" /> {busy === 'sync-all' ? 'Syncing...' : 'Sync All Sources Now'}
            </button>
          </div>
          {schedule?.last_message && <p className="mt-2.5 text-xs text-slate-500">{schedule.last_message}</p>}
        </div>
      </div>

      {/* Mobile Companion + AI Provider */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="vx-card p-6">
          <div className="mb-3 flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-pulse/15 text-pulse">
              <Smartphone className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">VitalX Mobile Companion (Health Connect)</h3>
              <p className="text-xs text-slate-400">Reads Hevy, cardio, Gadgetbridge, MyFitnessPal and OpenScale via Health Connect.</p>
            </div>
          </div>
          {mobileInfo && (
            <div className="space-y-2.5 rounded-xl border border-borderSubtle bg-obsidian/60 p-4 text-xs">
              <div className="flex justify-between gap-2">
                <span className="text-slate-400">API Server URL</span>
                <code className="text-pulse">{mobileInfo.api_url}</code>
              </div>
              <div className="flex justify-between gap-2">
                <span className="text-slate-400">Sync Token</span>
                <code className="text-cyanGlow">{mobileInfo.sync_token}</code>
              </div>
              <div className="border-t border-borderSubtle/70 pt-2.5 text-slate-400">
                {mobileInfo.instructions.map((line, i) => (
                  <p key={i} className="mt-1">
                    {line}
                  </p>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="vx-card p-6">
          <div className="mb-3 flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-violetLift/15 text-violetLift">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">AI Recovery Engine</h3>
              <p className="text-xs text-slate-400">Use Built-in Coach (no key), Gemini, OpenAI, Anthropic, or Ollama</p>
            </div>
          </div>
          <div className="space-y-3">
            <select value={aiProvider} onChange={(e) => setAiProvider(e.target.value)} className="vx-input">
              <option value="builtin">Built-in Sports Science Engine (Free, Local)</option>
              <option value="gemini">Google Gemini API</option>
              <option value="openai">OpenAI API</option>
              <option value="anthropic">Anthropic Claude API</option>
              <option value="ollama">Local Ollama</option>
            </select>
            {aiProvider !== 'builtin' && aiProvider !== 'ollama' && (
              <input
                type="password"
                placeholder={`Paste ${aiProvider.toUpperCase()} API key`}
                value={aiKey}
                onChange={(e) => setAiKey(e.target.value)}
                className="vx-input"
              />
            )}
            <input
              type="text"
              placeholder="Model name (e.g. gemini-2.5-flash, gpt-4o-mini)"
              value={aiModel}
              onChange={(e) => setAiModel(e.target.value)}
              className="vx-input"
            />
            <button
              onClick={() =>
                runAction('ai-save', async () => {
                  const payload: Record<string, any> = { provider: aiProvider };
                  if (aiProvider === 'gemini') {
                    if (aiKey) payload.gemini_api_key = aiKey;
                    payload.gemini_model = aiModel;
                  } else if (aiProvider === 'openai') {
                    if (aiKey) payload.openai_api_key = aiKey;
                    payload.openai_model = aiModel;
                  } else if (aiProvider === 'anthropic') {
                    if (aiKey) payload.anthropic_api_key = aiKey;
                    payload.anthropic_model = aiModel;
                  } else if (aiProvider === 'ollama') {
                    payload.ollama_model = aiModel;
                  }
                  await api.updateConnector('ai_provider', payload);
                  setAiKey('');
                  return { message: `AI engine switched to ${aiProvider}.` };
                })
              }
              className="vx-btn-primary text-xs"
            >
              Save AI Settings
            </button>
          </div>
        </div>
      </div>

      {/* Sync Activity Log */}
      <div className="vx-card p-6">
        <h3 className="mb-3 text-sm font-bold text-white">Recent Sync & Import Logs</h3>
        <div className="space-y-2 text-xs">
          {logs.slice(0, 8).map((l) => (
            <div key={l.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-obsidian/50 px-3 py-2">
              <div className="flex items-center gap-2">
                <span
                  className={`h-2 w-2 rounded-full ${
                    l.status === 'success' ? 'bg-pulse' : l.status === 'error' ? 'bg-roseAlert' : 'bg-cyanGlow'
                  }`}
                />
                <span className="font-semibold uppercase text-slate-300">{l.source}</span>
                <span className="text-slate-400">{l.message}</span>
              </div>
              <span className="text-slate-500">{new Date(l.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

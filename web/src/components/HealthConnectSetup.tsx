import React, { useState, useEffect } from 'react';
import { Smartphone, Save, CheckCircle2 } from 'lucide-react';
import { Capacitor } from '@capacitor/core';
import HealthConnect from '../plugins/healthconnect';
import { healthConnectSync } from '../services/healthConnectSync';

export function HealthConnectSetup() {
  const [apiUrl, setApiUrl] = useState('https://vital-x-xi.vercel.app');
  const [apiToken, setApiToken] = useState('');
  const [isConfigured, setIsConfigured] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (Capacitor.isNativePlatform()) {
      loadConfig();
    }
  }, []);

  const loadConfig = async () => {
    try {
      const { apiBaseUrl, apiToken: token } = await HealthConnect.getApiConfig();
      if (apiBaseUrl) setApiUrl(apiBaseUrl);
      if (token) {
        setApiToken(token);
        setIsConfigured(true);
      }
    } catch (err) {
      console.error('Failed to load config:', err);
    }
  };

  const handleSave = async () => {
    if (!apiUrl || !apiToken) {
      setError('Please enter both API URL and token');
      return;
    }

    setIsSaving(true);
    setError(null);
    setSuccess(false);

    try {
      await healthConnectSync.setupSync(apiUrl, apiToken);
      setIsConfigured(true);
      setSuccess(true);
      setTimeout(() => setSuccess(false), 3000);
    } catch (err: any) {
      setError(err.message || 'Failed to setup sync');
    } finally {
      setIsSaving(false);
    }
  };

  if (!Capacitor.isNativePlatform()) {
    return null;
  }

  return (
    <div className="rounded-lg border border-borderSubtle bg-surface p-4">
      <div className="flex items-center gap-2 mb-4">
        <Smartphone className="h-5 w-5 text-pulse" />
        <h3 className="text-base font-medium text-white">Health Connect Setup</h3>
      </div>

      <div className="space-y-3">
        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">
            API URL
          </label>
          <input
            type="url"
            value={apiUrl}
            onChange={(e) => setApiUrl(e.target.value)}
            placeholder="https://your-api.vercel.app"
            className="w-full px-3 py-2 bg-bgApp border border-borderSubtle rounded-md text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-pulse"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Sync Token
          </label>
          <input
            type="password"
            value={apiToken}
            onChange={(e) => setApiToken(e.target.value)}
            placeholder="Enter your sync token"
            className="w-full px-3 py-2 bg-bgApp border border-borderSubtle rounded-md text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-pulse"
          />
          <p className="text-xs text-slate-500 mt-1">
            Get your token from the VitalX API settings
          </p>
        </div>

        {error && (
          <div className="text-xs text-roseAlert bg-roseAlert/10 border border-roseAlert/20 rounded px-3 py-2">
            {error}
          </div>
        )}

        {success && (
          <div className="text-xs text-pulse bg-pulse/10 border border-pulse/20 rounded px-3 py-2 flex items-center gap-2">
            <CheckCircle2 className="h-3.5 w-3.5" />
            Health Connect configured successfully!
          </div>
        )}

        <button
          onClick={handleSave}
          disabled={isSaving}
          className="w-full flex items-center justify-center gap-2 px-4 py-2 bg-pulse hover:bg-pulse/90 disabled:bg-pulse/50 text-white text-sm font-medium rounded-md transition-colors"
        >
          {isSaving ? (
            <>
              <div className="h-4 w-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Setting up...
            </>
          ) : (
            <>
              <Save className="h-4 w-4" />
              {isConfigured ? 'Update Configuration' : 'Setup Health Connect'}
            </>
          )}
        </button>
      </div>

      {isConfigured && (
        <div className="mt-3 pt-3 border-t border-borderSubtle">
          <p className="text-xs text-slate-400">
            Background sync runs every 12 hours. Manual sync available in the header.
          </p>
        </div>
      )}
    </div>
  );
}

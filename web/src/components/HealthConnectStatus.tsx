import React, { useEffect, useState } from 'react';
import { Smartphone, CheckCircle2, AlertCircle, Loader2 } from 'lucide-react';
import { Capacitor } from '@capacitor/core';
import { healthConnectSync, type SyncStatus } from '../services/healthConnectSync';

export function HealthConnectStatus() {
  const [status, setStatus] = useState<SyncStatus>(healthConnectSync.getStatus());
  const [isNative, setIsNative] = useState(false);

  useEffect(() => {
    setIsNative(Capacitor.isNativePlatform());
    const unsubscribe = healthConnectSync.subscribe(setStatus);
    return unsubscribe;
  }, []);

  if (!isNative) {
    return null;
  }

  const formatLastSync = (timestamp: number | null) => {
    if (!timestamp) return 'Never';
    
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);
    
    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins}m ago`;
    
    const diffHours = Math.floor(diffMins / 60);
    if (diffHours < 24) return `${diffHours}h ago`;
    
    const diffDays = Math.floor(diffHours / 24);
    return `${diffDays}d ago`;
  };

  return (
    <div className="flex items-center gap-2 text-xs">
      <div className="flex items-center gap-1.5 rounded-full border border-borderSubtle bg-surface px-2.5 py-1">
        <Smartphone className="h-3 w-3 text-pulse" />
        {status.syncing ? (
          <>
            <Loader2 className="h-3 w-3 animate-spin text-pulse" />
            <span className="text-slate-300">Syncing...</span>
          </>
        ) : status.error ? (
          <>
            <AlertCircle className="h-3 w-3 text-roseAlert" />
            <span className="text-roseAlert">Sync error</span>
          </>
        ) : status.lastSyncTime ? (
          <>
            <CheckCircle2 className="h-3 w-3 text-pulse" />
            <span className="text-slate-300">
              Synced {formatLastSync(status.lastSyncTime)}
            </span>
          </>
        ) : (
          <span className="text-slate-400">Not synced</span>
        )}
      </div>
    </div>
  );
}

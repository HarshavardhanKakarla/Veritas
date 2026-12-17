import { useEffect, useState } from 'react';
import { AuditHistory } from './components/AuditHistory';
import { DiscrepancyTable } from './components/DiscrepancyTable';
import { WarehouseEditor } from './components/WarehouseEditor';
import { WarehouseMap } from './components/WarehouseMap';
import { AuditRun, Discrepancy, Slot, Telemetry } from './types';

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000';

export default function App() {
  const [slots, setSlots] = useState<Slot[]>([]);
  const [audits, setAudits] = useState<AuditRun[]>([]);
  const [selectedAudit, setSelectedAudit] = useState<string>('');
  const [auditScope, setAuditScope] = useState<string>('ALL');
  const [showEditor, setShowEditor] = useState<boolean>(false);
  const [pickedCoords, setPickedCoords] = useState<{ x: number; y: number } | null>(null);
  const [wsConnected, setWsConnected] = useState<boolean>(false);
  const [discrepancies, setDiscrepancies] = useState<Discrepancy[]>([]);
  const [telemetry, setTelemetry] = useState<Telemetry>({
    pose: { x: -7.0, y: 0.0, yaw: 0.0 },
    nav_status: 'IDLE',
    frame_b64: '',
  });

  const loadData = async () => {
    const [sRes, aRes] = await Promise.all([
      fetch(`${API_BASE}/api/v1/slots`),
      fetch(`${API_BASE}/api/v1/audits`),
    ]);
    if (sRes.ok) setSlots(await sRes.json());
    if (aRes.ok) {
      const list: AuditRun[] = await aRes.json();
      setAudits(list);
      if (!selectedAudit && list.length > 0) setSelectedAudit(list[0].audit_id);
    }
  };

  useEffect(() => {
    loadData();
    let ws: WebSocket | null = null;
    let retryTimer: number | undefined;
    let retryMs = 1000;
    let cancelled = false;

    const connectWs = () => {
      if (cancelled) return;
      const wsUrl = API_BASE.replace(/^http/, 'ws') + '/ws/telemetry';
      ws = new WebSocket(wsUrl);
      ws.onopen = () => {
        setWsConnected(true);
        retryMs = 1000;
      };
      ws.onmessage = (ev) => {
        try {
          setTelemetry(JSON.parse(ev.data));
        } catch {
          // ignore malformed telemetry
        }
      };
      ws.onclose = () => {
        setWsConnected(false);
        if (!cancelled) {
          retryTimer = window.setTimeout(connectWs, retryMs);
          retryMs = Math.min(retryMs * 2, 15000);
        }
      };
    };

    connectWs();
    return () => {
      cancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
      ws?.close();
    };
  }, []);

  const refreshSelectedDiscrepancies = async (auditId: string) => {
    if (!auditId) return;
    const res = await fetch(`${API_BASE}/api/v1/audits/${auditId}/discrepancies`);
    if (res.ok) setDiscrepancies(await res.json());
  };

  useEffect(() => {
    refreshSelectedDiscrepancies(selectedAudit);
  }, [selectedAudit, telemetry.nav_status]);

  useEffect(() => {
    if (telemetry.nav_status.startsWith('SCANNING:') || telemetry.nav_status.startsWith('COMPLETED:')) {
      loadData();
    }
  }, [telemetry.nav_status]);

  const startNewAudit = async () => {
    let body: { aisle?: string; slot_ids?: string[] } = {};
    if (auditScope.startsWith('AISLE:')) {
      body = { aisle: auditScope.replace('AISLE:', '') };
    } else if (auditScope.startsWith('SLOT:')) {
      body = { slot_ids: [auditScope.replace('SLOT:', '')] };
    }

    const res = await fetch(`${API_BASE}/api/v1/audits/simulate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (res.ok) {
      const data = await res.json();
      setSelectedAudit(data.audit_id);
      loadData();
    }
  };

  const resolveDiscrepancy = async (id: number) => {
    await fetch(`${API_BASE}/api/v1/discrepancies/${id}/resolve`, { method: 'PATCH' });
    setDiscrepancies((prev) => prev.map((d) => (d.discrepancy_id === id ? { ...d, resolved: true } : d)));
  };

  const totalExpectedUnits = slots.reduce((acc, s) => acc + s.expected_qty, 0);
  const aisles = Array.from(new Set(slots.map((s) => s.aisle))).sort();

  return (
    <div style={{ maxWidth: 1280, margin: '0 auto', padding: 24, display: 'flex', flexDirection: 'column', gap: 18 }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Veritas — ROS 2 Warehouse Inventory Auditor</h1>
          <span style={{ fontSize: 13, color: '#94a3b8' }}>
            <span style={{ color: wsConnected ? '#22c55e' : '#f59e0b', marginRight: 8 }}>
              ● {wsConnected ? 'Live' : 'Reconnecting'}
            </span>
            Nav Status: <strong>{telemetry.nav_status}</strong> • Expected Units: <strong>{totalExpectedUnits}</strong>
          </span>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <button
            className="btn"
            style={{ background: showEditor ? '#475569' : '#1e293b', border: '1px solid #334155' }}
            onClick={() => setShowEditor((v) => !v)}
          >
            {showEditor ? 'Hide Warehouse Editor' : 'Modify Warehouse'}
          </button>
          <select
            value={auditScope}
            onChange={(e) => setAuditScope(e.target.value)}
            style={{
              background: '#1e293b',
              color: '#f8fafc',
              border: '1px solid #334155',
              borderRadius: 8,
              padding: '8px 12px',
              fontSize: 13,
            }}
          >
            <option value="ALL">Full Warehouse (All Aisles)</option>
            {aisles.map((a) => (
              <option key={a} value={`AISLE:${a}`}>Aisle {a} Only</option>
            ))}
            {slots.map((s) => (
              <option key={s.slot_id} value={`SLOT:${s.slot_id}`}>
                Slot: {s.slot_id} ({s.expected_sku})
              </option>
            ))}
          </select>
          <button className="btn" onClick={startNewAudit}>Run Simulated Audit</button>
        </div>
      </header>

      {showEditor && (
        <WarehouseEditor
          slots={slots}
          apiBase={API_BASE}
          pickedCoords={pickedCoords}
          onChanged={loadData}
        />
      )}

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 16 }}>
        <WarehouseMap
          slots={slots}
          discrepancies={discrepancies}
          robotPose={telemetry.pose}
          pickMode={showEditor}
          onMapClick={(x, y) => {
            if (showEditor) setPickedCoords({ x, y });
          }}
        />
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Live Perception Feed</h3>
          {telemetry.frame_b64 ? (
            <img
              src={`data:image/jpeg;base64,${telemetry.frame_b64}`}
              alt="Perception stream"
              style={{ width: '100%', borderRadius: 8 }}
            />
          ) : (
            <div style={{ height: 220, display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#0f172a', borderRadius: 8, color: '#64748b', fontSize: 13 }}>
              Waiting for ROS 2 camera stream...
            </div>
          )}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 16 }}>
        <DiscrepancyTable discrepancies={discrepancies} onResolve={resolveDiscrepancy} />
        <AuditHistory audits={audits} selectedAuditId={selectedAudit} onSelect={setSelectedAudit} apiBase={API_BASE} />
      </div>
    </div>
  );
}


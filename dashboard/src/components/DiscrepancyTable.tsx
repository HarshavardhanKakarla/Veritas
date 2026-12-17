import React, { useState } from 'react';
import { Discrepancy } from '../types';

interface Props {
  discrepancies: Discrepancy[];
  onResolve: (id: number) => void;
}

export const DiscrepancyTable: React.FC<Props> = ({ discrepancies, onResolve }) => {
  const [selected, setSelected] = useState<Discrepancy | null>(null);

  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>Discrepancies Detected ({discrepancies.length})</h3>
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '1px solid #334155', color: '#94a3b8' }}>
              <th style={{ padding: 8 }}>Slot</th>
              <th style={{ padding: 8 }}>Type</th>
              <th style={{ padding: 8 }}>Expected</th>
              <th style={{ padding: 8 }}>Observed</th>
              <th style={{ padding: 8 }}>Confidence</th>
              <th style={{ padding: 8 }}>Action</th>
            </tr>
          </thead>
          <tbody>
            {discrepancies.length === 0 && (
              <tr>
                <td colSpan={6} style={{ padding: 14, color: '#64748b', textAlign: 'center' }}>
                  No discrepancies flagged for the selected audit.
                </td>
              </tr>
            )}
            {discrepancies.map((d) => (
              <tr
                key={d.discrepancy_id}
                onClick={() => setSelected(d)}
                style={{ borderBottom: '1px solid #1e293b', cursor: 'pointer' }}
              >
                <td style={{ padding: 8, fontWeight: 600 }}>{d.slot_id}</td>
                <td style={{ padding: 8 }}>
                  <span
                    style={{
                      padding: '2px 8px',
                      borderRadius: 999,
                      background: d.resolved ? '#1e293b' : '#7f1d1d',
                      color: d.resolved ? '#94a3b8' : '#fecaca',
                      fontSize: 11,
                    }}
                  >
                    {d.discrepancy_type}
                  </span>
                </td>
                <td style={{ padding: 8 }}>
                  {d.expected_sku} × {d.expected_qty}
                </td>
                <td style={{ padding: 8 }}>
                  {d.observed_sku} × {d.observed_qty}
                </td>
                <td style={{ padding: 8 }}>{(d.confidence * 100).toFixed(0)}%</td>
                <td style={{ padding: 8 }} onClick={(e) => e.stopPropagation()}>
                  {d.resolved ? (
                    <span style={{ color: '#22c55e' }}>Resolved</span>
                  ) : (
                    <button
                      className="btn"
                      style={{ padding: '4px 10px', fontSize: 12 }}
                      onClick={() => onResolve(d.discrepancy_id)}
                    >
                      Resolve
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {selected && (
        <div
          onClick={() => setSelected(null)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(2, 6, 23, 0.75)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 50,
          }}
        >
          <div
            className="card"
            onClick={(e) => e.stopPropagation()}
            style={{ width: 420, maxWidth: '90vw', display: 'flex', flexDirection: 'column', gap: 10 }}
          >
            <h3 style={{ margin: 0 }}>Discrepancy Details — {selected.slot_id}</h3>
            <div style={{ fontSize: 13, color: '#cbd5e1', lineHeight: 1.6 }}>
              <div><strong>Type:</strong> {selected.discrepancy_type}</div>
              <div><strong>Expected:</strong> {selected.expected_sku} × {selected.expected_qty}</div>
              <div><strong>Observed:</strong> {selected.observed_sku} × {selected.observed_qty}</div>
              <div><strong>Confidence:</strong> {(selected.confidence * 100).toFixed(1)}%</div>
              <div><strong>Audit ID:</strong> {selected.audit_id}</div>
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 6 }}>
              {!selected.resolved && (
                <button
                  className="btn"
                  onClick={() => {
                    onResolve(selected.discrepancy_id);
                    setSelected(null);
                  }}
                >
                  Mark Resolved
                </button>
              )}
              <button className="btn" style={{ background: '#334155' }} onClick={() => setSelected(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

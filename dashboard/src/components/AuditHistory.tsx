import React from 'react';
import { AuditRun } from '../types';

interface Props {
  audits: AuditRun[];
  selectedAuditId: string;
  onSelect: (auditId: string) => void;
  apiBase: string;
}

export const AuditHistory: React.FC<Props> = ({ audits, selectedAuditId, onSelect, apiBase }) => {
  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>Audit History</h3>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {audits.map((a) => (
          <div
            key={a.audit_id}
            onClick={() => onSelect(a.audit_id)}
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              padding: 10,
              borderRadius: 8,
              cursor: 'pointer',
              background: a.audit_id === selectedAuditId ? '#1e293b' : '#0f172a',
              border: a.audit_id === selectedAuditId ? '1px solid #3b82f6' : '1px solid #1e293b',
            }}
          >
            <div>
              <div style={{ fontWeight: 600, fontSize: 14 }}>Audit #{a.audit_id}</div>
              <div style={{ fontSize: 12, color: '#94a3b8' }}>
                {a.status} • {a.total_slots_scanned} slots • {a.discrepancy_count} issues
              </div>
            </div>
            <div style={{ display: 'flex', gap: 6 }}>
              <a
                href={`${apiBase}/api/v1/audits/${a.audit_id}/report?format=pdf`}
                target="_blank"
                rel="noreferrer"
                className="btn"
                style={{ fontSize: 11, textDecoration: 'none', padding: '4px 8px' }}
                onClick={(e) => e.stopPropagation()}
              >
                PDF
              </a>
              <a
                href={`${apiBase}/api/v1/audits/${a.audit_id}/report?format=csv`}
                target="_blank"
                rel="noreferrer"
                className="btn"
                style={{ fontSize: 11, textDecoration: 'none', padding: '4px 8px', background: '#334155' }}
                onClick={(e) => e.stopPropagation()}
              >
                CSV
              </a>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};


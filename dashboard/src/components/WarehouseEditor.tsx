import React, { useState } from 'react';
import { Slot } from '../types';

interface Props {
  slots: Slot[];
  apiBase: string;
  pickedCoords?: { x: number; y: number } | null;
  onChanged: () => void;
}

const inputStyle: React.CSSProperties = {
  background: '#0f172a',
  color: '#f8fafc',
  border: '1px solid #334155',
  borderRadius: 6,
  padding: '6px 8px',
  fontSize: 12,
  width: '100%',
  boxSizing: 'border-box',
};

export const WarehouseEditor: React.FC<Props> = ({ slots, apiBase, pickedCoords, onChanged }) => {
  const [slotId, setSlotId] = useState('D1-R06-T1-S1');
  const [aisle, setAisle] = useState('D');
  const [rackId, setRackId] = useState('rack_D1');
  const [tier, setTier] = useState(1);
  const [mapX, setMapX] = useState(8.5);
  const [mapY, setMapY] = useState(3.0);
  const [waypointX, setWaypointX] = useState(8.5);
  const [waypointY, setWaypointY] = useState(1.9);

  React.useEffect(() => {
    if (pickedCoords) {
      setMapX(pickedCoords.x);
      setMapY(pickedCoords.y);
      setWaypointX(pickedCoords.x);
      setWaypointY(Number((pickedCoords.y >= 0 ? pickedCoords.y - 1.1 : pickedCoords.y + 1.1).toFixed(1)));
    }
  }, [pickedCoords]);
  const [expectedSku, setExpectedSku] = useState('SKU-ELEC01');
  const [expectedQty, setExpectedQty] = useState(4);
  const [error, setError] = useState('');

  const [editingSlotId, setEditingSlotId] = useState<string | null>(null);
  const [editSku, setEditSku] = useState('');
  const [editQty, setEditQty] = useState(0);
  const [editMapX, setEditMapX] = useState(0);
  const [editMapY, setEditMapY] = useState(0);
  const [editWpX, setEditWpX] = useState(0);
  const [editWpY, setEditWpY] = useState(0);

  const handleAddSlot = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const res = await fetch(`${apiBase}/api/v1/slots`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        slot_id: slotId,
        aisle,
        rack_id: rackId,
        tier: Number(tier),
        map_x: Number(mapX),
        map_y: Number(mapY),
        map_z: tier === 1 ? 0.35 : 1.05,
        waypoint_x: Number(waypointX),
        waypoint_y: Number(waypointY),
        waypoint_yaw: mapY >= waypointY ? 1.57 : -1.57,
        expected_sku: expectedSku,
        expected_qty: Number(expectedQty),
      }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'Failed to create slot' }));
      setError(err.detail || 'Failed to create slot');
      return;
    }
    onChanged();
  };

  const startEdit = (s: Slot) => {
    setEditingSlotId(s.slot_id);
    setEditSku(s.expected_sku || '');
    setEditQty(s.expected_qty);
    setEditMapX(s.map_x);
    setEditMapY(s.map_y);
    setEditWpX(s.waypoint_x);
    setEditWpY(s.waypoint_y);
  };

  const saveEdit = async (id: string) => {
    await fetch(`${apiBase}/api/v1/slots/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        expected_sku: editSku,
        expected_qty: Number(editQty),
        map_x: Number(editMapX),
        map_y: Number(editMapY),
        waypoint_x: Number(editWpX),
        waypoint_y: Number(editWpY),
      }),
    });
    setEditingSlotId(null);
    onChanged();
  };

  const handleDelete = async (id: string) => {
    await fetch(`${apiBase}/api/v1/slots/${encodeURIComponent(id)}`, { method: 'DELETE' });
    onChanged();
  };

  return (
    <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <h3 style={{ margin: 0 }}>Warehouse Layout & Slot Editor</h3>

      <form
        onSubmit={handleAddSlot}
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(120px, 1fr))',
          gap: 10,
          alignItems: 'end',
          padding: 12,
          background: '#0f172a',
          borderRadius: 8,
          border: '1px solid #1e293b',
        }}
      >
        <div>
          <label style={{ fontSize: 11, color: '#94a3b8' }}>Slot ID</label>
          <input style={inputStyle} value={slotId} onChange={(e) => setSlotId(e.target.value)} required />
        </div>
        <div>
          <label style={{ fontSize: 11, color: '#94a3b8' }}>Aisle</label>
          <input style={inputStyle} value={aisle} onChange={(e) => setAisle(e.target.value)} required />
        </div>
        <div>
          <label style={{ fontSize: 11, color: '#94a3b8' }}>Rack ID</label>
          <input style={inputStyle} value={rackId} onChange={(e) => setRackId(e.target.value)} required />
        </div>
        <div>
          <label style={{ fontSize: 11, color: '#94a3b8' }}>Tier</label>
          <input style={inputStyle} type="number" min={1} max={5} value={tier} onChange={(e) => setTier(Number(e.target.value))} />
        </div>
        <div>
          <label style={{ fontSize: 11, color: '#94a3b8' }}>Rack X / Y</label>
          <div style={{ display: 'flex', gap: 4 }}>
            <input style={inputStyle} type="number" step="0.1" value={mapX} onChange={(e) => setMapX(Number(e.target.value))} />
            <input style={inputStyle} type="number" step="0.1" value={mapY} onChange={(e) => setMapY(Number(e.target.value))} />
          </div>
        </div>
        <div>
          <label style={{ fontSize: 11, color: '#94a3b8' }}>Robot WP X / Y</label>
          <div style={{ display: 'flex', gap: 4 }}>
            <input style={inputStyle} type="number" step="0.1" value={waypointX} onChange={(e) => setWaypointX(Number(e.target.value))} />
            <input style={inputStyle} type="number" step="0.1" value={waypointY} onChange={(e) => setWaypointY(Number(e.target.value))} />
          </div>
        </div>
        <div>
          <label style={{ fontSize: 11, color: '#94a3b8' }}>Expected SKU</label>
          <input style={inputStyle} value={expectedSku} onChange={(e) => setExpectedSku(e.target.value)} />
        </div>
        <div>
          <label style={{ fontSize: 11, color: '#94a3b8' }}>Expected Qty</label>
          <input style={inputStyle} type="number" min={0} value={expectedQty} onChange={(e) => setExpectedQty(Number(e.target.value))} />
        </div>
        <button className="btn" type="submit" style={{ height: 32 }}>+ Add Aisle / Slot</button>
      </form>

      {error && <div style={{ color: '#f87171', fontSize: 12 }}>{error}</div>}

      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
          <thead>
            <tr style={{ textAlign: 'left', borderBottom: '1px solid #334155', color: '#94a3b8' }}>
              <th style={{ padding: 6 }}>Slot ID</th>
              <th style={{ padding: 6 }}>Aisle / Rack</th>
              <th style={{ padding: 6 }}>Rack (X, Y)</th>
              <th style={{ padding: 6 }}>Waypoint (X, Y)</th>
              <th style={{ padding: 6 }}>Expected SKU</th>
              <th style={{ padding: 6 }}>Qty</th>
              <th style={{ padding: 6 }}>Actions</th>
            </tr>
          </thead>
          <tbody>
            {slots.map((s) => {
              const isEdit = editingSlotId === s.slot_id;
              return (
                <tr key={s.slot_id} style={{ borderBottom: '1px solid #1e293b' }}>
                  <td style={{ padding: 6, fontWeight: 600 }}>{s.slot_id}</td>
                  <td style={{ padding: 6 }}>{s.aisle} / {s.rack_id} (T{s.tier})</td>
                  <td style={{ padding: 6 }}>
                    {isEdit ? (
                      <div style={{ display: 'flex', gap: 4, width: 110 }}>
                        <input style={inputStyle} type="number" step="0.1" value={editMapX} onChange={(e) => setEditMapX(Number(e.target.value))} />
                        <input style={inputStyle} type="number" step="0.1" value={editMapY} onChange={(e) => setEditMapY(Number(e.target.value))} />
                      </div>
                    ) : (
                      `(${s.map_x}, ${s.map_y})`
                    )}
                  </td>
                  <td style={{ padding: 6 }}>
                    {isEdit ? (
                      <div style={{ display: 'flex', gap: 4, width: 110 }}>
                        <input style={inputStyle} type="number" step="0.1" value={editWpX} onChange={(e) => setEditWpX(Number(e.target.value))} />
                        <input style={inputStyle} type="number" step="0.1" value={editWpY} onChange={(e) => setEditWpY(Number(e.target.value))} />
                      </div>
                    ) : (
                      `(${s.waypoint_x}, ${s.waypoint_y})`
                    )}
                  </td>
                  <td style={{ padding: 6 }}>
                    {isEdit ? (
                      <input style={{ ...inputStyle, width: 110 }} value={editSku} onChange={(e) => setEditSku(e.target.value)} />
                    ) : (
                      s.expected_sku || '—'
                    )}
                  </td>
                  <td style={{ padding: 6 }}>
                    {isEdit ? (
                      <input style={{ ...inputStyle, width: 60 }} type="number" min={0} value={editQty} onChange={(e) => setEditQty(Number(e.target.value))} />
                    ) : (
                      s.expected_qty
                    )}
                  </td>
                  <td style={{ padding: 6, display: 'flex', gap: 6 }}>
                    {isEdit ? (
                      <>
                        <button className="btn" style={{ padding: '4px 8px', fontSize: 11 }} onClick={() => saveEdit(s.slot_id)}>Save</button>
                        <button className="btn" style={{ padding: '4px 8px', fontSize: 11, background: '#334155' }} onClick={() => setEditingSlotId(null)}>Cancel</button>
                      </>
                    ) : (
                      <>
                        <button className="btn" style={{ padding: '4px 8px', fontSize: 11, background: '#334155' }} onClick={() => startEdit(s)}>Edit</button>
                        <button className="btn" style={{ padding: '4px 8px', fontSize: 11, background: '#991b1b' }} onClick={() => handleDelete(s.slot_id)}>Delete</button>
                      </>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};


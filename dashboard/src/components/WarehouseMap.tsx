import React from 'react';
import { Discrepancy, Slot } from '../types';

interface Props {
  slots: Slot[];
  discrepancies: Discrepancy[];
  robotPose: { x: number; y: number; yaw: number };
}

export const WarehouseMap: React.FC<Props> = ({ slots, discrepancies, robotPose }) => {
  // Map warehouse [-12..12] x [-8..8] into SVG [0..600] x [0..400]
  const toSvgX = (x: number) => ((x + 12) / 24) * 600;
  const toSvgY = (y: number) => ((8 - y) / 16) * 400;

  const flaggedSlots = new Set(discrepancies.filter((d) => !d.resolved).map((d) => d.slot_id));

  const rx = toSvgX(robotPose.x);
  const ry = toSvgY(robotPose.y);
  const deg = (-robotPose.yaw * 180) / Math.PI;

  return (
    <div className="card">
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 10 }}>
        <h3 style={{ margin: 0 }}>Warehouse Map & Robot Pose</h3>
        <span style={{ fontSize: 12, color: '#94a3b8' }}>
          AMR: ({robotPose.x.toFixed(2)}, {robotPose.y.toFixed(2)})
        </span>
      </div>
      <svg viewBox="0 0 600 400" style={{ width: '100%', background: '#0f172a', borderRadius: 8 }}>
        {/* Grid lines */}
        {[...Array(11)].map((_, i) => (
          <line key={`gx-${i}`} x1={i * 60} y1={0} x2={i * 60} y2={400} stroke="#1e293b" strokeWidth={1} />
        ))}
        {[...Array(7)].map((_, i) => (
          <line key={`gy-${i}`} x1={0} y1={i * 60} x2={600} y2={i * 60} stroke="#1e293b" strokeWidth={1} />
        ))}

        {/* Shelf Slots */}
        {slots.map((s) => {
          const sx = toSvgX(s.map_x);
          const sy = toSvgY(s.map_y);
          const isFlagged = flaggedSlots.has(s.slot_id);
          return (
            <g key={s.slot_id} transform={`translate(${sx}, ${sy})`}>
              <rect
                x={-22}
                y={-12}
                width={44}
                height={24}
                rx={4}
                fill={isFlagged ? '#7f1d1d' : '#14532d'}
                stroke={isFlagged ? '#ef4444' : '#22c55e'}
                strokeWidth={2}
              />
              <text x={0} y={4} textAnchor="middle" fontSize={8} fill="#f8fafc">
                {s.rack_id}-T{s.tier}
              </text>
            </g>
          );
        })}

        {/* Robot Footprint & Heading */}
        <g transform={`translate(${rx}, ${ry}) rotate(${deg})`}>
          <circle r={10} fill="#3b82f6" stroke="#93c5fd" strokeWidth={2} />
          <polygon points="14,0 2,-6 2,6" fill="#facc15" />
        </g>
      </svg>
    </div>
  );
};


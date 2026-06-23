import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';

export default function AccuracyDashboard() {
  const [stats, setStats] = useState(null);

  useEffect(() => {
    fetch('/accuracy/stats?days=14')
      .then(r => r.json())
      .then(data => setStats(data));
  }, []);

  if (!stats) return <div className="p-4">Loading accuracy stats...</div>;

  return (
    <div className="p-6 bg-white rounded-2xl shadow-sm border border-gray-100">
      <h2 className="text-xl font-bold mb-6">Model Accuracy Tracker</h2>
      
      <div className="grid grid-cols-3 gap-4 mb-8">
        <div className="p-4 bg-gray-50 rounded-xl border border-gray-100">
          <p className="text-sm text-gray-500 font-medium">Win Rate (Last 14d)</p>
          <p className="text-3xl font-bold text-gray-900 mt-1">{stats.win_rate.toFixed(1)}%</p>
          <p className="text-xs text-gray-400 mt-1">Across {stats.total_predictions} predictions</p>
        </div>
        <div className="p-4 bg-green-50 rounded-xl border border-green-100">
          <p className="text-sm text-green-600 font-medium">Avg Return (Correct)</p>
          <p className="text-3xl font-bold text-green-700 mt-1">+{stats.avg_return_on_correct.toFixed(2)}%</p>
        </div>
        <div className="p-4 bg-red-50 rounded-xl border border-red-100">
          <p className="text-sm text-red-600 font-medium">Avg Loss (Incorrect)</p>
          <p className="text-3xl font-bold text-red-700 mt-1">{stats.avg_loss_on_incorrect.toFixed(2)}%</p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4">
        {stats.best_call && (
          <div className="p-4 bg-gradient-to-r from-green-50 to-emerald-50 rounded-xl border border-green-100">
            <p className="text-xs font-bold text-green-800 uppercase tracking-wider mb-1">🔥 Best Call</p>
            <p className="text-lg font-bold text-gray-900">{stats.best_call.ticker}</p>
            <p className="text-sm text-green-600 font-medium">+{stats.best_call.return_pct.toFixed(2)}% on {stats.best_call.date}</p>
          </div>
        )}
        {stats.worst_call && (
          <div className="p-4 bg-gradient-to-r from-red-50 to-orange-50 rounded-xl border border-red-100">
            <p className="text-xs font-bold text-red-800 uppercase tracking-wider mb-1">📉 Worst Call</p>
            <p className="text-lg font-bold text-gray-900">{stats.worst_call.ticker}</p>
            <p className="text-sm text-red-600 font-medium">{stats.worst_call.return_pct.toFixed(2)}% on {stats.worst_call.date}</p>
          </div>
        )}
      </div>
    </div>
  );
}

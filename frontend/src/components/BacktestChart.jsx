import React from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function BacktestChart({ equity_curve, metrics }) {
  if (!equity_curve || !metrics) return <div className="p-4">No backtest data available</div>;

  return (
    <div className="p-4 bg-white rounded-xl shadow-sm border border-gray-100">
      <h3 className="text-lg font-semibold mb-4">Backtest Performance</h3>
      <div className="grid grid-cols-4 gap-4 mb-6">
        <div className="p-3 bg-blue-50 rounded-lg">
          <p className="text-sm text-gray-500">Total Return</p>
          <p className="text-xl font-bold text-blue-600">{metrics.total_return_pct.toFixed(2)}%</p>
        </div>
        <div className="p-3 bg-green-50 rounded-lg">
          <p className="text-sm text-gray-500">Win Rate</p>
          <p className="text-xl font-bold text-green-600">{metrics.win_rate.toFixed(1)}%</p>
        </div>
        <div className="p-3 bg-purple-50 rounded-lg">
          <p className="text-sm text-gray-500">Sharpe Ratio</p>
          <p className="text-xl font-bold text-purple-600">{metrics.sharpe_ratio.toFixed(2)}</p>
        </div>
        <div className="p-3 bg-red-50 rounded-lg">
          <p className="text-sm text-gray-500">Max Drawdown</p>
          <p className="text-xl font-bold text-red-600">{metrics.max_drawdown.toFixed(2)}%</p>
        </div>
      </div>
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={equity_curve}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="date" tick={{fontSize: 12}} tickFormatter={(val) => val.split('-').slice(1).join('/')} />
            <YAxis tick={{fontSize: 12}} domain={['auto', 'auto']} />
            <Tooltip />
            <Line type="monotone" dataKey="value" stroke="#3b82f6" strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

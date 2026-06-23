import React from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell } from 'recharts';

export default function ShapChart({ shap_data }) {
  if (!shap_data || shap_data.error) return null;

  const data = shap_data.shap_values.map(d => ({
    name: d.feature,
    value: d.contribution,
    actualValue: d.value
  }));

  const verdictColor = shap_data.verdict === 'BUY' ? 'bg-green-100 text-green-800' : 
                       shap_data.verdict === 'SELL' ? 'bg-red-100 text-red-800' : 'bg-gray-100 text-gray-800';

  return (
    <div className="p-4 bg-white rounded-xl shadow-sm border border-gray-100 mt-4">
      <div className="flex justify-between items-center mb-4">
        <h3 className="text-lg font-semibold">AI Decision Explorer: {shap_data.ticker}</h3>
        <span className={`px-3 py-1 rounded-full text-sm font-bold ${verdictColor}`}>
          {shap_data.verdict} ({(shap_data.prediction_proba * 100).toFixed(1)}%)
        </span>
      </div>
      <p className="text-sm text-gray-500 mb-4">Features pushing the model towards Buy (Right) vs Sell (Left)</p>
      
      <div className="h-64">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 5, right: 30, left: 40, bottom: 5 }}>
            <CartesianGrid strokeDasharray="3 3" horizontal={false} />
            <XAxis type="number" />
            <YAxis dataKey="name" type="category" tick={{fontSize: 11}} width={80} />
            <Tooltip formatter={(val, name, props) => [`Impact: ${val.toFixed(3)}`, `Actual Value: ${props.payload.actualValue.toFixed(2)}`]} />
            <Bar dataKey="value" radius={[0, 4, 4, 0]}>
              {data.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.value > 0 ? '#10b981' : '#ef4444'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

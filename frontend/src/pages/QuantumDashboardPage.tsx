import React, { useEffect, useState } from 'react';
import {
  Activity, AlertTriangle, FileCheck, ShieldAlert, Sparkles, UploadCloud, CheckCircle2, FileText
} from 'lucide-react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, LineChart, Line, CartesianGrid, Legend
} from 'recharts';
import { qsApi } from '../services/quantumshieldApi';

interface Props {
  onNavigate: (tab: string) => void;
}

const COLORS = ['#06B6D4', '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6'];

export const QuantumDashboardPage: React.FC<Props> = ({ onNavigate }) => {
  const [summary, setSummary] = useState<any>(null);
  const [charts, setCharts] = useState<any>(null);
  const [activity, setActivity] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      qsApi.getDashboardSummary(),
      qsApi.getDashboardCharts(),
      qsApi.getDashboardActivity(),
    ])
      .then(([s, c, a]) => {
        setSummary(s);
        setCharts(c);
        setActivity(a);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="p-8 text-sm text-slate-400">Loading QuantumShield security telemetry...</div>;
  }

  const cards = [
    { label: 'Total PKI Assessments', value: summary?.total_assessments ?? 0, icon: Activity, color: 'text-cyan-400' },
    { label: 'Certificates Analyzed', value: summary?.total_certificates_analyzed ?? 0, icon: FileCheck, color: 'text-blue-400' },
    { label: 'Quantum-Vulnerable Configs', value: summary?.quantum_vulnerable_configurations ?? 0, icon: ShieldAlert, color: 'text-amber-400' },
    { label: 'High-Risk Findings', value: summary?.high_risk_findings ?? 0, icon: AlertTriangle, color: 'text-rose-400' },
    { label: 'Migration Recommendations', value: summary?.pqc_migration_recommendations ?? 0, icon: Sparkles, color: 'text-emerald-400' },
    {
      label: 'Readiness Score (App-Defined)',
      value: summary?.migration_readiness_score !== null && summary?.migration_readiness_score !== undefined
        ? `${summary.migration_readiness_score}/100`
        : 'Not available',
      icon: CheckCircle2,
      color: 'text-teal-400',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Banner */}
      <div className="rounded-2xl border border-cyan-500/30 bg-gradient-to-r from-cyan-950/40 via-[#0B1120] to-[#0B1120] p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="text-[11px] font-mono uppercase tracking-wider text-cyan-400">
            QuantumShield Intelligence Workbench
          </span>
          <h2 className="text-xl font-bold text-white mt-1">
            PKI Security Assessment & Post-Quantum Migration Overview
          </h2>
          <p className="text-xs text-slate-300 mt-1 max-w-2xl">
            Evidence-based X.509 artifact analysis, NIST FIPS 203/204/205 suitability comparison, and prioritized migration roadmaps.
          </p>
        </div>
        <button
          onClick={() => onNavigate('upload')}
          className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-4 py-2.5 text-xs font-semibold text-white shadow-lg shadow-cyan-500/20 hover:from-cyan-400 hover:to-blue-500 shrink-0"
        >
          <UploadCloud className="h-4 w-4" />
          Upload PKI Artifact
        </button>
      </div>

      {/* Simple 3-Step Guide for All Users */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <div className="text-xs font-bold text-cyan-400 mb-1">Step 1: Scan or Upload</div>
          <p className="text-xs text-slate-300">Scan any live website (like <code className="text-cyan-300">github.com</code>), upload a certificate file, or pick a sample certificate.</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <div className="text-xs font-bold text-cyan-400 mb-1">Step 2: Plain-English Risk Check</div>
          <p className="text-xs text-slate-300">QuantumShield detects weak or quantum-vulnerable algorithms and explains the risk in simple terms.</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
          <div className="text-xs font-bold text-cyan-400 mb-1">Step 3: Roadmap & PDF Report</div>
          <p className="text-xs text-slate-300">Get a step-by-step post-quantum migration plan and download a formal PDF report.</p>
        </div>
      </div>

      {/* Empty State if no assessments */}
      {!summary?.has_data && (
        <div className="rounded-xl border border-dashed border-slate-700 bg-[#0B1120]/70 p-8 text-center">
          <UploadCloud className="h-10 w-10 text-cyan-400 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-white">No PKI Assessments Recorded Yet</h3>
          <p className="text-xs text-slate-400 max-w-md mx-auto mt-1 mb-4">
            Upload an X.509 certificate (.pem, .crt, .der), certificate chain, public key, or CSR to populate live risk findings, charts, and migration recommendations.
          </p>
          <button
            onClick={() => onNavigate('upload')}
            className="rounded-lg bg-cyan-600 hover:bg-cyan-500 px-4 py-2 text-xs font-semibold text-white"
          >
            Start First PKI Assessment
          </button>
        </div>
      )}

      {/* 6 Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="rounded-xl border border-slate-800 bg-[#0B1120] p-4">
              <div className="flex items-center justify-between mb-2">
                <span className="text-[11px] text-slate-400 font-medium">{c.label}</span>
                <Icon className={`h-4 w-4 ${c.color}`} />
              </div>
              <div className="text-xl font-bold text-white">{c.value}</div>
            </div>
          );
        })}
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* 1. Classical vs PQC Signature Size Comparison */}
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-1">Classical vs PQC Public Key & Signature Size (Bytes)</h3>
          <p className="text-[11px] text-slate-400 mb-4">Authoritative NIST FIPS 186-5 / 204 / 205 parameter sizes</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts?.signature_size_comparison || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="algorithm" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="public_key_bytes" name="Public Key (B)" fill="#06B6D4" radius={[4, 4, 0, 0]} />
                <Bar dataKey="signature_bytes" name="Signature (B)" fill="#3B82F6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 2. Verified Performance Comparison */}
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-1">Verified Signature Performance (ms)</h3>
          <p className="text-[11px] text-slate-400 mb-4">From verified benchmark evidence database (signing vs verification)</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={charts?.performance_comparison || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="algorithm" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <YAxis tick={{ fill: '#94A3B8', fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="sign_ms" name="Sign (ms)" fill="#10B981" radius={[4, 4, 0, 0]} />
                <Bar dataKey="verify_ms" name="Verify (ms)" fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* 3. Classical vs Post-Quantum Algorithm Distribution */}
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-4">Detected Algorithm Classification</h3>
          {charts?.classical_vs_pqc?.length ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={charts.classical_vs_pqc} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={75} label>
                    {charts.classical_vs_pqc.map((_: any, i: number) => (
                      <Cell key={i} fill={COLORS[i % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-xs text-slate-500">Upload artifacts to view detected distribution.</div>
          )}
        </div>

        {/* 4. Risk Level & Priority Distribution */}
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-4">Risk Level & Migration Priority</h3>
          {charts?.risk_distribution?.length ? (
            <div className="h-56 grid grid-cols-2 gap-2">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.risk_distribution}>
                  <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 10 }} allowDecimals={false} />
                  <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                  <Bar dataKey="value" name="Risk Count" fill="#EF4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.priority_distribution || []}>
                  <XAxis dataKey="name" tick={{ fill: '#94A3B8', fontSize: 9 }} />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 10 }} allowDecimals={false} />
                  <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                  <Bar dataKey="value" name="Priority" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-xs text-slate-500">Complete an assessment to view risk breakdown.</div>
          )}
        </div>

        {/* 5. Algorithm Usage Breakdown */}
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-4">Detected Algorithm Usage Breakdown</h3>
          {charts?.algorithm_usage?.length ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.algorithm_usage} layout="vertical">
                  <XAxis type="number" tick={{ fill: '#94A3B8', fontSize: 10 }} allowDecimals={false} />
                  <YAxis type="category" dataKey="name" tick={{ fill: '#94A3B8', fontSize: 10 }} width={95} />
                  <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                  <Bar dataKey="count" fill="#06B6D4" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-xs text-slate-500">No detected algorithms yet.</div>
          )}
        </div>

        {/* 6. Assessment History Over Time */}
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-4">Assessment History Over Time</h3>
          {charts?.assessment_history?.length ? (
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={charts.assessment_history}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                  <XAxis dataKey="date" tick={{ fill: '#94A3B8', fontSize: 10 }} />
                  <YAxis tick={{ fill: '#94A3B8', fontSize: 10 }} allowDecimals={false} />
                  <Tooltip contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', fontSize: 12 }} />
                  <Line type="monotone" dataKey="assessments" stroke="#06B6D4" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="h-56 flex items-center justify-center text-xs text-slate-500">No assessment timeline data yet.</div>
          )}
        </div>
      </div>

      {/* Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
            <UploadCloud className="h-4 w-4 text-cyan-400" /> Recent Uploads
          </h3>
          {activity?.recent_uploads?.length ? (
            <ul className="space-y-2 text-xs">
              {activity.recent_uploads.map((u: any) => (
                <li key={u.id} className="flex justify-between border-b border-slate-800/70 pb-1.5">
                  <span className="text-slate-200 truncate max-w-[180px]">{u.filename}</span>
                  <span className="text-cyan-400 font-mono">{u.type}</span>
                </li>
              ))}
            </ul>
          ) : <p className="text-xs text-slate-500">No uploads yet.</p>}
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-400" /> Recent High-Risk Findings
          </h3>
          {activity?.high_risk_findings?.length ? (
            <ul className="space-y-2 text-xs">
              {activity.high_risk_findings.map((f: any) => (
                <li key={f.id} className="border-b border-slate-800/70 pb-1.5">
                  <span className="text-rose-400 font-mono mr-2">[{f.risk_level}]</span>
                  <span className="text-slate-200">{f.title}</span>
                </li>
              ))}
            </ul>
          ) : <p className="text-xs text-slate-500">No high-risk findings recorded.</p>}
        </div>

        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
            <FileText className="h-4 w-4 text-emerald-400" /> Recent Reports & Recommendations
          </h3>
          {activity?.recent_reports?.length ? (
            <ul className="space-y-2 text-xs">
              {activity.recent_reports.map((r: any) => (
                <li key={r.id} className="flex justify-between border-b border-slate-800/70 pb-1.5">
                  <span className="text-slate-200">{r.report_code}</span>
                  <span className="text-emerald-400">PDF Ready</span>
                </li>
              ))}
            </ul>
          ) : <p className="text-xs text-slate-500">No reports generated yet.</p>}
        </div>
      </div>
    </div>
  );
};

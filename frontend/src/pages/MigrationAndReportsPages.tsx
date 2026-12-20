import React, { useEffect, useState } from 'react';
import { Brain, CheckCircle2, FileDown, Map, Sparkles, AlertCircle } from 'lucide-react';
import { extractErrorMessage, qsApi } from '../services/quantumshieldApi';

interface Props {
  view: 'recommendations' | 'roadmap' | 'report-center';
  selectedAssessmentId: number | null;
}

const PRIO_BADGE: Record<string, string> = {
  Immediate: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  'High Priority': 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  Planned: 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40',
  Monitor: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
};

export const MigrationAndReportsPages: React.FC<Props> = ({ view, selectedAssessmentId }) => {
  const [recs, setRecs] = useState<any[]>([]);
  const [assessments, setAssessments] = useState<any[]>([]);
  const [roadmap, setRoadmap] = useState<any>(null);
  const [reports, setReports] = useState<any[]>([]);
  const [mlPred, setMlPred] = useState<any>(null);
  const [mlForm, setMlForm] = useState({
    algorithm: 'RSA-2048',
    key_size: 2048,
    cryptographic_function: 'digital_signature',
    use_case: 'TLS/HTTPS Server Authentication',
    data_sensitivity: 'High',
    confidentiality_lifetime_years: 5,
    system_criticality: 'High',
    pqc_compatibility: 'Medium',
    migration_complexity: 'Medium',
    days_until_expiry: 180,
    rule_based_priority: 'High Priority',
  });
  const [error, setError] = useState<string | null>(null);

  const refresh = async () => {
    try {
      if (view === 'recommendations') {
        setRecs(await qsApi.listRecommendations());
      } else if (view === 'roadmap') {
        const list = await qsApi.listAssessments();
        setAssessments(list);
        const tid = selectedAssessmentId || list[0]?.id;
        if (tid) setRoadmap(await qsApi.getRoadmap(tid));
      } else if (view === 'report-center') {
        const [rpts, list] = await Promise.all([qsApi.listReports(), qsApi.listAssessments()]);
        setReports(rpts);
        setAssessments(list);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  useEffect(() => {
    refresh();
  }, [view, selectedAssessmentId]);

  const runMlPredict = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await qsApi.predictMlPriority(mlForm);
      setMlPred(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const downloadPdf = async (report: any) => {
    const blob = await qsApi.downloadReportBlob(report.id);
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = report.filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const generateNewReport = async (assessmentId: number) => {
    await qsApi.generateReport(assessmentId);
    await refresh();
  };

  if (view === 'roadmap') {
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <Map className="h-5 w-5 text-cyan-400" />
                {roadmap?.roadmap_title || '6-Phase Post-Quantum Migration Roadmap'}
              </h2>
              <p className="text-xs text-slate-400">Phased transition plan aligned with NIST IR 8547.</p>
            </div>
            {assessments.length > 0 && (
              <select
                onChange={async (e) => setRoadmap(await qsApi.getRoadmap(Number(e.target.value)))}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
              >
                {assessments.map((a) => (
                  <option key={a.id} value={a.id}>{a.assessment_code} — {a.artifact_filename}</option>
                ))}
              </select>
            )}
          </div>

          {roadmap?.phases ? (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {roadmap.phases.map((p: any) => (
                <div key={p.phase_number} className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-cyan-400">Phase {p.phase_number}</span>
                    <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">{p.status}</span>
                  </div>
                  <h3 className="text-sm font-semibold text-white">{p.phase_name.replace(/^Phase \d+:\s*/, '')}</h3>
                  <ul className="space-y-1 text-xs text-slate-300 pt-1">
                    {p.objectives.map((obj: string, i: number) => (
                      <li key={i} className="flex items-start gap-1.5">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                        <span>{obj}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-400">Complete an assessment to view its tailored 6-phase migration roadmap.</p>
          )}
        </div>
      </div>
    );
  }

  if (view === 'report-center') {
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <FileDown className="h-5 w-5 text-cyan-400" />
                Assessment PDF Report Center
              </h2>
              <p className="text-xs text-slate-400">Generate and download formal QuantumShield PDF assessment reports.</p>
            </div>
            {assessments.length > 0 && (
              <div className="flex items-center gap-2">
                <select id="rpt-asm-select" className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white">
                  {assessments.map((a) => (
                    <option key={a.id} value={a.id}>{a.assessment_code} ({a.artifact_filename})</option>
                  ))}
                </select>
                <button
                  onClick={() => {
                    const sel = document.getElementById('rpt-asm-select') as HTMLSelectElement;
                    if (sel?.value) generateNewReport(Number(sel.value));
                  }}
                  className="rounded-lg bg-cyan-600 hover:bg-cyan-500 px-3 py-2 text-xs font-semibold text-white"
                >
                  Generate PDF
                </button>
              </div>
            )}
          </div>

          {reports.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2 pr-4">Report Code</th>
                    <th className="py-2 pr-4">Assessment</th>
                    <th className="py-2 pr-4">Filename</th>
                    <th className="py-2 pr-4">Size</th>
                    <th className="py-2">Download</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60 text-slate-200">
                  {reports.map((r) => (
                    <tr key={r.id}>
                      <td className="py-2.5 pr-4 font-mono text-cyan-400">{r.report_code}</td>
                      <td className="py-2.5 pr-4 font-mono">{r.assessment_code}</td>
                      <td className="py-2.5 pr-4">{r.filename}</td>
                      <td className="py-2.5 pr-4">{(r.file_size_bytes / 1024).toFixed(1)} KB</td>
                      <td className="py-2.5">
                        <button onClick={() => downloadPdf(r)} className="text-emerald-400 hover:underline font-medium">
                          Download PDF
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-xs text-slate-400">No PDF reports generated yet.</p>
          )}
        </div>
      </div>
    );
  }

  // Migration Recommendations + ML Priority Predictor
  return (
    <div className="space-y-6">
      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200 flex items-center gap-2">
          <AlertCircle className="h-4 w-4" /> {error}
        </div>
      )}

      {/* ML Predictor Card */}
      <div className="rounded-2xl border border-cyan-500/30 bg-[#0B1120] p-6 space-y-4">
        <div className="flex items-center gap-2">
          <Brain className="h-5 w-5 text-cyan-400" />
          <h2 className="text-base font-bold text-white">Intelligent PQC Migration Priority Predictor (Optional ML Decision Support)</h2>
        </div>
        <p className="text-xs text-slate-400">
          Random Forest Classifier trained on validated PKI migration scenarios. Predictions are decision support only and never replace cryptographic standards.
        </p>

        <form onSubmit={runMlPredict} className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          <div>
            <label className="text-slate-400 block mb-1">Algorithm</label>
            <select value={mlForm.algorithm} onChange={(e) => setMlForm({ ...mlForm, algorithm: e.target.value })} className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-white">
              {['RSA-1024', 'RSA-2048', 'RSA-3072', 'ECDSA P-256', 'ECDSA P-384', 'Ed25519', 'X25519', 'ML-DSA-44', 'ML-DSA-65', 'ML-KEM-768'].map((a) => <option key={a}>{a}</option>)}
            </select>
          </div>
          <div>
            <label className="text-slate-400 block mb-1">Lifetime (Years)</label>
            <input type="number" value={mlForm.confidentiality_lifetime_years} onChange={(e) => setMlForm({ ...mlForm, confidentiality_lifetime_years: Number(e.target.value) })} className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-white" />
          </div>
          <div>
            <label className="text-slate-400 block mb-1">System Criticality</label>
            <select value={mlForm.system_criticality} onChange={(e) => setMlForm({ ...mlForm, system_criticality: e.target.value })} className="w-full rounded border border-slate-700 bg-slate-900 px-2 py-1.5 text-white">
              {['Critical', 'High', 'Medium', 'Low'].map((v) => <option key={v}>{v}</option>)}
            </select>
          </div>
          <div className="flex items-end">
            <button type="submit" className="w-full rounded-lg bg-cyan-600 hover:bg-cyan-500 py-1.5 font-semibold text-white">
              Predict Priority
            </button>
          </div>
        </form>

        {mlPred && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-xs space-y-2">
            {mlPred.available ? (
              <>
                <div className="flex flex-wrap items-center gap-4">
                  <div><span className="text-slate-400">ML Predicted Priority:</span> <span className="font-bold text-cyan-300 text-sm">{mlPred.predicted_priority}</span></div>
                  <div><span className="text-slate-400">Rule-Based Baseline:</span> <span className="font-semibold text-white">{mlPred.rule_based_priority}</span></div>
                  <div><span className="text-slate-400">Agreement:</span> <span className={mlPred.agrees_with_rule_based ? 'text-emerald-400' : 'text-amber-400'}>{mlPred.agrees_with_rule_based ? 'Matches Rule Engine' : 'Differs from Rule Engine'}</span></div>
                </div>
                <div className="flex flex-wrap gap-3 pt-1">
                  {Object.entries(mlPred.class_probabilities || {}).map(([cls, prob]: [string, any]) => (
                    <span key={cls} className="px-2 py-1 rounded bg-slate-800 text-slate-200 font-mono">
                      {cls}: {(prob * 100).toFixed(1)}%
                    </span>
                  ))}
                </div>
                <div className="text-[11px] text-slate-400">
                  Top Features: {mlPred.top_contributing_features?.map((f: any) => `${f.feature} (${(f.importance * 100).toFixed(1)}%)`).join(', ')}
                </div>
              </>
            ) : (
              <div className="text-amber-300">{mlPred.message}</div>
            )}
            <p className="text-[11px] text-slate-500">{mlPred.disclaimer}</p>
          </div>
        )}
      </div>

      {/* Recommendations Table */}
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-4">
        <h2 className="text-base font-bold text-white flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-cyan-400" />
          Traceable Migration Recommendations ({recs.length})
        </h2>
        {recs.length ? (
          <div className="space-y-3">
            {recs.map((r) => (
              <div key={r.id} className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-white">{r.recommended_action}</span>
                  <span className={`px-2 py-0.5 rounded border text-[11px] ${PRIO_BADGE[r.priority] || ''}`}>{r.priority}</span>
                </div>
                <p className="text-slate-300">{r.reason}</p>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-slate-400 pt-1">
                  <div><span className="text-slate-300 font-medium">Proposed Alternative:</span> {r.proposed_alternative}</div>
                  <div><span className="text-slate-300 font-medium">Supporting Rule/Source:</span> {r.supporting_source_or_rule}</div>
                  <div><span className="text-slate-300 font-medium">Expected Challenges:</span> {r.expected_challenges}</div>
                  <div><span className="text-slate-300 font-medium">Implementation Notes:</span> {r.implementation_considerations}</div>
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-xs text-slate-400">No migration recommendations generated yet. Run an assessment on an uploaded artifact.</p>
        )}
      </div>
    </div>
  );
};

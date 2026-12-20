import React, { useEffect, useState } from 'react';
import {
  AlertTriangle, CheckCircle2, FileCheck, FileDown, GitBranch, Info, ShieldAlert, History
} from 'lucide-react';
import { extractErrorMessage, qsApi } from '../services/quantumshieldApi';

interface Props {
  view: 'results' | 'history' | 'cert-details' | 'chain-explorer';
  selectedAssessmentId: number | null;
  onSelectAssessment: (id: number) => void;
  onNavigate: (tab: string) => void;
}

const RISK_BADGE: Record<string, string> = {
  Critical: 'bg-rose-500/20 text-rose-300 border-rose-500/40',
  High: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
  Medium: 'bg-yellow-500/20 text-yellow-300 border-yellow-500/40',
  Low: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
};

export const AssessmentResultsPage: React.FC<Props> = ({
  view,
  selectedAssessmentId,
  onSelectAssessment,
  onNavigate,
}) => {
  const [assessments, setAssessments] = useState<any[]>([]);
  const [detail, setDetail] = useState<any>(null);
  const [certDetail, setCertDetail] = useState<any>(null);
  const [chainData, setChainData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [generatingPdf, setGeneratingPdf] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    qsApi.listAssessments()
      .then(async (list) => {
        setAssessments(list);
        const targetId = selectedAssessmentId || list[0]?.id;
        if (targetId) {
          const d = await qsApi.getAssessment(targetId);
          setDetail(d);
          if (d.certificates?.[0]?.id) {
            const [c, ch] = await Promise.all([
              qsApi.getCertificate(d.certificates[0].id),
              qsApi.getCertificateChain(d.certificates[0].id),
            ]);
            setCertDetail(c);
            setChainData(ch);
          } else {
            setCertDetail(null);
            setChainData(null);
          }
        }
      })
      .catch((err) => setStatusMsg(extractErrorMessage(err)))
      .finally(() => setLoading(false));
  }, [selectedAssessmentId, view]);

  const handleGeneratePdf = async () => {
    if (!detail) return;
    setGeneratingPdf(true);
    setStatusMsg(null);
    try {
      const rpt = await qsApi.generateReport(detail.id);
      const blob = await qsApi.downloadReportBlob(rpt.id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = rpt.filename;
      a.click();
      URL.revokeObjectURL(url);
      setStatusMsg(`Generated and downloaded ${rpt.filename}`);
    } catch (err) {
      setStatusMsg(extractErrorMessage(err));
    } finally {
      setGeneratingPdf(false);
    }
  };

  if (loading) return <div className="p-6 text-sm text-slate-400">Loading assessment data...</div>;

  if (!assessments.length) {
    return (
      <div className="rounded-xl border border-dashed border-slate-700 bg-[#0B1120] p-10 text-center">
        <ShieldAlert className="h-10 w-10 text-cyan-400 mx-auto mb-3" />
        <h3 className="text-sm font-semibold text-white">No Assessments Found</h3>
        <p className="text-xs text-slate-400 mt-1 mb-4">Upload a PKI artifact and run an assessment first.</p>
        <button onClick={() => onNavigate('upload')} className="rounded-lg bg-cyan-600 px-4 py-2 text-xs font-semibold text-white">
          Go to PKI Artifact Upload
        </button>
      </div>
    );
  }

  if (view === 'history') {
    return (
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-4">
        <div className="flex items-center gap-2">
          <History className="h-5 w-5 text-cyan-400" />
          <h2 className="text-base font-bold text-white">Assessment History</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2.5 pr-4">Code</th>
                <th className="py-2.5 pr-4">Artifact</th>
                <th className="py-2.5 pr-4">Use Case</th>
                <th className="py-2.5 pr-4">Risk Level</th>
                <th className="py-2.5 pr-4">App Score</th>
                <th className="py-2.5 pr-4">Rule Priority</th>
                <th className="py-2.5 pr-4">ML Priority</th>
                <th className="py-2.5">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 text-slate-200">
              {assessments.map((a) => (
                <tr key={a.id} className="hover:bg-slate-900/40">
                  <td className="py-3 pr-4 font-mono text-cyan-400">{a.assessment_code}</td>
                  <td className="py-3 pr-4">{a.artifact_filename}</td>
                  <td className="py-3 pr-4">{a.use_case}</td>
                  <td className="py-3 pr-4">
                    <span className={`px-2 py-0.5 rounded border text-[11px] ${RISK_BADGE[a.overall_risk_level] || ''}`}>
                      {a.overall_risk_level}
                    </span>
                  </td>
                  <td className="py-3 pr-4 font-mono">{a.app_assessment_score}/100</td>
                  <td className="py-3 pr-4">{a.migration_priority}</td>
                  <td className="py-3 pr-4 text-slate-400">{a.ml_predicted_priority || 'N/A'}</td>
                  <td className="py-3">
                    <button
                      onClick={() => { onSelectAssessment(a.id); onNavigate('results'); }}
                      className="text-cyan-400 hover:underline font-medium"
                    >
                      Inspect
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (view === 'cert-details') {
    if (!certDetail) {
      return <div className="p-6 text-xs text-slate-400">The selected artifact does not contain an X.509 certificate (e.g. it is a standalone public key or CSR).</div>;
    }
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6">
          <h2 className="text-base font-bold text-white mb-4 flex items-center gap-2">
            <FileCheck className="h-5 w-5 text-cyan-400" />
            X.509 Certificate Metadata: {certDetail.common_name}
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div className="space-y-2 bg-slate-900/50 p-4 rounded-xl border border-slate-800">
              <div><span className="text-slate-400">Subject DN:</span> <span className="text-white font-mono">{certDetail.subject_dn}</span></div>
              <div><span className="text-slate-400">Issuer DN:</span> <span className="text-white font-mono">{certDetail.issuer_dn}</span></div>
              <div><span className="text-slate-400">Serial Number:</span> <span className="text-cyan-300 font-mono">{certDetail.serial_number}</span></div>
              <div><span className="text-slate-400">Version:</span> <span className="text-white">{certDetail.version}</span></div>
              <div><span className="text-slate-400">SHA-256 Fingerprint:</span> <span className="text-slate-300 font-mono break-all">{certDetail.fingerprint_sha256}</span></div>
            </div>
            <div className="space-y-2 bg-slate-900/50 p-4 rounded-xl border border-slate-800">
              <div><span className="text-slate-400">Public-Key Algorithm:</span> <span className="text-cyan-400 font-semibold">{certDetail.public_key_algorithm}</span></div>
              <div><span className="text-slate-400">Key Size:</span> <span className="text-white">{certDetail.public_key_size || 'Not available'} bits</span></div>
              <div><span className="text-slate-400">Curve Name:</span> <span className="text-white">{certDetail.curve_name || 'Not applicable'}</span></div>
              <div><span className="text-slate-400">Signature Algorithm:</span> <span className="text-white">{certDetail.signature_algorithm}</span></div>
              <div><span className="text-slate-400">Validity:</span> <span className="text-white">{certDetail.valid_from?.slice(0, 10)} → {certDetail.valid_to?.slice(0, 10)}</span></div>
              <div><span className="text-slate-400">Encoded Size:</span> <span className="text-white">{certDetail.cert_size_bytes} bytes</span></div>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            <div className="bg-slate-900/50 p-4 rounded-xl border border-slate-800">
              <h4 className="font-semibold text-white mb-2">Subject Alternative Names</h4>
              {certDetail.san_list?.length ? certDetail.san_list.map((s: string) => <div key={s} className="font-mono text-cyan-300">{s}</div>) : <span className="text-slate-500">None</span>}
            </div>
            <div className="bg-slate-900/50 p-4 rounded-xl border border-slate-800">
              <h4 className="font-semibold text-white mb-2">Basic Constraints & EKU</h4>
              <div className="text-slate-300">CA: {String(certDetail.is_ca)}</div>
              <div className="text-slate-400 mt-1">{certDetail.ext_key_usage?.join(', ') || 'No EKU'}</div>
            </div>
            <div className="bg-slate-900/50 p-4 rounded-xl border border-slate-800">
              <h4 className="font-semibold text-white mb-2">Extensions ({certDetail.extensions?.length || 0})</h4>
              <div className="max-h-24 overflow-y-auto space-y-1 text-[11px] text-slate-300">
                {certDetail.extensions?.map((e: any, i: number) => (
                  <div key={i}>{e.name} {e.critical ? '(critical)' : ''}</div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (view === 'chain-explorer') {
    if (!chainData) {
      return <div className="p-6 text-xs text-slate-400">No certificate chain data available for the selected assessment.</div>;
    }
    const ch = chainData.chain;
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 mb-4">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <GitBranch className="h-5 w-5 text-cyan-400" />
              Certificate Chain Explorer
            </h2>
            <span className="text-xs font-mono px-3 py-1 rounded-lg border border-cyan-500/30 bg-cyan-500/10 text-cyan-300">
              Status: {ch?.path_validation_status || 'PARSED_ONLY'}
            </span>
          </div>

          <div className="mb-4 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200 flex items-center gap-2">
            <Info className="h-4 w-4 text-amber-400 shrink-0" />
            <span>{ch?.revocation_note || 'CRL and OCSP revocation status has not been checked.'}</span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-6 text-xs">
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Chain Depth</span><span className="text-white font-bold text-base">{ch?.chain_depth ?? 1}</span></div>
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Total Chain Size</span><span className="text-white font-bold text-base">{ch?.total_chain_size_bytes ?? 0} B</span></div>
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Missing Intermediate</span><span className={`font-bold text-base ${ch?.missing_intermediate ? 'text-rose-400' : 'text-emerald-400'}`}>{ch?.missing_intermediate ? 'Yes' : 'No'}</span></div>
            <div className="bg-slate-900/60 p-3 rounded-lg border border-slate-800"><span className="text-slate-400 block">Revocation Checked</span><span className="text-slate-300 font-bold text-base">No</span></div>
          </div>

          {/* Visual Chain Hierarchy */}
          <div className="space-y-3">
            {chainData.certificates?.map((c: any, idx: number) => (
              <div key={c.id} className="relative flex items-center gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                <div className="h-8 w-8 rounded-full bg-cyan-500/20 border border-cyan-500/40 flex items-center justify-center text-xs font-bold text-cyan-300">
                  {idx + 1}
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold text-white truncate">{c.common_name}</span>
                    <span className="text-[10px] uppercase font-mono px-2 py-0.5 rounded bg-slate-800 text-cyan-300">{c.chain_position || 'cert'}</span>
                  </div>
                  <div className="text-xs text-slate-400 mt-1">
                    Key: <span className="text-slate-200">{c.public_key_algorithm}</span> • Sig: <span className="text-slate-200">{c.signature_algorithm}</span> • Size: {c.cert_size_bytes} B
                  </div>
                </div>
              </div>
            ))}
          </div>

          {ch?.notes?.length > 0 && (
            <div className="mt-4 space-y-1 text-xs text-slate-300 bg-slate-900/40 p-3 rounded-lg border border-slate-800">
              {ch.notes.map((n: string, i: number) => <div key={i}>• {n}</div>)}
            </div>
          )}
        </div>
      </div>
    );
  }

  // Default: Assessment Results
  return (
    <div className="space-y-6">
      {statusMsg && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 p-3 text-xs text-cyan-200">{statusMsg}</div>
      )}

      {/* Header & Actions */}
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <span className="font-mono text-xs text-cyan-400">{detail?.assessment_code}</span>
            <span className={`px-2.5 py-0.5 rounded border text-xs font-semibold ${RISK_BADGE[detail?.overall_risk_level] || ''}`}>
              {detail?.overall_risk_level} Risk
            </span>
          </div>
          <h2 className="text-lg font-bold text-white mt-1">{detail?.artifact_filename} — {detail?.use_case}</h2>
          <p className="text-xs text-slate-300 mt-1">{detail?.summary_text}</p>
        </div>

        <div className="flex items-center gap-3 shrink-0">
          <select
            value={detail?.id || ''}
            onChange={(e) => onSelectAssessment(Number(e.target.value))}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            {assessments.map((a) => (
              <option key={a.id} value={a.id}>{a.assessment_code} ({a.artifact_filename})</option>
            ))}
          </select>
          <button
            onClick={handleGeneratePdf}
            disabled={generatingPdf}
            className="flex items-center gap-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 px-4 py-2 text-xs font-semibold text-white"
          >
            <FileDown className="h-4 w-4" />
            {generatingPdf ? 'Generating...' : 'Download PDF Report'}
          </button>
        </div>
      </div>

      {/* Score & ML Comparison */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-2">Application-Defined Assessment Score</h3>
          <div className="text-3xl font-bold text-cyan-400">{detail?.app_assessment_score} / 100</div>
          <p className="text-[11px] text-slate-400 mt-2 leading-relaxed">{detail?.score_methodology_note}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0B1120] p-5">
          <h3 className="text-sm font-semibold text-white mb-2">Rule-Based vs. ML Decision Support</h3>
          <div className="flex items-center gap-6 text-xs">
            <div>
              <span className="text-slate-400 block">Authoritative Rule Priority</span>
              <span className="text-base font-bold text-white">{detail?.migration_priority}</span>
            </div>
            <div>
              <span className="text-slate-400 block">ML Predicted Priority</span>
              <span className="text-base font-bold text-emerald-400">
                {detail?.ml_prediction?.available ? detail.ml_prediction.predicted_priority : 'Unavailable'}
              </span>
            </div>
          </div>
          <p className="text-[11px] text-slate-400 mt-2">{detail?.ml_prediction?.disclaimer}</p>
        </div>
      </div>

      {/* Findings */}
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-4">
        <h3 className="text-sm font-bold text-white">Rule-Based Risk Findings ({detail?.findings?.length || 0})</h3>
        {detail?.findings?.map((f: any) => (
          <div key={f.id} className="rounded-xl border border-slate-800 bg-slate-900/50 p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs text-cyan-400">{f.rule_id}</span>
                <span className="text-sm font-semibold text-white">{f.title}</span>
              </div>
              <span className={`px-2 py-0.5 rounded border text-[11px] ${RISK_BADGE[f.risk_level] || ''}`}>{f.risk_level}</span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs pt-1">
              <div><span className="text-slate-400 font-semibold">Simple Explanation:</span> <span className="text-slate-200">{f.simple_explanation}</span></div>
              <div><span className="text-slate-400 font-semibold">Technical Explanation:</span> <span className="text-slate-300">{f.technical_explanation}</span></div>
              <div><span className="text-slate-400 font-semibold">Security Impact:</span> <span className="text-rose-200">{f.security_impact}</span></div>
              <div><span className="text-slate-400 font-semibold">Recommended Action:</span> <span className="text-emerald-300">{f.recommended_action}</span></div>
            </div>
            <div className="text-[11px] text-slate-500">Evidence/Standard: {f.evidence_reference}</div>
          </div>
        ))}
      </div>
    </div>
  );
};

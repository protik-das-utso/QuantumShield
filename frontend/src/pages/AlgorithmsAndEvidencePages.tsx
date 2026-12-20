import React, { useEffect, useState } from 'react';
import { BookOpen, CheckCircle2, Cpu, GitCompare, Info, Layers, ShieldAlert, XCircle } from 'lucide-react';
import { qsApi } from '../services/quantumshieldApi';

interface Props {
  view: 'comparison' | 'evidence' | 'suitability' | 'hybrid';
}

export const AlgorithmsAndEvidencePages: React.FC<Props> = ({ view }) => {
  const [fnTab, setFnTab] = useState<'digital_signature' | 'key_establishment'>('digital_signature');
  const [compareData, setCompareData] = useState<any>(null);
  const [evidence, setEvidence] = useState<any[]>([]);
  const [suitability, setSuitability] = useState<any>(null);
  const [hybridData, setHybridData] = useState<any>(null);
  const [selectedUseCase, setSelectedUseCase] = useState('TLS/HTTPS Server Authentication');
  const [selectedAlg, setSelectedAlg] = useState('ML-DSA-44');
  const [suitEval, setSuitEval] = useState<any>(null);
  const [showAddEv, setShowAddEv] = useState(false);
  const [newEv, setNewEv] = useState({
    source_title: '',
    author_or_org: '',
    algorithm: 'ML-DSA-44',
    cryptographic_function: 'digital_signature',
    operation: 'sign',
    measurement_value: 0.05,
    unit: 'ms',
    hardware: '',
    verification_status: 'User-Imported',
  });

  useEffect(() => {
    if (view === 'comparison') {
      qsApi.compareAlgorithms(fnTab).then(setCompareData).catch(() => {});
    } else if (view === 'evidence') {
      qsApi.listEvidence().then(setEvidence).catch(() => {});
    } else if (view === 'suitability') {
      qsApi.getSuitability().then(setSuitability).catch(() => {});
      qsApi.getSuitability(selectedUseCase, selectedAlg).then(setSuitEval).catch(() => {});
    } else if (view === 'hybrid') {
      qsApi.getHybrid().then(setHybridData).catch(() => {});
    }
  }, [view, fnTab]);

  const checkSuitability = async () => {
    const res = await qsApi.getSuitability(selectedUseCase, selectedAlg);
    setSuitEval(res);
  };

  if (view === 'comparison') {
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-4">
            <div>
              <h2 className="text-base font-bold text-white flex items-center gap-2">
                <GitCompare className="h-5 w-5 text-cyan-400" />
                Post-Quantum & Classical Algorithm Comparison
              </h2>
              <p className="text-xs text-slate-400">Algorithms are compared strictly within the same cryptographic function.</p>
            </div>
            <div className="flex rounded-lg border border-slate-700 bg-slate-900 p-1 text-xs">
              <button
                onClick={() => setFnTab('digital_signature')}
                className={`px-3 py-1.5 rounded-md font-medium ${fnTab === 'digital_signature' ? 'bg-cyan-600 text-white' : 'text-slate-400'}`}
              >
                Digital Signatures
              </button>
              <button
                onClick={() => setFnTab('key_establishment')}
                className={`px-3 py-1.5 rounded-md font-medium ${fnTab === 'key_establishment' ? 'bg-cyan-600 text-white' : 'text-slate-400'}`}
              >
                Key Establishment (KEM)
              </button>
            </div>
          </div>

          {compareData?.head_to_head_disclosure && (
            <div className="mb-4 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200 flex items-center gap-2">
              <Info className="h-4 w-4 text-amber-400 shrink-0" />
              <span>{compareData.head_to_head_disclosure}</span>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2.5 pr-4">Algorithm</th>
                  <th className="py-2.5 pr-4">Type</th>
                  <th className="py-2.5 pr-4">NIST Category</th>
                  <th className="py-2.5 pr-4">Public Key</th>
                  <th className="py-2.5 pr-4">Private Key</th>
                  <th className="py-2.5 pr-4">{fnTab === 'digital_signature' ? 'Signature' : 'Ciphertext'}</th>
                  <th className="py-2.5 pr-4">Standardization</th>
                  <th className="py-2.5">Local Library</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 text-slate-200">
                {compareData?.algorithms?.map((a: any) => (
                  <tr key={a.id} className="hover:bg-slate-900/40">
                    <td className="py-3 pr-4 font-semibold text-white">{a.name}</td>
                    <td className="py-3 pr-4">
                      <span className={`px-2 py-0.5 rounded text-[10px] ${a.is_post_quantum ? 'bg-emerald-500/20 text-emerald-300' : 'bg-slate-800 text-slate-300'}`}>
                        {a.is_post_quantum ? 'Post-Quantum' : 'Classical'}
                      </span>
                    </td>
                    <td className="py-3 pr-4">{a.nist_security_category}</td>
                    <td className="py-3 pr-4 font-mono">{a.public_key_bytes ?? 'N/A'} B</td>
                    <td className="py-3 pr-4 font-mono">{a.private_key_bytes ?? 'N/A'} B</td>
                    <td className="py-3 pr-4 font-mono text-cyan-300">{a.signature_or_ciphertext_bytes ?? 'N/A'} B</td>
                    <td className="py-3 pr-4">{a.standardization_status}</td>
                    <td className="py-3">
                      {a.local_library_supported ? (
                        <span className="text-emerald-400 flex items-center gap-1"><CheckCircle2 className="h-3.5 w-3.5" /> Supported</span>
                      ) : (
                        <span className="text-slate-400 flex items-center gap-1"><XCircle className="h-3.5 w-3.5" /> Unavailable</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  if (view === 'evidence') {
    const handleAddEv = async (e: React.FormEvent) => {
      e.preventDefault();
      await qsApi.createEvidence(newEv);
      setShowAddEv(false);
      setEvidence(await qsApi.listEvidence());
    };
    return (
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <BookOpen className="h-5 w-5 text-cyan-400" />
              PQC Research & Benchmark Evidence Library
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              Seeded from QuantumShield Reviewed Expanded Dataset with source attribution, hardware context, and verification status.
            </p>
          </div>
          <button
            onClick={() => setShowAddEv(!showAddEv)}
            className="rounded-lg bg-cyan-600 hover:bg-cyan-500 px-3 py-2 text-xs font-semibold text-white shrink-0"
          >
            {showAddEv ? 'Cancel' : '+ Import Research Evidence'}
          </button>
        </div>

        {showAddEv && (
          <form onSubmit={handleAddEv} className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <input required placeholder="Source Title / Paper" value={newEv.source_title} onChange={(e) => setNewEv({ ...newEv, source_title: e.target.value })} className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-white" />
            <input required placeholder="Author / Organization" value={newEv.author_or_org} onChange={(e) => setNewEv({ ...newEv, author_or_org: e.target.value })} className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-white" />
            <input required placeholder="Algorithm (e.g. ML-DSA-44)" value={newEv.algorithm} onChange={(e) => setNewEv({ ...newEv, algorithm: e.target.value })} className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-white" />
            <input required placeholder="Operation (sign/verify/encaps)" value={newEv.operation} onChange={(e) => setNewEv({ ...newEv, operation: e.target.value })} className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-white" />
            <input required type="number" step="0.0001" placeholder="Value" value={newEv.measurement_value} onChange={(e) => setNewEv({ ...newEv, measurement_value: Number(e.target.value) })} className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-white" />
            <input required placeholder="Hardware / Library" value={newEv.hardware} onChange={(e) => setNewEv({ ...newEv, hardware: e.target.value })} className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-white" />
            <button type="submit" className="sm:col-span-3 rounded-lg bg-emerald-600 hover:bg-emerald-500 py-2 font-semibold text-white">
              Save Evidence Record
            </button>
          </form>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2 pr-3">Algorithm</th>
                <th className="py-2 pr-3">Function</th>
                <th className="py-2 pr-3">Operation</th>
                <th className="py-2 pr-3">Value</th>
                <th className="py-2 pr-3">Hardware / Library</th>
                <th className="py-2 pr-3">Source</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 text-slate-200">
              {evidence.map((e) => (
                <tr key={e.id} className="hover:bg-slate-900/40">
                  <td className="py-2.5 pr-3 font-semibold text-white">{e.algorithm}</td>
                  <td className="py-2.5 pr-3 text-slate-400">{e.cryptographic_function}</td>
                  <td className="py-2.5 pr-3 font-mono text-cyan-300">{e.operation}</td>
                  <td className="py-2.5 pr-3 font-mono">{e.measurement_value ?? 'Not reported'} {e.unit}</td>
                  <td className="py-2.5 pr-3 text-slate-300">{e.hardware || e.library || 'Not reported'}</td>
                  <td className="py-2.5 pr-3 text-slate-400">{e.source_title} ({e.table_or_section || ''})</td>
                  <td className="py-2.5">
                    <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 text-[10px]">{e.verification_status}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (view === 'suitability') {
    const profiles = suitability?.use_cases || {};
    return (
      <div className="space-y-6">
        <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6 space-y-4">
          <h2 className="text-base font-bold text-white flex items-center gap-2">
            <Cpu className="h-5 w-5 text-cyan-400" />
            Application Suitability Evaluator
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <select value={selectedUseCase} onChange={(e) => setSelectedUseCase(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white">
              {Object.keys(profiles).map((k) => <option key={k} value={k}>{k}</option>)}
            </select>
            <select value={selectedAlg} onChange={(e) => setSelectedAlg(e.target.value)} className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white">
              {['ML-DSA-44', 'ML-DSA-65', 'ML-DSA-87', 'SLH-DSA', 'ML-KEM-768', 'RSA-2048', 'ECDSA P-256'].map((a) => (
                <option key={a} value={a}>{a}</option>
              ))}
            </select>
            <button onClick={checkSuitability} className="rounded-lg bg-cyan-600 hover:bg-cyan-500 px-4 py-2 text-xs font-semibold text-white">
              Evaluate Suitability
            </button>
          </div>

          {suitEval && (
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-xs space-y-2">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-white">Result:</span>
                <span className={`px-2 py-0.5 rounded font-semibold ${
                  suitEval.suitability_status === 'Suitable' ? 'bg-emerald-500/20 text-emerald-300' :
                  suitEval.suitability_status === 'Conditional' ? 'bg-amber-500/20 text-amber-300' : 'bg-rose-500/20 text-rose-300'
                }`}>{suitEval.suitability_status}</span>
              </div>
              <p className="text-slate-200">{suitEval.rationale}</p>
              <p className="text-slate-400">HSM Compatibility: {suitEval.hsm_compatibility} • Ecosystem Maturity: {suitEval.ecosystem_maturity}</p>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {Object.entries(profiles).map(([name, p]: [string, any]) => (
            <div key={name} className="rounded-xl border border-slate-800 bg-[#0B1120] p-4 space-y-2 text-xs">
              <h3 className="font-bold text-white">{name}</h3>
              <div className="text-cyan-400 font-mono text-[11px]">{p.recommended_category}</div>
              <p className="text-slate-400">{p.protocol_constraints}</p>
              <div className="flex justify-between text-[11px] text-slate-300 pt-1 border-t border-slate-800">
                <span>Size Sens: {p.size_sensitivity}</span>
                <span>Complexity: {p.migration_complexity}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  }

  // Hybrid Cryptography Assessment
  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-slate-800 bg-[#0B1120] p-6">
        <h2 className="text-base font-bold text-white flex items-center gap-2 mb-1">
          <Layers className="h-5 w-5 text-cyan-400" />
          Hybrid Cryptography Assessment
        </h2>
        <p className="text-xs text-slate-400 mb-4">{hybridData?.note}</p>

        <div className="space-y-4">
          {hybridData?.profiles?.map((h: any) => (
            <div key={h.combination} className="rounded-xl border border-slate-800 bg-slate-900/50 p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-white">{h.combination}</h3>
                <span className="text-[11px] font-mono px-2.5 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                  {h.approach_type}
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs text-slate-300">
                <div><span className="text-slate-400 font-semibold">Protocol / Profile:</span> {h.protocol_or_profile}</div>
                <div><span className="text-slate-400 font-semibold">Maturity:</span> {h.standardization_maturity}</div>
                <div><span className="text-slate-400 font-semibold">Communication Overhead:</span> {h.communication_overhead}</div>
                <div><span className="text-slate-400 font-semibold">Cert Size Increase:</span> {h.certificate_size_increase}</div>
                <div><span className="text-slate-400 font-semibold">Interoperability:</span> {h.interoperability}</div>
                <div><span className="text-slate-400 font-semibold">Downgrade Resistance:</span> {h.downgrade_resistance}</div>
              </div>
              <p className="text-xs text-slate-400">{h.security_rationale}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
